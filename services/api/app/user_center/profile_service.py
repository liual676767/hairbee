"""个人资料与手机号绑定。"""
from __future__ import annotations

import secrets
from datetime import timedelta
from typing import Any

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .auth_service import mask_phone, user_public
from .config import get_uc_config
from .errors import UCError
from .models import UCUser, UCVerificationCode
from .notify import push_notification
from .schemas import PhoneBindIn, PhoneSendIn, ProfileUpdateIn
from .security import hash_verification_code
from .sms import send_verification_code
from .timeutil import local_today, utcnow


def update_profile(session: Session, user: UCUser, payload: ProfileUpdateIn) -> dict[str, Any]:
    changes = payload.model_dump(exclude_unset=True)
    if "birthday" in changes and changes["birthday"] is not None:
        birthday = changes["birthday"]
        if birthday < birthday.__class__(1900, 1, 1) or birthday > local_today():
            raise UCError("INVALID_BIRTHDAY", "出生日期需在 1900-01-01 至今天之间", 400)
    for field in ("nickname", "avatar", "gender", "hair_type", "scalp_type", "bio"):
        if field in changes and changes[field] is None:
            raise UCError("INVALID_PROFILE_FIELD", f"字段 {field} 不能为空", 400)
    if "birthday" in changes and changes["birthday"] is None:
        user.birthday = None
        changes.pop("birthday")
    for field, value in changes.items():
        setattr(user, field, value)
    user.updated_at = utcnow()
    session.commit()
    session.refresh(user)
    # 第八阶段：统一入口下把个人中心修改的共享字段（昵称/性别/生日年份/签名）写回基础域，
    # 使 GET /api/v1/users/me 与个人中心一致；独立个人中心部署没有基础表时本调用自动跳过。
    from app.integration.profile_bridge import sync_uc_to_foundation

    sync_uc_to_foundation(user)
    return {"message": "个人资料已更新", "user": user_public(user)}


def send_phone_code(session: Session, user: UCUser, payload: PhoneSendIn) -> dict[str, Any]:
    config = get_uc_config()
    phone = payload.phone
    if user.phone == phone:
        raise UCError("PHONE_UNCHANGED", "该手机号已绑定当前账号，无需重复绑定", 400)
    occupied = session.scalar(select(UCUser.id).where(UCUser.phone == phone, UCUser.id != user.id))
    if occupied is not None:
        raise UCError("PHONE_ALREADY_BOUND", "该手机号已被其他账号绑定", 409)

    now = utcnow()
    latest = session.scalar(
        select(UCVerificationCode)
        .where(UCVerificationCode.user_id == user.id, UCVerificationCode.purpose == "bind_phone")
        .order_by(UCVerificationCode.created_at.desc())
        .limit(1)
    )
    if latest is not None and (now - latest.created_at).total_seconds() < config.sms_resend_seconds:
        retry_after = int(config.sms_resend_seconds - (now - latest.created_at).total_seconds())
        raise UCError(
            "SMS_RATE_LIMITED",
            f"验证码发送过于频繁，请 {max(1, retry_after)} 秒后再试",
            429,
            {"retry_after": max(1, retry_after)},
        )

    code = f"{secrets.randbelow(1_000_000):06d}"
    sms_result = send_verification_code(phone, code, config)
    # 发送成功（或本地适配器生成）后再作废旧验证码并落库新验证码。
    stale_codes = session.scalars(
        select(UCVerificationCode).where(
            UCVerificationCode.user_id == user.id,
            UCVerificationCode.purpose == "bind_phone",
            UCVerificationCode.consumed_at.is_(None),
        )
    ).all()
    for stale in stale_codes:
        stale.consumed_at = now
    session.add(
        UCVerificationCode(
            user_id=user.id,
            phone=phone,
            purpose="bind_phone",
            code_hash=hash_verification_code(code),
            expires_at=now + timedelta(seconds=config.sms_code_ttl_seconds),
            created_at=now,
        )
    )
    session.commit()
    body: dict[str, Any] = {
        "message": "验证码已生成",
        "phone_masked": mask_phone(phone),
        "expires_in": config.sms_code_ttl_seconds,
        "resend_after": config.sms_resend_seconds,
        **sms_result.public_dict(),
    }
    return body


def bind_phone(session: Session, user: UCUser, payload: PhoneBindIn) -> dict[str, Any]:
    config = get_uc_config()
    phone = payload.phone
    occupied = session.scalar(select(UCUser.id).where(UCUser.phone == phone, UCUser.id != user.id))
    if occupied is not None:
        raise UCError("PHONE_ALREADY_BOUND", "该手机号已被其他账号绑定", 409)

    now = utcnow()
    record = session.scalar(
        select(UCVerificationCode)
        .where(
            UCVerificationCode.user_id == user.id,
            UCVerificationCode.purpose == "bind_phone",
            UCVerificationCode.phone == phone,
            UCVerificationCode.consumed_at.is_(None),
        )
        .order_by(UCVerificationCode.created_at.desc())
        .limit(1)
    )
    if record is None:
        raise UCError("CODE_NOT_FOUND", "请先获取验证码", 400)
    if record.expires_at <= now:
        record.consumed_at = now
        session.commit()
        raise UCError("CODE_EXPIRED", "验证码已过期，请重新获取", 400)
    if record.attempts >= config.sms_max_attempts:
        raise UCError("CODE_ATTEMPTS_EXCEEDED", "验证码错误次数过多，请重新获取", 429)
    if hash_verification_code(payload.code) != record.code_hash:
        record.attempts += 1
        session.commit()
        remaining = max(0, config.sms_max_attempts - record.attempts)
        if remaining == 0:
            raise UCError("CODE_ATTEMPTS_EXCEEDED", "验证码错误次数过多，请重新获取", 429, {"attempts_remaining": 0})
        raise UCError("INVALID_VERIFICATION_CODE", "验证码不正确", 400, {"attempts_remaining": remaining})

    # 消费当前验证码，并顺手作废同一用户其他未消费验证码。
    other_codes = session.scalars(
        select(UCVerificationCode).where(
            UCVerificationCode.user_id == user.id,
            UCVerificationCode.consumed_at.is_(None),
        )
    ).all()
    for item in other_codes:
        item.consumed_at = now
    previous_phone = user.phone
    user.phone = phone
    user.phone_verified_at = now
    user.updated_at = now
    push_notification(
        session,
        user.id,
        "account",
        "手机号绑定成功",
        f"你的账号已绑定手机号 {mask_phone(phone)}，可用于登录与安全验证。",
        link="/phone",
        created_at=now,
    )
    try:
        session.commit()
    except IntegrityError as exc:
        session.rollback()
        raise UCError("PHONE_ALREADY_BOUND", "该手机号已被其他账号绑定", 409) from exc
    session.refresh(user)
    message = "手机号更换成功" if previous_phone else "手机号绑定成功"
    return {"message": message, "user": user_public(user)}
