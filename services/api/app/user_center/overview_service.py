"""个人中心首页聚合：所有数字实时来自数据库。"""
from __future__ import annotations

from datetime import date
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .auth_service import user_public
from .care_service import _active_plan_raw, checkin_dict, compute_streak, plan_detail, rewards_payload
from .commerce_service import membership_payload
from .constants import CHECKIN_BASE_POINTS
from .integrations import integrations_status
from .models import (
    UCCheckin,
    UCCouponTemplate,
    UCFavorite,
    UCInviteRecord,
    UCNotification,
    UCReport,
    UCUser,
    UCUserCoupon,
)
from .points_service import ensure_point_account
from .timeutil import local_today, utcnow


def overview_payload(session: Session, user: UCUser, today: date | None = None) -> dict[str, Any]:
    day = today or local_today()
    now = utcnow()
    uid = user.id

    # 先刷新可能已到期的计划（内部在状态变化时提交），再做统计。
    plan = _active_plan_raw(session, uid, day)
    plan_info = None
    today_task = None
    if plan is not None:
        detail = plan_detail(session, plan, day)
        today_task = detail["today_task"]
        plan_info = {
            "id": detail["id"],
            "title": detail["title"],
            "goal": detail["goal"],
            "goal_label": detail["goal_label"],
            "status": detail["status"],
            "status_label": detail["status_label"],
            "start_date": detail["start_date"],
            "end_date": detail["end_date"],
            "duration_days": detail["duration_days"],
            "current_day": detail["current_day"],
            "completed_days": detail["completed_days"],
            "progress_percent": detail["progress_percent"],
            "today_checked": detail["today_checked"],
            "today_task": today_task,
        }

    today_row = session.scalar(select(UCCheckin).where(UCCheckin.user_id == uid, UCCheckin.checkin_date == day))
    dates = list(
        session.scalars(
            select(UCCheckin.checkin_date).where(UCCheckin.user_id == uid).order_by(UCCheckin.checkin_date.desc())
        ).all()
    )
    streak = compute_streak(dates, day)
    rewards = rewards_payload(session, uid, day)
    claimable = [tier["milestone"] for tier in rewards["tiers"] if tier["status"] == "claimable"]

    def _count(model, *conditions) -> int:
        return int(session.scalar(select(func.count()).select_from(model).where(*conditions)) or 0)

    favorites = _count(UCFavorite, UCFavorite.user_id == uid)
    reports = _count(UCReport, UCReport.user_id == uid)
    unread = _count(UCNotification, UCNotification.user_id == uid, UCNotification.is_read.is_(False))
    invited = _count(UCInviteRecord, UCInviteRecord.inviter_id == uid)
    checkin_days = _count(UCCheckin, UCCheckin.user_id == uid)
    coupons_usable = int(
        session.scalar(
            select(func.count())
            .select_from(UCUserCoupon)
            .join(UCCouponTemplate, UCCouponTemplate.id == UCUserCoupon.template_id)
            .where(
                UCUserCoupon.user_id == uid,
                UCUserCoupon.status == "unused",
                UCUserCoupon.expires_at > now,
                UCCouponTemplate.status == "active",
            )
        )
        or 0
    )
    account = ensure_point_account(session, uid)
    membership = membership_payload(session, uid)["current"]
    return {
        "server_date": day.isoformat(),
        "user": user_public(user),
        "stats": {
            "favorites": favorites,
            "reports": reports,
            "points_balance": account.balance,
            "coupons_usable": coupons_usable,
            "unread_notifications": unread,
            "invited_count": invited,
            "checkin_days": checkin_days,
        },
        "plan": plan_info,
        "checkin": {
            "checked_in_today": today_row is not None,
            "today_checkin": checkin_dict(today_row, day) if today_row else None,
            "current_streak": streak,
            "base_points": CHECKIN_BASE_POINTS,
            "claimable_milestones": claimable,
            "claimable_points_total": rewards["claimable_points_total"],
        },
        "membership": {
            "active": membership["active"],
            "plan_code": membership["plan_code"],
            "plan_name": membership["plan_name"],
            "expires_at": membership["expires_at"],
            "days_remaining": membership["days_remaining"],
        },
        "rewards": {
            "claimable_milestones": claimable,
            "claimable_points_total": rewards["claimable_points_total"],
            "claimed_points_total": rewards["claimed_points_total"],
            "tiers": rewards["tiers"],
        },
        "integrations": integrations_status(),
    }
