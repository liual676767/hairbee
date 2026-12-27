"""个人中心与认证 API 路由（统一挂载在 /api/v1 下）。"""
from __future__ import annotations

import logging
from datetime import date
from typing import Any

from fastapi import APIRouter, Depends, Query, Request, Response, status
from fastapi.concurrency import run_in_threadpool
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.rate_limit import enforce_rate_limit

from . import (
    auth_service,
    care_service,
    commerce_service,
    content_service,
    overview_service,
    privacy_service,
    profile_service,
    support_service,
)
from .deps import AuthContext, get_session, report_cascade, require_auth
from .errors import UCError
from .integrations import integrations_status, raise_unconfigured
from .models import UCReport
from .schemas import (
    AccountDeleteIn,
    CheckinCreateIn,
    ConsentUpdateIn,
    DailyTasksIn,
    JournalIn,
    DataDeletionIn,
    FavoriteCreateIn,
    FeedbackCreateIn,
    LoginIn,
    MembershipSubscribeIn,
    PhoneBindIn,
    PhoneSendIn,
    PlanCreateIn,
    PlanStatusIn,
    ProfileUpdateIn,
    RegisterIn,
    RewardClaimIn,
)
from .timeutil import local_today

logger = logging.getLogger(__name__)

auth_router = APIRouter(prefix="/auth", tags=["认证"])
uc_router = APIRouter(prefix="/user-center", tags=["个人中心"])

# 短信相关端点的 IP 维度限流阈值（每分钟）。
# 服务层已有「同一用户 60 秒一次」与「单条验证码 5 次尝试」的约束，
# 这里限制的是同一 IP 跨账号的调用频率，用于封堵短信轰炸与验证码爆破。
UC_SMS_IP_LIMIT_PER_MINUTE = 5
UC_SMS_BIND_IP_LIMIT_PER_MINUTE = 10


# ============================== 认证 ==============================
@auth_router.post("/register", status_code=status.HTTP_201_CREATED, summary="注册并登录")
def register(payload: RegisterIn, request: Request, session: Session = Depends(get_session)) -> dict[str, Any]:
    return auth_service.register_user(session, payload, request.headers.get("user-agent", ""))


@auth_router.post("/login", summary="账号密码登录")
def login(payload: LoginIn, request: Request, session: Session = Depends(get_session)) -> dict[str, Any]:
    return auth_service.login_user(session, payload, request.headers.get("user-agent", ""))


@auth_router.post("/logout", summary="退出登录（吊销当前令牌）")
def logout(ctx: AuthContext = Depends(require_auth), session: Session = Depends(get_session)) -> dict[str, Any]:
    return auth_service.logout(session, ctx.user, ctx.token)


@auth_router.get("/me", summary="当前登录用户")
def me(ctx: AuthContext = Depends(require_auth)) -> dict[str, Any]:
    return {"user": auth_service.user_public(ctx.user)}


# ============================== 首页与资料 ==============================
@uc_router.get("/overview", summary="个人中心首页聚合（实时数据库统计）")
def overview(ctx: AuthContext = Depends(require_auth), session: Session = Depends(get_session)) -> dict[str, Any]:
    return overview_service.overview_payload(session, ctx.user)


@uc_router.get("/profile", summary="获取个人资料")
def get_profile(ctx: AuthContext = Depends(require_auth)) -> dict[str, Any]:
    return {"user": auth_service.user_public(ctx.user)}


@uc_router.patch("/profile", summary="更新个人资料")
def patch_profile(
    payload: ProfileUpdateIn,
    ctx: AuthContext = Depends(require_auth),
    session: Session = Depends(get_session),
) -> dict[str, Any]:
    return profile_service.update_profile(session, ctx.user, payload)


@uc_router.post("/phone/send-code", summary="发送手机号绑定验证码（适配器）")
async def send_phone_code(
    payload: PhoneSendIn,
    request: Request,
    ctx: AuthContext = Depends(require_auth),
    session: Session = Depends(get_session),
) -> dict[str, Any]:
    # 服务层已按「同一用户 60 秒一次」节流；此处补 IP 维度，防止攻击者注册多个账号
    # 轮流触发短信下发（短信轰炸面）。IP 维度跨账号生效，是服务层节流无法覆盖的。
    await enforce_rate_limit(request, "uc_sms", UC_SMS_IP_LIMIT_PER_MINUTE)
    return await run_in_threadpool(profile_service.send_phone_code, session, ctx.user, payload)


@uc_router.post("/phone/bind", summary="校验验证码并绑定/更换手机号")
async def bind_phone(
    payload: PhoneBindIn,
    request: Request,
    ctx: AuthContext = Depends(require_auth),
    session: Session = Depends(get_session),
) -> dict[str, Any]:
    # 服务层按「单条验证码最多 5 次尝试」限制；IP 维度再兜一层，
    # 防止攻击者反复申请新验证码并高频爆破 6 位数字。
    await enforce_rate_limit(request, "uc_sms_bind", UC_SMS_BIND_IP_LIMIT_PER_MINUTE)
    return await run_in_threadpool(profile_service.bind_phone, session, ctx.user, payload)


# ============================== 我的收藏 ==============================
@uc_router.get("/favorites", summary="我的收藏列表")
def get_favorites(
    item_type: str | None = Query(default=None),
    ctx: AuthContext = Depends(require_auth),
    session: Session = Depends(get_session),
) -> dict[str, Any]:
    return content_service.list_favorites(session, ctx.user_id, item_type)


@uc_router.post("/favorites", status_code=status.HTTP_201_CREATED, summary="添加收藏")
def create_favorite(
    payload: FavoriteCreateIn,
    ctx: AuthContext = Depends(require_auth),
    session: Session = Depends(get_session),
) -> dict[str, Any]:
    return content_service.add_favorite(session, ctx.user_id, payload)


@uc_router.delete("/favorites/{favorite_id}", summary="取消收藏")
def delete_favorite(
    favorite_id: str,
    ctx: AuthContext = Depends(require_auth),
    session: Session = Depends(get_session),
) -> dict[str, Any]:
    return content_service.remove_favorite(session, ctx.user_id, favorite_id)


# ============================== 我的报告 / 对比 / 趋势 ==============================
@uc_router.get("/reports", summary="我的报告列表")
def get_reports(ctx: AuthContext = Depends(require_auth), session: Session = Depends(get_session)) -> dict[str, Any]:
    return content_service.list_reports(session, ctx.user_id)


@uc_router.get("/reports/compare", summary="历史报告对比")
def compare_reports(
    base_id: str | None = Query(default=None),
    target_id: str | None = Query(default=None),
    ctx: AuthContext = Depends(require_auth),
    session: Session = Depends(get_session),
) -> dict[str, Any]:
    return content_service.compare_reports(session, ctx.user_id, base_id, target_id)


@uc_router.get("/reports/{report_id}", summary="报告详情")
def get_report(
    report_id: str,
    ctx: AuthContext = Depends(require_auth),
    session: Session = Depends(get_session),
) -> dict[str, Any]:
    return content_service.get_report(session, ctx.user_id, report_id)


@uc_router.get("/hair-trends", summary="发质趋势分析")
def get_hair_trends(
    metric: str = Query(default="overall"),
    ctx: AuthContext = Depends(require_auth),
    session: Session = Depends(get_session),
) -> dict[str, Any]:
    return content_service.hair_trends(session, ctx.user_id, metric)


@uc_router.delete("/reports/{report_id}", summary="删除我的单条报告（含派生数据）")
def delete_report(
    report_id: str,
    ctx: AuthContext = Depends(require_auth),
    session: Session = Depends(get_session),
) -> dict[str, Any]:
    # 先删 uc_reports 本行，拿到 source_ref 后再级联清理第三阶段派生数据
    # （reports 行 / 照片文件 / 快照缓存，由统一入口注入的钩子完成）。
    result = content_service.delete_report(session, ctx.user_id, report_id)
    deleted = result.get("deleted") or {}
    if deleted.get("source") == "ai_analysis" and deleted.get("source_ref"):
        result["cascade"] = report_cascade(ctx.user_id, str(deleted["source_ref"]))
    return result


# ============================== 蜜豆积分 ==============================
@uc_router.get("/points", summary="蜜豆积分账户与流水")
def get_points(ctx: AuthContext = Depends(require_auth), session: Session = Depends(get_session)) -> dict[str, Any]:
    return commerce_service.points_payload(session, ctx.user_id)


# ============================== 优惠券 ==============================
@uc_router.get("/coupons", summary="我的优惠券与领券中心")
def get_coupons(ctx: AuthContext = Depends(require_auth), session: Session = Depends(get_session)) -> dict[str, Any]:
    return commerce_service.coupons_payload(session, ctx.user_id)


@uc_router.post("/coupons/{template_id}/claim", status_code=status.HTTP_201_CREATED, summary="领取优惠券")
def claim_coupon(
    template_id: str,
    ctx: AuthContext = Depends(require_auth),
    session: Session = Depends(get_session),
) -> dict[str, Any]:
    return commerce_service.claim_coupon(session, ctx.user_id, template_id)


# ============================== 21 天计划 ==============================
@uc_router.get("/plans", summary="当前计划与历史计划")
def get_plans(ctx: AuthContext = Depends(require_auth), session: Session = Depends(get_session)) -> dict[str, Any]:
    return care_service.list_plans(session, ctx.user_id)


@uc_router.post("/plans", status_code=status.HTTP_201_CREATED, summary="开启 21 天养护计划")
def create_plan(
    payload: PlanCreateIn,
    ctx: AuthContext = Depends(require_auth),
    session: Session = Depends(get_session),
) -> dict[str, Any]:
    return care_service.create_plan(session, ctx.user_id, payload)


@uc_router.get("/plans/{plan_id}", summary="计划详情")
def get_plan(
    plan_id: str,
    ctx: AuthContext = Depends(require_auth),
    session: Session = Depends(get_session),
) -> dict[str, Any]:
    return care_service.get_plan(session, ctx.user_id, plan_id)


# ============================== 每日打卡 / 日历 / 奖励 ==============================
@uc_router.patch("/plans/{plan_id}", summary="暂停或恢复计划，原始日期不变")
def patch_plan(
    plan_id: str,
    payload: PlanStatusIn,
    ctx: AuthContext = Depends(require_auth),
    session: Session = Depends(get_session),
) -> dict[str, Any]:
    return care_service.set_plan_status(session, ctx.user_id, plan_id, payload.status)


@uc_router.get("/checkins/tasks", summary="读取今日已完成任务")
def get_daily_tasks(ctx: AuthContext = Depends(require_auth), session: Session = Depends(get_session)) -> dict[str, Any]:
    return care_service.daily_tasks(session, ctx.user_id)


@uc_router.put("/checkins/tasks", summary="替换今日已完成任务，不发放积分")
def put_daily_tasks(
    payload: DailyTasksIn,
    ctx: AuthContext = Depends(require_auth),
    session: Session = Depends(get_session),
) -> dict[str, Any]:
    return care_service.daily_tasks(session, ctx.user_id, payload.done)


@uc_router.patch("/checkins/{checkin_id}", summary="修改本人打卡备注")
def patch_checkin(
    checkin_id: str,
    payload: CheckinCreateIn,
    ctx: AuthContext = Depends(require_auth),
    session: Session = Depends(get_session),
) -> dict[str, Any]:
    return care_service.edit_checkin(session, ctx.user_id, checkin_id, payload.note)


@uc_router.get("/checkins/today", summary="今日打卡状态")
def get_checkin_today(
    ctx: AuthContext = Depends(require_auth), session: Session = Depends(get_session)
) -> dict[str, Any]:
    return care_service.checkin_today(session, ctx.user_id)


@uc_router.post("/checkins", status_code=status.HTTP_201_CREATED, summary="每日打卡（每自然日一次，幂等入账）")
def create_checkin(
    payload: CheckinCreateIn,
    ctx: AuthContext = Depends(require_auth),
    session: Session = Depends(get_session),
) -> dict[str, Any]:
    return care_service.create_checkin(session, ctx.user_id, payload)


@uc_router.get("/checkins/calendar", summary="打卡日历")
def get_checkin_calendar(
    year: int | None = Query(default=None, ge=2000, le=2100),
    month: int | None = Query(default=None, ge=1, le=12),
    ctx: AuthContext = Depends(require_auth),
    session: Session = Depends(get_session),
) -> dict[str, Any]:
    today = local_today()
    return care_service.checkin_calendar(session, ctx.user_id, year or today.year, month or today.month)


@uc_router.get("/checkins/rewards", summary="连续打卡奖励档位")
def get_checkin_rewards(
    ctx: AuthContext = Depends(require_auth), session: Session = Depends(get_session)
) -> dict[str, Any]:
    return care_service.rewards_payload(session, ctx.user_id)


@uc_router.post("/checkins/rewards/claim", summary="领取连续打卡奖励（幂等防重）")
def claim_checkin_reward(
    payload: RewardClaimIn,
    ctx: AuthContext = Depends(require_auth),
    session: Session = Depends(get_session),
) -> dict[str, Any]:
    return care_service.claim_streak_reward(session, ctx.user_id, payload.milestone)


# ============================== 会员权益 ==============================
@uc_router.get("/membership", summary="会员权益与方案")
def get_membership(ctx: AuthContext = Depends(require_auth), session: Session = Depends(get_session)) -> dict[str, Any]:
    return commerce_service.membership_payload(session, ctx.user_id)


@uc_router.post("/membership/subscribe", summary="会员购买（支付未配置，返回 503）")
def subscribe_membership(
    payload: MembershipSubscribeIn,
    ctx: AuthContext = Depends(require_auth),
    session: Session = Depends(get_session),
) -> dict[str, Any]:
    return commerce_service.subscribe_membership(session, ctx.user_id, payload.plan_code)


# ============================== 邀请记录 ==============================
@uc_router.get("/invites", summary="邀请记录与邀请奖励状态")
def get_invites(ctx: AuthContext = Depends(require_auth), session: Session = Depends(get_session)) -> dict[str, Any]:
    return commerce_service.invites_payload(session, ctx.user)


@uc_router.post("/invites/claim", summary="领取邀请奖励（奖励服务未配置，返回 503）")
def claim_invite_reward(ctx: AuthContext = Depends(require_auth), session: Session = Depends(get_session)) -> dict[str, Any]:
    return commerce_service.claim_invite_reward(session, ctx.user_id)


# ============================== 通知提醒 ==============================
@uc_router.get("/notifications", summary="通知提醒列表")
def get_notifications(
    filter: str = Query(default="all"),
    ctx: AuthContext = Depends(require_auth),
    session: Session = Depends(get_session),
) -> dict[str, Any]:
    return support_service.list_notifications(session, ctx.user_id, filter)


@uc_router.post("/notifications/read-all", summary="全部标记已读")
def read_all_notifications(
    ctx: AuthContext = Depends(require_auth), session: Session = Depends(get_session)
) -> dict[str, Any]:
    return support_service.mark_all_notifications_read(session, ctx.user_id)


@uc_router.post("/notifications/{notification_id}/read", summary="单条通知标记已读")
def read_notification(
    notification_id: str,
    ctx: AuthContext = Depends(require_auth),
    session: Session = Depends(get_session),
) -> dict[str, Any]:
    return support_service.mark_notification_read(session, ctx.user_id, notification_id)


# ============================== 意见反馈 ==============================
@uc_router.get("/feedback", summary="我的反馈列表")
def get_feedback(ctx: AuthContext = Depends(require_auth), session: Session = Depends(get_session)) -> dict[str, Any]:
    return support_service.list_feedback(session, ctx.user_id)


@uc_router.post("/feedback", status_code=status.HTTP_201_CREATED, summary="提交意见反馈")
def create_feedback(
    payload: FeedbackCreateIn,
    ctx: AuthContext = Depends(require_auth),
    session: Session = Depends(get_session),
) -> dict[str, Any]:
    return support_service.create_feedback(session, ctx.user_id, payload)


# ============================== 隐私、数据删除、账号注销 ==============================
@uc_router.get("/privacy/consents", summary="隐私授权列表")
def get_consents(ctx: AuthContext = Depends(require_auth), session: Session = Depends(get_session)) -> dict[str, Any]:
    return privacy_service.consents_payload(session, ctx.user_id)


@uc_router.put("/privacy/consents/{consent_type}", summary="更新隐私授权")
def put_consent(
    consent_type: str,
    payload: ConsentUpdateIn,
    ctx: AuthContext = Depends(require_auth),
    session: Session = Depends(get_session),
) -> dict[str, Any]:
    return privacy_service.update_consent(session, ctx.user_id, consent_type, payload.granted)


@uc_router.get("/privacy/export", summary="导出本人资料、授权和养护记录")
async def export_data(
    request: Request,
    response: Response,
    page: int = Query(default=1, ge=1, le=10000),
    ctx: AuthContext = Depends(require_auth),
    session: Session = Depends(get_session),
) -> dict[str, Any]:
    await enforce_rate_limit(request, "uc_export", 5)
    response.headers["Cache-Control"] = "private, no-store"
    response.headers["Content-Disposition"] = 'attachment; filename="hairbee-personal.json"'
    return await run_in_threadpool(privacy_service.export_personal_data, session, ctx.user, page)


@uc_router.get("/privacy/data-summary", summary="可删除数据统计")
def get_data_summary(ctx: AuthContext = Depends(require_auth), session: Session = Depends(get_session)) -> dict[str, Any]:
    return privacy_service.data_summary(session, ctx.user_id)


@uc_router.post("/privacy/data-deletion", summary="删除指定个人数据（立即生效）")
def delete_data(
    payload: DataDeletionIn,
    ctx: AuthContext = Depends(require_auth),
    session: Session = Depends(get_session),
) -> dict[str, Any]:
    # 隐私删除「报告」时，除 uc_reports 投影行外还要清理第三阶段派生数据源
    # （reports 行 / 照片文件 / 快照缓存）。否则用户以为删了报告，原始 AI 报告仍可访问，
    # 与「隐私删除应覆盖派生数据源」的预期不符（phase8 chain-05）。
    # 此处先取 AI 投影报告的 source_ref，删除后逐个交给注入的 report_cascade；
    # report_cascade 内部校验 AnalysisLink 归属，不会越权删除他人数据。
    scopes = list(payload.scopes)
    ai_refs: list[str] = []
    if "reports" in scopes or "all" in scopes:
        ai_refs = [
            str(ref)
            for ref in session.execute(
                select(UCReport.source_ref).where(
                    UCReport.user_id == ctx.user_id,
                    UCReport.source == "ai_analysis",
                    UCReport.source_ref.is_not(None),
                )
            ).scalars()
            if ref
        ]

    result = privacy_service.delete_user_data(session, ctx.user_id, scopes)

    if ai_refs:
        cascaded = {"analysis": 0, "photo_files": 0, "snapshot": 0}
        for analysis_id in ai_refs:
            try:
                counts = report_cascade(ctx.user_id, analysis_id)
            except Exception as exc:
                logger.error("隐私删除级联清理失败 error_type=%s", type(exc).__name__)
                raise UCError(
                    "REPORT_PURGE_INCOMPLETE", "个人中心记录已删除，关联分析清理失败，请联系管理员",
                    500, {"request_id": result["request_id"]},
                ) from exc
            for key in cascaded:
                cascaded[key] += int((counts or {}).get(key, 0))
        result["cascade"] = cascaded

    return result


@uc_router.post("/account/delete", summary="注销账号（删除全部个人数据）")
def delete_account(
    payload: AccountDeleteIn,
    ctx: AuthContext = Depends(require_auth),
    session: Session = Depends(get_session),
) -> dict[str, Any]:
    return privacy_service.delete_account(session, ctx.user, payload.password, payload.confirmation)


# ============================== 未配置服务状态 ==============================
@uc_router.get("/integrations/status", summary="外部服务接入状态（微信/支付/邀请奖励/短信）")
def get_integrations(ctx: AuthContext = Depends(require_auth)) -> dict[str, Any]:
    return {"integrations": integrations_status()}


@uc_router.post("/integrations/wechat/bind", summary="微信绑定（微信服务未配置，返回 503）")
def bind_wechat(ctx: AuthContext = Depends(require_auth)) -> dict[str, Any]:
    raise_unconfigured("wechat")
    raise AssertionError("unreachable")  # pragma: no cover


@uc_router.get("/care-journal", summary="本人的洗护记录")
def journal_list(page: int = Query(1, ge=1, le=10000), ctx: AuthContext = Depends(require_auth),
                 session: Session = Depends(get_session)):
    return care_service.journal_page(session, ctx.user_id, page)


@uc_router.put("/care-journal", summary="保存今天的洗护记录，不改变打卡奖励")
def journal_save(payload: JournalIn, ctx: AuthContext = Depends(require_auth),
                 session: Session = Depends(get_session)):
    return care_service.update_journal(session, ctx.user_id, payload.day, payload)


@uc_router.delete("/care-journal/{day}", summary="仅删除本人指定日期的洗护笔记")
def journal_delete(day: date, ctx: AuthContext = Depends(require_auth), session: Session = Depends(get_session)):
    return care_service.update_journal(session, ctx.user_id, day, None)
