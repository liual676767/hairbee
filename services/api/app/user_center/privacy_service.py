"""隐私授权管理、数据删除与账号注销。"""
from __future__ import annotations

from typing import Any

from sqlalchemy import delete, func, select, update
from sqlalchemy.orm import Session

from .constants import CONSENT_DEFS, DATA_SCOPES
from .errors import UCError
from .models import (
    UCAccountDeletionAudit,
    UCCarePlan,
    UCCareTask,
    UCCheckin,
    UCDataDeletionRequest,
    UCDailyTasks,
    UCFavorite,
    UCFeedback,
    UCInviteCode,
    UCInviteRecord,
    UCMembership,
    UCNotification,
    UCPointAccount,
    UCPointLedger,
    UCPrivacyConsent,
    UCReport,
    UCStreakRewardClaim,
    UCToken,
    UCUser,
    UCUserCoupon,
    UCVerificationCode,
    new_id,
)
from .security import verify_password
from .timeutil import iso_utc, utcnow

CONSENT_MAP = {str(item["type"]): item for item in CONSENT_DEFS}


def _consent_state(definition: dict[str, object], stored: UCPrivacyConsent | None) -> dict[str, Any]:
    current_version = str(definition["version"])
    stored_granted = bool(stored and stored.granted)
    effective = bool(stored_granted and stored.version == current_version)
    return {
        "type": str(definition["type"]),
        "title": str(definition["title"]),
        "description": str(definition["description"]),
        "required": bool(definition["required"]),
        "current_version": current_version,
        "version": stored.version if stored else current_version,
        "granted": effective,
        "needs_reconsent": bool(stored_granted and stored.version != current_version),
        "granted_at": iso_utc(stored.granted_at) if stored else None,
        "revoked_at": iso_utc(stored.revoked_at) if stored else None,
        "updated_at": iso_utc(stored.updated_at) if stored else None,
    }


def consents_payload(session: Session, user_id: str) -> dict[str, Any]:
    rows = session.scalars(select(UCPrivacyConsent).where(UCPrivacyConsent.user_id == user_id)).all()
    stored = {row.consent_type: row for row in rows}
    items = [_consent_state(definition, stored.get(str(definition["type"]))) for definition in CONSENT_DEFS]
    return {
        "items": items,
        "granted_count": sum(1 for item in items if item["granted"]),
        "required_granted": all(item["granted"] for item in items if item["required"]),
    }


def update_consent(session: Session, user_id: str, consent_type: str, granted: bool) -> dict[str, Any]:
    definition = CONSENT_MAP.get(consent_type)
    if definition is None:
        raise UCError("CONSENT_TYPE_NOT_FOUND", "授权项不存在", 404)
    if bool(definition["required"]) and not granted:
        raise UCError("REQUIRED_CONSENT", "《隐私政策》与《用户协议》为使用服务所必需，不能撤回", 409)
    now = utcnow()
    version = str(definition["version"])
    row = session.scalar(
        select(UCPrivacyConsent).where(
            UCPrivacyConsent.user_id == user_id, UCPrivacyConsent.consent_type == consent_type
        )
    )
    if row is None:
        row = UCPrivacyConsent(
            user_id=user_id,
            consent_type=consent_type,
            version=version,
            granted=granted,
            granted_at=now if granted else None,
            revoked_at=None if granted else now,
            updated_at=now,
        )
        session.add(row)
    else:
        row.version = version
        row.granted = granted
        if granted:
            row.granted_at = now
            row.revoked_at = None
        else:
            row.revoked_at = now
        row.updated_at = now
    session.commit()
    session.refresh(row)
    return {
        "message": "授权设置已更新",
        "consent": _consent_state(definition, row),
        "summary": consents_payload(session, user_id),
    }


# ----------------------------- 数据删除 -----------------------------
def _count(session: Session, model, user_id: str) -> int:
    return int(session.scalar(select(func.count()).select_from(model).where(model.user_id == user_id)) or 0)


def data_summary(session: Session, user_id: str) -> dict[str, Any]:
    checkins = _count(session, UCCheckin, user_id)
    plans = _count(session, UCCarePlan, user_id)
    counts = {
        "reports": _count(session, UCReport, user_id),
        "favorites": _count(session, UCFavorite, user_id),
        "checkins": checkins,
        "notifications": _count(session, UCNotification, user_id),
        "feedback": _count(session, UCFeedback, user_id),
    }
    items = [
        {
            "key": "reports",
            "label": DATA_SCOPES["reports"],
            "count": counts["reports"],
            "description": "删除后「我的报告」、历史报告对比与发质趋势将不再包含这些数据",
        },
        {
            "key": "favorites",
            "label": DATA_SCOPES["favorites"],
            "count": counts["favorites"],
            "description": "删除后收藏列表将清空，不影响已发布的护理内容",
        },
        {
            "key": "checkins",
            "label": DATA_SCOPES["checkins"],
            "count": counts["checkins"],
            "description": f"将同时删除 {plans} 个养护计划与 21 天任务进度；已领取的积分与奖励记录保留",
        },
        {
            "key": "notifications",
            "label": DATA_SCOPES["notifications"],
            "count": counts["notifications"],
            "description": "删除后站内通知与未读提醒将清空",
        },
        {
            "key": "feedback",
            "label": DATA_SCOPES["feedback"],
            "count": counts["feedback"],
            "description": "删除后已提交的反馈及回复记录将无法恢复",
        },
    ]
    return {
        "items": items,
        "plans_count": plans,
        "all_count": sum(counts.values()),
        "note": "数据删除立即生效且不可恢复；蜜豆积分、优惠券与会员权益记录不在本页删除范围。",
    }


def delete_user_data(session: Session, user_id: str, scopes: list[str]) -> dict[str, Any]:
    allowed = set(DATA_SCOPES)
    expanded: list[str] = []
    if "all" in scopes:
        expanded = list(DATA_SCOPES)
    else:
        for scope in scopes:
            if scope not in allowed:
                raise UCError("INVALID_DATA_SCOPE", f"不支持的数据类别：{scope}", 400)
            if scope not in expanded:
                expanded.append(scope)
    if not expanded:
        raise UCError("EMPTY_SCOPE", "请选择至少一项要删除的数据", 400)

    deleted: dict[str, int] = {}
    for scope in expanded:
        if scope == "reports":
            result = session.execute(delete(UCReport).where(UCReport.user_id == user_id))
            deleted["reports"] = int(result.rowcount or 0)
        elif scope == "favorites":
            result = session.execute(delete(UCFavorite).where(UCFavorite.user_id == user_id))
            deleted["favorites"] = int(result.rowcount or 0)
        elif scope == "notifications":
            result = session.execute(delete(UCNotification).where(UCNotification.user_id == user_id))
            deleted["notifications"] = int(result.rowcount or 0)
        elif scope == "feedback":
            result = session.execute(delete(UCFeedback).where(UCFeedback.user_id == user_id))
            deleted["feedback"] = int(result.rowcount or 0)
        elif scope == "checkins":
            session.execute(delete(UCDailyTasks).where(UCDailyTasks.user_id == user_id))
            plan_ids = session.scalars(select(UCCarePlan.id).where(UCCarePlan.user_id == user_id)).all()
            if plan_ids:
                session.execute(delete(UCCareTask).where(UCCareTask.plan_id.in_(plan_ids)))
            checkin_result = session.execute(delete(UCCheckin).where(UCCheckin.user_id == user_id))
            plan_result = session.execute(delete(UCCarePlan).where(UCCarePlan.user_id == user_id))
            deleted["checkins"] = int(checkin_result.rowcount or 0)
            deleted["plans"] = int(plan_result.rowcount or 0)

    now = utcnow()
    request = UCDataDeletionRequest(
        user_id=user_id,
        scopes=expanded,
        deleted_counts=deleted,
        status="completed",
        created_at=now,
        completed_at=now,
    )
    session.add(request)
    session.commit()
    return {
        "message": "所选数据已删除，且不可恢复",
        "request_id": request.id,
        "scopes": expanded,
        "deleted_counts": deleted,
        "completed_at": iso_utc(now),
    }


# ----------------------------- 账号注销 -----------------------------
def delete_account(session: Session, user: UCUser, password: str, confirmation: str) -> dict[str, Any]:
    if confirmation.strip() != "确认注销":
        raise UCError("CONFIRMATION_MISMATCH", "请输入「确认注销」以确认操作", 400)
    # 第十一阶段：统一入口下 uc_users 不持有可用密码（占位标记 external:foundation-jwt），
    # 注销确认必须回查基础模块 users.password_hash 做 bcrypt 校验。
    from app.integration.auth_bridge import EXTERNAL_AUTH_MARKER, verify_foundation_password

    external_identity = user.password_hash == EXTERNAL_AUTH_MARKER
    password_ok = verify_foundation_password(user.id, password) if external_identity else verify_password(password, user.password_hash)
    if not password_ok:
        raise UCError("INVALID_PASSWORD", "登录密码不正确，无法注销账号", 400)
    uid = user.id
    now = utcnow()
    counts: dict[str, int] = {}

    # 邀请关系：注销者作为邀请人时的记录删除；作为被邀请人时匿名保留在邀请人的记录中。
    invitee_rows = session.scalars(select(UCInviteRecord).where(UCInviteRecord.invitee_user_id == uid)).all()
    for record in invitee_rows:
        record.invitee_user_id = None
        record.invitee_label = "已注销用户"
    result = session.execute(delete(UCInviteRecord).where(UCInviteRecord.inviter_id == uid))
    counts["invite_records"] = int(result.rowcount or 0)

    plan_ids = session.scalars(select(UCCarePlan.id).where(UCCarePlan.user_id == uid)).all()
    if plan_ids:
        session.execute(delete(UCCareTask).where(UCCareTask.plan_id.in_(plan_ids)))

    # 按依赖顺序逐表删除该用户全部数据。
    table_order: list[tuple[str, Any]] = [
        ("user_coupons", UCUserCoupon),
        ("streak_reward_claims", UCStreakRewardClaim),
        ("point_ledger", UCPointLedger),
        ("point_account", UCPointAccount),
        ("notifications", UCNotification),
        ("feedback", UCFeedback),
        ("privacy_consents", UCPrivacyConsent),
        ("data_deletion_requests", UCDataDeletionRequest),
        ("favorites", UCFavorite),
        ("reports", UCReport),
        ("checkins", UCCheckin),
        ("care_plans", UCCarePlan),
        ("membership", UCMembership),
        ("verification_codes", UCVerificationCode),
        ("tokens", UCToken),
        ("invite_code", UCInviteCode),
    ]
    for key, model in table_order:
        result = session.execute(delete(model).where(model.user_id == uid))
        counts[key] = int(result.rowcount or 0)
    result = session.execute(delete(UCUser).where(UCUser.id == uid))
    counts["user"] = int(result.rowcount or 0)

    audit = UCAccountDeletionAudit(id=new_id(), deleted_counts=counts, created_at=now)
    session.add(audit)
    session.commit()

    if external_identity:
        # 统一入口：联动清除基础账号、登录凭证、AI 分析任务与照片文件，
        # 否则已注销账号仍可凭 JWT 访问且照片/报告遗留磁盘。
        from app.integration.account_purge import purge_unified_identity

        try:
            extra = purge_unified_identity(uid)
        except Exception as exc:  # noqa: BLE001 - uc_* 数据已删，明确报告未完成项
            raise UCError(
                "ACCOUNT_PURGE_INCOMPLETE",
                "个人中心数据已删除，但关联账号/分析数据清理失败，请携带 request_id 联系管理员处理",
                500,
                {"request_id": audit.id, "detail": exc.__class__.__name__},
            ) from exc
        counts.update(extra)

    return {
        "message": "账号已注销，全部个人数据已删除。感谢你曾使用发小蜜。",
        "request_id": audit.id,
        "deleted_counts": counts,
        "completed_at": iso_utc(now),
    }

def export_personal_data(session: Session, user: UCUser, page: int) -> dict[str, Any]:
    """只选取可展示的业务字段，按集合分页，避免导出令牌、密码和图片路径。"""
    from .auth_service import user_public
    from .care_service import checkin_dict
    from .content_service import favorite_dict, report_detail
    from .support_service import feedback_dict

    page_size = 50
    output = {
        "profile": user_public(user),
        "consents": consents_payload(session, user.id)["items"],
        "page": page,
        "page_size": page_size,
        "has_more": False,
        "exported_at": iso_utc(utcnow()),
    }
    for key, model, serialize in (
        ("checkins", UCCheckin, checkin_dict),
        ("favorites", UCFavorite, favorite_dict),
        ("reports", UCReport, report_detail),
        ("feedback", UCFeedback, feedback_dict),
        ("plans", UCCarePlan, lambda plan: {
            "id": plan.id, "title": plan.title, "goal": plan.goal, "status": plan.status,
            "start_date": plan.start_date.isoformat(), "duration_days": plan.duration_days,
        }),
    ):
        rows = session.scalars(
            select(model).where(model.user_id == user.id)
            .order_by(model.created_at, model.id)
            .offset((page - 1) * page_size).limit(page_size + 1)
        ).all()
        output[key] = [serialize(row) for row in rows[:page_size]]
        if len(rows) > page_size:
            output["has_more"] = True
    tasks = session.scalars(
        select(UCDailyTasks).where(UCDailyTasks.user_id == user.id)
        .order_by(UCDailyTasks.task_date).offset((page - 1) * page_size).limit(page_size + 1)
    ).all()
    from .models import UCAdvisorSession
    threads = session.scalars(select(UCAdvisorSession).where(UCAdvisorSession.user_id == user.id)
        .order_by(UCAdvisorSession.session_id).offset((page - 1) * page_size).limit(page_size + 1)).all()
    output["advisor_sessions"] = [{"id": t.session_id, "messages": t.messages} for t in threads[:page_size]]
    output["has_more"] = output["has_more"] or len(threads) > page_size
    from .care_service import journal_page
    journals = journal_page(session, user.id, page, page_size)
    output["care_journal"] = journals["items"]
    output["has_more"] = output["has_more"] or journals["has_more"]
    output["daily_tasks"] = [{"date": item.task_date.isoformat(), "done": item.done} for item in tasks[:page_size]]
    output["has_more"] = output["has_more"] or len(tasks) > page_size
    return output
