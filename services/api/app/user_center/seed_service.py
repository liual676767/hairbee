"""个人中心参考数据与演示账号初始化（幂等）。"""
from __future__ import annotations

import os
from datetime import date, datetime, timedelta
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .auth_service import ensure_invite_code, mask_name
from .constants import CONSENT_DEFS, PLAN_TASK_TEMPLATE, STREAK_REWARDS
from .models import (
    UCCarePlan,
    UCCareTask,
    UCCheckin,
    UCCouponTemplate,
    UCFeedback,
    UCInviteCode,
    UCInviteRecord,
    UCMembership,
    UCMembershipPlan,
    UCNotification,
    UCPointAccount,
    UCPointLedger,
    UCPrivacyConsent,
    UCReport,
    UCUser,
    UCUserCoupon,
    new_id,
)
from .notify import push_notification
from .points_service import award_points
from .security import generate_invite_code, hash_password
from .timeutil import local_today, utcnow

DEMO_USERNAME = "demo"
SECOND_USERNAME = "xiaoman"
DEMO_PHONE = "13800000001"
SECOND_PHONE = "13800000002"
DEMO_INVITE_CODE = "HAIRBEE8"


def _demo_seed_password(env_name: str) -> str | None:
    """用户中心演示账号口令只从环境变量读取；未配置时不创建演示账号。

    这样仓库里不存在可直接登录的固定口令；本地开发/比赛演示按 .env 自行设置，
    生产环境保持未配置即可彻底关闭演示种子。
    """
    value = (os.environ.get(env_name) or "").strip()
    return value or None


DEMO_PASSWORD_ENV = "UC_DEMO_SEED_PASSWORD"
SECOND_PASSWORD_ENV = "UC_SECOND_SEED_PASSWORD"

COUPON_SEED: list[dict[str, Any]] = [
    {
        "code": "WELCOME15",
        "title": "新客立减 15 元",
        "description": "无门槛立减 15 元，新用户注册自动发放",
        "amount_cents": 1500,
        "min_spend_cents": 0,
        "valid_days": 30,
        "stock": 500,
        "sort_order": 1,
    },
    {
        "code": "FULL99",
        "title": "满 99 减 20 元",
        "description": "单笔订单满 99 元可用，可叠加会员权益",
        "amount_cents": 2000,
        "min_spend_cents": 9900,
        "valid_days": 45,
        "stock": 300,
        "sort_order": 2,
    },
    {
        "code": "FULL199",
        "title": "满 199 减 40 元",
        "description": "单笔订单满 199 元可用，适合囤货养护组合",
        "amount_cents": 4000,
        "min_spend_cents": 19900,
        "valid_days": 60,
        "stock": 200,
        "sort_order": 3,
    },
]

MEMBERSHIP_SEED: list[dict[str, Any]] = [
    {
        "code": "free",
        "name": "免费用户",
        "tier": "free",
        "price_cents": 0,
        "original_price_cents": 0,
        "duration_days": 0,
        "benefits": ["基础发质分析报告（1 次/月）", "21 天养护计划与每日打卡", "蜜豆积分与连续打卡奖励", "护理贴士收藏"],
        "badge": "",
        "sort_order": 0,
    },
    {
        "code": "plus",
        "name": "养护会员",
        "tier": "plus",
        "price_cents": 2900,
        "original_price_cents": 3900,
        "duration_days": 30,
        "benefits": ["免费用户全部权益", "发质分析报告不限次", "历史报告对比与发质趋势分析", "每月 3 张会员专享券", "专属会员标识"],
        "badge": "最受欢迎",
        "sort_order": 1,
    },
    {
        "code": "pro",
        "name": "尊享会员",
        "tier": "pro",
        "price_cents": 7900,
        "original_price_cents": 9900,
        "duration_days": 90,
        "benefits": ["养护会员全部权益", "1 对 1 护发顾问优先响应", "新品体验与专属活动", "每月 6 张会员专享券", "全年发质档案云存储"],
        "badge": "90 天更划算",
        "sort_order": 2,
    },
]


def seed_reference_data(session: Session) -> None:
    for item in COUPON_SEED:
        exists = session.scalar(select(UCCouponTemplate.id).where(UCCouponTemplate.code == item["code"]))
        if exists is None:
            session.add(UCCouponTemplate(code=item["code"], status="active", **{k: v for k, v in item.items() if k != "code"}))
    for item in MEMBERSHIP_SEED:
        if session.get(UCMembershipPlan, item["code"]) is None:
            session.add(UCMembershipPlan(status="active", **item))
    session.commit()


def _make_user(
    session: Session,
    *,
    username: str,
    password: str,
    nickname: str,
    phone: str,
    avatar: str,
    gender: str,
    hair_type: str,
    scalp_type: str,
    bio: str,
    birthday: date | None,
    now: datetime,
) -> UCUser:
    user = UCUser(
        username=username,
        password_hash=hash_password(password),
        nickname=nickname,
        avatar=avatar,
        gender=gender,
        birthday=birthday,
        hair_type=hair_type,
        scalp_type=scalp_type,
        bio=bio,
        phone=phone,
        phone_verified_at=now - timedelta(days=30),
        status="active",
        created_at=now - timedelta(days=30),
        updated_at=now - timedelta(days=30),
    )
    session.add(user)
    session.flush()
    session.add(UCPointAccount(user_id=user.id, balance=0, total_earned=0, total_spent=0))
    for consent in CONSENT_DEFS:
        if consent["type"] in {"privacy_policy", "terms_of_service"}:
            session.add(
                UCPrivacyConsent(
                    user_id=user.id,
                    consent_type=str(consent["type"]),
                    version=str(consent["version"]),
                    granted=True,
                    granted_at=now - timedelta(days=30),
                    updated_at=now - timedelta(days=30),
                )
            )
    return user


def _seed_reports(session: Session, user: UCUser, now: datetime, today: date) -> None:
    existing = int(session.scalar(select(func.count()).select_from(UCReport).where(UCReport.user_id == user.id)) or 0)
    if existing:
        return
    snapshots = [
        {
            "offset": 70,
            "title": "第 1 次发质分析",
            "overall": 60,
            "metrics": {"moisture": 58, "elasticity": 60, "density": 62, "scalp_health": 55, "shine": 61, "frizz_control": 57},
            "summary": "细软发质偏油，发根支撑力一般，发尾有轻度干燥。头皮评分偏低，建议先从温和清洁与规律作息入手。",
            "recommendations": [
                {"title": "温和清洁", "content": "出油快可隔天洗一次，水温控制在 38℃ 左右，护发素避开头皮。"},
                {"title": "发根蓬松", "content": "吹发时逆向吹干发根至八成干，再用冷风定型。"},
            ],
        },
        {
            "offset": 49,
            "title": "第 2 次发质分析",
            "overall": 63,
            "metrics": {"moisture": 61, "elasticity": 63, "density": 64, "scalp_health": 60, "shine": 64, "frizz_control": 61},
            "summary": "头皮出油略有改善，发尾毛躁仍在。清洁习惯开始稳定，继续坚持指腹按摩与护发素分区使用。",
            "recommendations": [
                {"title": "分区护理", "content": "护发素只涂耳下到发尾，停留 2 分钟后冲净。"},
                {"title": "减少高温", "content": "每周高温造型不超过 1 次。"},
            ],
        },
        {
            "offset": 28,
            "title": "第 3 次发质分析",
            "overall": 68,
            "metrics": {"moisture": 67, "elasticity": 68, "density": 68, "scalp_health": 67, "shine": 69, "frizz_control": 66},
            "summary": "水润度与光泽度提升明显，头皮状态趋于稳定。掉发量较上次减少，细软扁塌仍有改善空间。",
            "recommendations": [
                {"title": "发根护理", "content": "继续使用轻盈型护发产品，避免厚重油脂堆积在发根。"},
                {"title": "蛋白补充", "content": "每日保证鸡蛋、豆制品等优质蛋白摄入。"},
            ],
        },
        {
            "offset": 7,
            "title": "第 4 次发质分析",
            "overall": 73,
            "metrics": {"moisture": 74, "elasticity": 73, "density": 72, "scalp_health": 76, "shine": 74, "frizz_control": 71},
            "summary": "整体发质稳步向好：头皮健康度提升最明显，发尾仍偏干。建议保持当前清洁节奏，并把护理重点放在发尾修护。",
            "recommendations": [
                {"title": "发尾修护", "content": "每周 1–2 次发膜，重点涂抹发中到发尾。"},
                {"title": "巩固作息", "content": "尽量 23 点前入睡，规律睡眠有助于头皮屏障稳定。"},
                {"title": "继续打卡", "content": "保持 21 天养护计划的节奏，下次分析建议在 3–4 周后。"},
            ],
        },
    ]
    for snap in snapshots:
        report_date = today - timedelta(days=int(snap["offset"]))
        session.add(
            UCReport(
                user_id=user.id,
                title=str(snap["title"]),
                source="analysis",
                source_ref=f"demo-analysis-{snap['offset']}",
                report_date=report_date,
                overall_score=int(snap["overall"]),
                metrics=snap["metrics"],
                summary=str(snap["summary"]),
                recommendations=snap["recommendations"],
                created_at=now - timedelta(days=int(snap["offset"])),
            )
        )
    push_notification(
        session,
        user.id,
        "report",
        "第 4 次发质分析报告已生成",
        "综合评分 73 分，较上次提升 5 分，头皮健康度改善最明显。点击查看完整报告。",
        link="/reports",
        created_at=now - timedelta(days=7),
    )


def _seed_plan_and_checkins(session: Session, user: UCUser, now: datetime, today: date) -> None:
    plans_count = int(session.scalar(select(func.count()).select_from(UCCarePlan).where(UCCarePlan.user_id == user.id)) or 0)
    if plans_count:
        return
    start = today - timedelta(days=5)
    plan = UCCarePlan(
        id=new_id(),
        user_id=user.id,
        title="细软油头的 21 天控油养护",
        goal="oil_control",
        start_date=start,
        duration_days=21,
        status="active",
        created_at=now - timedelta(days=5),
        updated_at=now - timedelta(days=5),
    )
    session.add(plan)
    session.flush()
    for index, (category, title, description) in enumerate(PLAN_TASK_TEMPLATE, start=1):
        session.add(
            UCCareTask(
                plan_id=plan.id,
                day_number=index,
                title=title,
                description=description,
                category=category,
                points=5,
            )
        )
    notes = [
        "水温控制在 38℃，洗完头皮很清爽。",
        "今天认真用指腹按摩了一分钟。",
        "护发素只涂发尾，吹干后不扁塌。",
        "换了新枕套，睡前没有抓头皮。",
        "早起掉了少量头发，比上周少一些。",
    ]
    for index in range(1, 6):
        checkin_date = start + timedelta(days=index - 1)
        created = now - timedelta(days=6 - index)
        checkin = UCCheckin(
            user_id=user.id,
            plan_id=plan.id,
            day_number=index,
            checkin_date=checkin_date,
            note=notes[index - 1],
            points_awarded=5,
            created_at=created,
        )
        session.add(checkin)
        session.flush()
        award_points(
            session,
            user.id,
            5,
            "checkin",
            f"每日打卡 · {checkin_date.month}月{checkin_date.day}日",
            f"checkin:{user.id}:{checkin_date.isoformat()}",
            ref_type="checkin",
            ref_id=checkin.id,
            created_at=created,
        )
    push_notification(
        session,
        user.id,
        "plan",
        "21 天养护计划已开启",
        "「细软油头的 21 天控油养护」已进行到第 6 天，今天完成打卡即可延续连续打卡记录。",
        link="/plan",
        created_at=now - timedelta(days=5),
    )
    push_notification(
        session,
        user.id,
        "reward",
        "连续打卡 3 天，奖励可领取",
        f"你已连续打卡 3 天，可领取 {STREAK_REWARDS[3]} 蜜豆。每个档位仅可领取一次。",
        link="/rewards",
        is_read=False,
        created_at=now - timedelta(days=3),
    )


def _seed_coupons_membership_feedback(session: Session, user: UCUser, now: datetime) -> None:
    full99 = session.scalar(select(UCCouponTemplate).where(UCCouponTemplate.code == "FULL99"))
    if full99 is not None:
        claimed = session.scalar(
            select(UCUserCoupon.id).where(UCUserCoupon.user_id == user.id, UCUserCoupon.template_id == full99.id)
        )
        if claimed is None and full99.stock > 0:
            full99.stock -= 1
            full99.claimed_count += 1
            session.add(
                UCUserCoupon(
                    user_id=user.id,
                    template_id=full99.id,
                    status="unused",
                    source="coupon_center",
                    claimed_at=now - timedelta(days=10),
                    expires_at=now + timedelta(days=35),
                )
            )

    if session.get(UCMembership, user.id) is None:
        session.add(
            UCMembership(
                user_id=user.id,
                plan_code="plus",
                status="active",
                started_at=now - timedelta(days=10),
                expires_at=now + timedelta(days=20),
                auto_renew=False,
                source="seed_demo",
                created_at=now - timedelta(days=10),
                updated_at=now - timedelta(days=10),
            )
        )

    feedback_count = int(session.scalar(select(func.count()).select_from(UCFeedback).where(UCFeedback.user_id == user.id)) or 0)
    if feedback_count == 0:
        session.add(
            UCFeedback(
                user_id=user.id,
                category="suggestion",
                content="希望打卡日历可以标记每月的连续打卡天数，这样更容易坚持下来。",
                contact="",
                status="replied",
                reply="感谢你的建议！打卡日历已支持展示每日打卡状态、当月打卡天数与累计蜜豆，连续打卡进度可在「连续打卡奖励」查看。",
                replied_at=now - timedelta(days=2),
                created_at=now - timedelta(days=5),
                updated_at=now - timedelta(days=2),
            )
        )


def seed_demo_data(session: Session, today: date | None = None) -> dict[str, Any]:
    day = today or local_today()
    now = utcnow()
    demo_password = _demo_seed_password(DEMO_PASSWORD_ENV)
    if demo_password is None:
        # 未配置演示口令即视为关闭演示种子：不在库里创建可登录的固定口令账号
        return {"seeded": False, "reason": f"{DEMO_PASSWORD_ENV} 未配置，已跳过用户中心演示种子"}
    demo = session.scalar(select(UCUser).where(UCUser.username == DEMO_USERNAME))
    if demo is not None:
        return {"seeded": False, "demo_user_id": demo.id}

    demo = _make_user(
        session,
        username=DEMO_USERNAME,
        password=demo_password,
        nickname="小蜜友",
        phone=DEMO_PHONE,
        avatar="honey",
        gender="female",
        hair_type="fine",
        scalp_type="oily",
        bio="细软油头，正在坚持 21 天控油养护计划。",
        birthday=date(2004, 6, 15),
        now=now,
    )
    # 演示账号的固定邀请码；若被占用则自动生成其他邀请码。
    code_row = session.get(UCInviteCode, demo.id)
    if code_row is None:
        conflict = session.scalar(select(UCInviteCode.user_id).where(UCInviteCode.code == DEMO_INVITE_CODE))
        code = DEMO_INVITE_CODE if conflict is None else generate_invite_code()
        session.add(UCInviteCode(user_id=demo.id, code=code, created_at=now - timedelta(days=30)))

    # 演示用户已授权敏感信息与匿名统计，用于展示开启/关闭状态。
    for consent_type, granted in (("sensitive_personal_info", True), ("analytics_cookies", True), ("marketing_messages", False)):
        definition = next(item for item in CONSENT_DEFS if item["type"] == consent_type)
        session.add(
            UCPrivacyConsent(
                user_id=demo.id,
                consent_type=consent_type,
                version=str(definition["version"]),
                granted=granted,
                granted_at=now - timedelta(days=12) if granted else None,
                revoked_at=None if granted else now - timedelta(days=8),
                updated_at=now - timedelta(days=8),
            )
        )

    # 新友见面礼 100 蜜豆
    welcome = award_points(
        session,
        demo.id,
        100,
        "welcome",
        "新友见面礼",
        f"welcome:{demo.id}",
        ref_type="user",
        ref_id=demo.id,
        created_at=now - timedelta(days=30),
    )[0]
    _ = welcome

    # 已领取的新客券
    welcome_template = session.scalar(select(UCCouponTemplate).where(UCCouponTemplate.code == "WELCOME15"))
    if welcome_template is not None and welcome_template.stock > 0:
        welcome_template.stock -= 1
        welcome_template.claimed_count += 1
        session.add(
            UCUserCoupon(
                user_id=demo.id,
                template_id=welcome_template.id,
                status="unused",
                source="new_user_gift",
                claimed_at=now - timedelta(days=30),
                expires_at=now + timedelta(days=30),
                used_at=None,
            )
        )

    _seed_reports(session, demo, now, day)
    _seed_plan_and_checkins(session, demo, now, day)
    _seed_coupons_membership_feedback(session, demo, now)

    # 被邀请人「小满」（用于展示真实邀请记录与越权测试）
    second_password = _demo_seed_password(SECOND_PASSWORD_ENV)
    second = session.scalar(select(UCUser).where(UCUser.username == SECOND_USERNAME))
    if second is None and second_password is not None:
        second = _make_user(
            session,
            username=SECOND_USERNAME,
            password=second_password,
            nickname="小满",
            phone=SECOND_PHONE,
            avatar="leaf",
            gender="female",
            hair_type="medium",
            scalp_type="normal",
            bio="中性头皮，正在学习科学洗护。",
            birthday=date(2003, 9, 8),
            now=now,
        )
        ensure_invite_code(session, second.id)
        award_points(
            session,
            second.id,
            100,
            "welcome",
            "新友见面礼",
            f"welcome:{second.id}",
            ref_type="user",
            ref_id=second.id,
            created_at=now - timedelta(days=20),
        )
        push_notification(
            session,
            second.id,
            "system",
            "欢迎来到发小蜜",
            "已完成注册并获得 100 蜜豆新友见面礼，开始你的第一次发质分析吧。",
            link="/points",
            created_at=now - timedelta(days=20),
        )
        invite_row = UCInviteRecord(
            inviter_id=demo.id,
            invitee_user_id=second.id,
            invitee_label=mask_name(second.nickname),
            status="registered",
            reward_status="unconfigured",
            reward_points=0,
            created_at=now - timedelta(days=20),
        )
        session.add(invite_row)
        second.invite_code_used = DEMO_INVITE_CODE

    # 较早的演示通知（已读）
    old_titles = {row.title for row in session.scalars(select(UCNotification).where(UCNotification.user_id == demo.id)).all()}
    if "欢迎来到发小蜜" not in old_titles:
        push_notification(
            session,
            demo.id,
            "system",
            "欢迎来到发小蜜",
            "已完成注册并获得 100 蜜豆新友见面礼，一张新客立减券已放入你的卡包。",
            link="/points",
            is_read=True,
            created_at=now - timedelta(days=30),
        )
    if "养护会员权益已生效" not in old_titles:
        push_notification(
            session,
            demo.id,
            "membership",
            "养护会员权益已生效",
            "你的「养护会员」已生效，有效期 30 天，可在会员权益页查看全部权益。",
            link="/membership",
            is_read=True,
            created_at=now - timedelta(days=10),
        )
    session.commit()
    return {"seeded": True, "demo_user_id": demo.id, "second_user_id": second.id if second is not None else None}


def seed_all(session: Session, with_demo: bool = True, today: date | None = None) -> dict[str, Any]:
    seed_reference_data(session)
    if with_demo:
        return seed_demo_data(session, today=today)
    return {"seeded": False}
