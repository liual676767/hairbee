"""蜜豆积分查询、优惠券、会员权益与邀请记录。"""
from __future__ import annotations

import math
from datetime import timedelta
from typing import Any

from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .auth_service import ensure_invite_code
from .errors import UCError
from .integrations import invite_reward_status, payment_status, raise_unconfigured
from .models import (
    UCCouponTemplate,
    UCInviteRecord,
    UCMembership,
    UCMembershipPlan,
    UCPointLedger,
    UCUser,
    UCUserCoupon,
)
from .notify import push_notification
from .points_service import ensure_point_account, ledger_dict
from .timeutil import iso_utc, utcnow


# ----------------------------- 蜜豆积分 -----------------------------
def points_payload(session: Session, user_id: str) -> dict[str, Any]:
    account = ensure_point_account(session, user_id)
    entries = session.scalars(
        select(UCPointLedger)
        .where(UCPointLedger.user_id == user_id)
        .order_by(UCPointLedger.created_at.desc(), UCPointLedger.id.desc())
        .limit(100)
    ).all()
    return {
        "balance": account.balance,
        "total_earned": account.total_earned,
        "total_spent": account.total_spent,
        "updated_at": iso_utc(account.updated_at),
        "entries": [ledger_dict(entry) for entry in entries],
        "rules": [
            {"title": "每日打卡", "points": "+5 蜜豆", "description": "每天打卡 1 次，按自然日仅发放一次"},
            {"title": "连续打卡 3 天", "points": "+10 蜜豆", "description": "每个账号仅可领取一次"},
            {"title": "连续打卡 7 天", "points": "+20 蜜豆", "description": "每个账号仅可领取一次"},
            {"title": "连续打卡 14 天", "points": "+40 蜜豆", "description": "每个账号仅可领取一次"},
            {"title": "连续打卡 21 天", "points": "+80 蜜豆", "description": "每个账号仅可领取一次"},
        ],
    }


# ----------------------------- 优惠券 -----------------------------
def _effective_coupon_status(coupon: UCUserCoupon, now) -> str:
    if coupon.status == "unused" and coupon.expires_at <= now:
        return "expired"
    return coupon.status


def _coupon_dict(coupon: UCUserCoupon, template: UCCouponTemplate, now) -> dict[str, Any]:
    status = _effective_coupon_status(coupon, now)
    labels = {"unused": "可使用", "used": "已使用", "expired": "已过期"}
    return {
        "id": coupon.id,
        "template_id": template.id,
        "template_code": template.code,
        "title": template.title,
        "description": template.description,
        "coupon_type": template.coupon_type,
        "amount_cents": template.amount_cents,
        "min_spend_cents": template.min_spend_cents,
        "status": status,
        "status_label": labels.get(status, status),
        "source": coupon.source,
        "claimed_at": iso_utc(coupon.claimed_at),
        "expires_at": iso_utc(coupon.expires_at),
        "used_at": iso_utc(coupon.used_at),
    }


def coupons_payload(session: Session, user_id: str) -> dict[str, Any]:
    now = utcnow()
    templates = session.scalars(
        select(UCCouponTemplate).where(UCCouponTemplate.status == "active").order_by(UCCouponTemplate.sort_order.asc())
    ).all()
    template_map = {template.id: template for template in templates}
    all_templates = {t.id: t for t in session.scalars(select(UCCouponTemplate)).all()}
    coupons = session.scalars(
        select(UCUserCoupon).where(UCUserCoupon.user_id == user_id).order_by(UCUserCoupon.claimed_at.desc())
    ).all()
    my_coupons = [
        _coupon_dict(coupon, all_templates.get(coupon.template_id, template_map.get(coupon.template_id)), now)
        for coupon in coupons
        if (all_templates.get(coupon.template_id) or template_map.get(coupon.template_id)) is not None
    ]
    claimed_ids = {coupon.template_id for coupon in coupons}
    available = []
    for template in templates:
        claimed = template.id in claimed_ids
        available.append(
            {
                "id": template.id,
                "code": template.code,
                "title": template.title,
                "description": template.description,
                "coupon_type": template.coupon_type,
                "amount_cents": template.amount_cents,
                "min_spend_cents": template.min_spend_cents,
                "valid_days": template.valid_days,
                "stock": template.stock,
                "claimed": claimed,
                "can_claim": (not claimed) and template.stock > 0,
                "status": "available" if template.stock > 0 else "sold_out",
                "status_label": "已领取" if claimed else ("可领取" if template.stock > 0 else "已领完"),
            }
        )
    return {
        "my_coupons": my_coupons,
        "usable_count": sum(1 for item in my_coupons if item["status"] == "unused"),
        "available_templates": available,
        "payment": payment_status(),
    }


def claim_coupon(session: Session, user_id: str, template_id: str) -> dict[str, Any]:
    template = session.scalar(
        select(UCCouponTemplate).where(UCCouponTemplate.id == template_id, UCCouponTemplate.status == "active")
    )
    if template is None:
        raise UCError("COUPON_NOT_FOUND", "优惠券不存在或已下架", 404)
    existing = session.scalar(
        select(UCUserCoupon.id).where(UCUserCoupon.user_id == user_id, UCUserCoupon.template_id == template_id)
    )
    if existing is not None:
        raise UCError("COUPON_ALREADY_CLAIMED", "这张优惠券你已经领取过了", 409)
    result = session.execute(
        update(UCCouponTemplate)
        .where(UCCouponTemplate.id == template_id, UCCouponTemplate.stock > 0)
        .values(stock=UCCouponTemplate.stock - 1, claimed_count=UCCouponTemplate.claimed_count + 1)
    )
    if result.rowcount == 0:
        session.rollback()
        raise UCError("COUPON_SOLD_OUT", "这张优惠券已被领完", 409)
    now = utcnow()
    coupon = UCUserCoupon(
        user_id=user_id,
        template_id=template.id,
        status="unused",
        source="coupon_center",
        claimed_at=now,
        expires_at=now + timedelta(days=template.valid_days),
    )
    session.add(coupon)
    push_notification(
        session,
        user_id,
        "coupon",
        "优惠券领取成功",
        f"「{template.title}」已放入卡包，有效期 {template.valid_days} 天。支付服务尚未接入，暂不支持下单核销。",
        link="/coupons",
        created_at=now,
    )
    try:
        session.commit()
    except IntegrityError as exc:
        session.rollback()
        raise UCError("COUPON_ALREADY_CLAIMED", "这张优惠券你已经领取过了", 409) from exc
    session.refresh(coupon)
    session.refresh(template)
    return {"message": "优惠券领取成功", "coupon": _coupon_dict(coupon, template, now)}


# ----------------------------- 会员权益 -----------------------------
def _plan_dict(plan: UCMembershipPlan, current_code: str | None, active: bool) -> dict[str, Any]:
    return {
        "code": plan.code,
        "name": plan.name,
        "tier": plan.tier,
        "price_cents": plan.price_cents,
        "original_price_cents": plan.original_price_cents,
        "duration_days": plan.duration_days,
        "benefits": plan.benefits or [],
        "badge": plan.badge,
        "is_free": plan.code == "free",
        "is_current": bool(active and current_code == plan.code),
    }


def membership_payload(session: Session, user_id: str) -> dict[str, Any]:
    now = utcnow()
    plans = session.scalars(
        select(UCMembershipPlan).where(UCMembershipPlan.status == "active").order_by(UCMembershipPlan.sort_order.asc())
    ).all()
    plan_map = {plan.code: plan for plan in plans}
    membership = session.get(UCMembership, user_id)
    active = bool(membership is not None and membership.status == "active" and membership.expires_at > now)
    if active and membership.plan_code in plan_map:
        plan = plan_map[membership.plan_code]
        current = {
            "active": True,
            "plan_code": plan.code,
            "plan_name": plan.name,
            "tier": plan.tier,
            "starts_at": iso_utc(membership.started_at),
            "expires_at": iso_utc(membership.expires_at),
            "days_remaining": max(0, math.ceil((membership.expires_at - now).total_seconds() / 86400)),
            "auto_renew": bool(membership.auto_renew),
            "source": membership.source,
        }
    else:
        current = {
            "active": False,
            "plan_code": "free",
            "plan_name": "免费用户",
            "tier": "free",
            "starts_at": None,
            "expires_at": None,
            "days_remaining": 0,
            "auto_renew": False,
            "source": None,
        }
    return {
        "current": current,
        "plans": [_plan_dict(plan, current["plan_code"], bool(current["active"])) for plan in plans],
        "payment": payment_status(),
    }


def subscribe_membership(session: Session, user_id: str, plan_code: str) -> dict[str, Any]:
    plan = session.scalar(
        select(UCMembershipPlan).where(UCMembershipPlan.code == plan_code, UCMembershipPlan.status == "active")
    )
    if plan is None or plan.code == "free":
        raise UCError("MEMBERSHIP_PLAN_NOT_FOUND", "会员方案不存在或已下架", 404)
    # 支付服务尚未接入：明确返回 503 未配置，不创建会员记录、不伪造支付成功。
    raise_unconfigured("payment")
    raise AssertionError("unreachable")  # pragma: no cover


# ----------------------------- 邀请记录 -----------------------------
def invites_payload(session: Session, user: UCUser) -> dict[str, Any]:
    code_row = ensure_invite_code(session, user.id)
    session.flush()
    records = session.scalars(
        select(UCInviteRecord).where(UCInviteRecord.inviter_id == user.id).order_by(UCInviteRecord.created_at.desc())
    ).all()
    return {
        "invite_code": code_row.code,
        "invite_count": len(records),
        "registered_count": sum(1 for record in records if record.status == "registered"),
        "records": [
            {
                "id": record.id,
                "invitee_label": record.invitee_label,
                "status": record.status,
                "status_label": "已注册",
                "reward_status": "unconfigured",
                "reward_status_label": "奖励未配置",
                "reward_points": 0,
                "created_at": iso_utc(record.created_at),
            }
            for record in records
        ],
        "reward": invite_reward_status(),
    }


def claim_invite_reward(session: Session, user_id: str) -> dict[str, Any]:
    raise_unconfigured("invite_reward")
    raise AssertionError("unreachable")  # pragma: no cover
