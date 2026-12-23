"""注册、登录、令牌与公开用户信息。"""
from __future__ import annotations

import secrets
from datetime import timedelta
from typing import Any

from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .config import get_uc_config
from .constants import CONSENT_DEFS
from .errors import UCError
from .models import (
    UCCouponTemplate,
    UCInviteCode,
    UCInviteRecord,
    UCNotification,
    UCPointAccount,
    UCPrivacyConsent,
    UCToken,
    UCUser,
    UCUserCoupon,
    new_id,
)
from .notify import push_notification
from .points_service import award_points
from .schemas import LoginIn, RegisterIn
from .security import (
    decode_access_token,
    generate_invite_code,
    hash_password,
    issue_access_token,
    verify_password,
)
from .timeutil import iso_utc, utcnow

GENDER_LABELS = {"female": "女", "male": "男", "other": "其他", "secret": "保密"}
HAIR_TYPE_LABELS = {"": "未填写", "fine": "细软", "medium": "中等", "coarse": "粗硬", "wavy": "微卷", "curly": "卷发"}
SCALP_TYPE_LABELS = {"": "未填写", "oily": "油性", "dry": "干性", "normal": "中性", "sensitive": "敏感"}
CONSENT_VERSION_BY_TYPE = {str(item["type"]): str(item["version"]) for item in CONSENT_DEFS}


def mask_phone(phone: str | None) -> str:
    if not phone or len(phone) < 7:
        return ""
    return f"{phone[:3]}****{phone[-4:]}"


def mask_name(name: str) -> str:
    cleaned = name.strip()
    if not cleaned:
        return "新**"
    return f"{cleaned[0]}**"


def user_public(user: UCUser) -> dict[str, Any]:
    return {
        "id": user.id,
        "username": user.username,
        "nickname": user.nickname,
        "avatar": user.avatar,
        "gender": user.gender,
        "gender_label": GENDER_LABELS.get(user.gender, "保密"),
        "birthday": user.birthday.isoformat() if user.birthday else None,
        "hair_type": user.hair_type,
        "hair_type_label": HAIR_TYPE_LABELS.get(user.hair_type, "未填写"),
        "scalp_type": user.scalp_type,
        "scalp_type_label": SCALP_TYPE_LABELS.get(user.scalp_type, "未填写"),
        "bio": user.bio,
        "phone_masked": mask_phone(user.phone),
        "phone_bound": bool(user.phone),
        "phone_bound_at": iso_utc(user.phone_verified_at),
        "status": user.status,
        "created_at": iso_utc(user.created_at),
    }


def ensure_invite_code(session: Session, user_id: str) -> UCInviteCode:
    existing = session.scalar(select(UCInviteCode).where(UCInviteCode.user_id == user_id))
    if existing is not None:
        return existing
    for _ in range(12):
        code = generate_invite_code()
        taken = session.scalar(select(UCInviteCode.user_id).where(UCInviteCode.code == code))
        if taken is None:
            item = UCInviteCode(user_id=user_id, code=code)
            session.add(item)
            session.flush()
            return item
    raise UCError("INVITE_CODE_GENERATION_FAILED", "邀请码生成失败，请稍后重试", 500)


def create_token(session: Session, user: UCUser, user_agent: str = "") -> dict[str, Any]:
    config = get_uc_config()
    jti = new_id()
    token, exp = issue_access_token(user.id, jti, config.token_ttl_seconds)
    now = utcnow()
    session.add(
        UCToken(
            id=jti,
            user_id=user.id,
            expires_at=datetime_from_epoch(exp),
            user_agent=(user_agent or "")[:200],
            created_at=now,
        )
    )
    return {"access_token": token, "token_type": "bearer", "expires_at": iso_utc(datetime_from_epoch(exp)), "expires_in": config.token_ttl_seconds}


def datetime_from_epoch(epoch: int):
    from datetime import datetime, timezone

    return datetime.fromtimestamp(epoch, tz=timezone.utc).replace(tzinfo=None)


def _grant_welcome_coupon(session: Session, user_id: str) -> None:
    """新用户注册礼：自动发放库存中的「新客立减」券（幂等）。"""
    template = session.scalar(select(UCCouponTemplate).where(UCCouponTemplate.code == "WELCOME15"))
    if template is None or template.status != "active":
        return
    exists = session.scalar(
        select(UCUserCoupon.id).where(UCUserCoupon.user_id == user_id, UCUserCoupon.template_id == template.id)
    )
    if exists is not None:
        return
    # 第十一阶段：条件 UPDATE 原子扣减库存，避免并发注册时 Python 读改写造成超发
    result = session.execute(
        update(UCCouponTemplate)
        .where(UCCouponTemplate.id == template.id, UCCouponTemplate.stock > 0)
        .values(stock=UCCouponTemplate.stock - 1, claimed_count=UCCouponTemplate.claimed_count + 1)
    )
    if result.rowcount == 0:
        return
    now = utcnow()
    session.add(
        UCUserCoupon(
            user_id=user_id,
            template_id=template.id,
            status="unused",
            source="new_user_gift",
            claimed_at=now,
            expires_at=now + timedelta(days=template.valid_days),
        )
    )


def register_user(session: Session, payload: RegisterIn, user_agent: str = "") -> dict[str, Any]:
    if not payload.agreed:
        raise UCError("CONSENT_REQUIRED", "请先阅读并同意《隐私政策》与《用户协议》", 400)
    username = payload.username.lower()
    exists = session.scalar(select(UCUser.id).where(UCUser.username == username))
    if exists is not None:
        raise UCError("USERNAME_TAKEN", "该用户名已被注册，请换一个", 409)

    inviter_code = payload.invite_code.strip().upper()
    invite_code_row: UCInviteCode | None = None
    if inviter_code:
        invite_code_row = session.scalar(select(UCInviteCode).where(UCInviteCode.code == inviter_code))
        if invite_code_row is None:
            raise UCError("INVALID_INVITE_CODE", "邀请码无效，请核对后重试", 400)

    now = utcnow()
    user = UCUser(
        username=username,
        password_hash=hash_password(payload.password),
        nickname=payload.nickname.strip() or f"蜜友{username[-4:]}",
        created_at=now,
        updated_at=now,
    )
    session.add(user)
    try:
        session.flush()
    except IntegrityError as exc:
        session.rollback()
        raise UCError("USERNAME_TAKEN", "该用户名已被注册，请换一个", 409) from exc

    session.add(UCPointAccount(user_id=user.id, balance=0, total_earned=0, total_spent=0))
    for consent in CONSENT_DEFS:
        if consent["type"] in {"privacy_policy", "terms_of_service"}:
            session.add(
                UCPrivacyConsent(
                    user_id=user.id,
                    consent_type=str(consent["type"]),
                    version=str(consent["version"]),
                    granted=True,
                    granted_at=now,
                    updated_at=now,
                )
            )
    ensure_invite_code(session, user.id)
    _grant_welcome_coupon(session, user.id)

    award_points(
        session,
        user.id,
        100,
        "welcome",
        "新友见面礼",
        f"welcome:{user.id}",
        ref_type="user",
        ref_id=user.id,
        created_at=now,
    )
    push_notification(
        session,
        user.id,
        "system",
        "欢迎来到发小蜜",
        "已完成注册并获得 100 蜜豆新友见面礼，一张新客立减券已放入你的卡包。",
        link="/points",
        created_at=now,
    )

    if invite_code_row is not None:
        from .models import UCUser as _User

        inviter = session.get(_User, invite_code_row.user_id)
        if inviter is not None:
            record = UCInviteRecord(
                inviter_id=inviter.id,
                invitee_user_id=user.id,
                invitee_label=mask_name(user.nickname),
                status="registered",
                reward_status="unconfigured",
                reward_points=0,
                created_at=now,
            )
            session.add(record)
            user.invite_code_used = inviter_code
            push_notification(
                session,
                inviter.id,
                "invite",
                "好友已通过你的邀请码注册",
                f"{mask_name(user.nickname)} 已加入发小蜜。邀请奖励服务尚未接入，奖励暂不可领取。",
                link="/invites",
                created_at=now,
            )

    token_payload = create_token(session, user, user_agent)
    session.commit()
    session.refresh(user)
    return {**token_payload, "user": user_public(user)}


def login_user(session: Session, payload: LoginIn, user_agent: str = "") -> dict[str, Any]:
    identifier = payload.username.strip()
    user = session.scalar(select(UCUser).where(UCUser.username == identifier.lower()))
    if user is None:
        user = session.scalar(select(UCUser).where(UCUser.phone == identifier))
    if user is None or not verify_password(payload.password, user.password_hash):
        raise UCError("INVALID_CREDENTIALS", "用户名或密码不正确", 401)
    if user.status != "active":
        raise UCError("ACCOUNT_DISABLED", "账号不可用，请重新注册或联系客服", 403)
    user.last_login_at = utcnow()
    token_payload = create_token(session, user, user_agent)
    session.commit()
    session.refresh(user)
    return {**token_payload, "user": user_public(user)}


def authenticate_token(session: Session, token: str) -> tuple[UCUser, UCToken]:
    try:
        claims = decode_access_token(token)
    except Exception as exc:  # TokenError
        raise UCError(getattr(exc, "code", "TOKEN_INVALID"), getattr(exc, "message", "登录凭证无效"), 401) from exc
    token_row = session.get(UCToken, claims.jti)
    now = utcnow()
    if token_row is None or token_row.user_id != claims.subject or token_row.revoked_at is not None:
        raise UCError("TOKEN_INVALID", "登录凭证已失效，请重新登录", 401)
    if token_row.expires_at <= now:
        raise UCError("TOKEN_EXPIRED", "登录已过期，请重新登录", 401)
    user = session.get(UCUser, token_row.user_id)
    if user is None or user.status != "active":
        raise UCError("ACCOUNT_DISABLED", "账号不可用，请重新登录", 401)
    return user, token_row


def logout(session: Session, user: UCUser, token_row: UCToken) -> dict[str, Any]:
    if token_row.revoked_at is None:
        token_row.revoked_at = utcnow()
        session.commit()
    return {"message": "已退出登录"}
