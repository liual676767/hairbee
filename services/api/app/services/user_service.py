"""用户资料、偏好、授权与账号注销服务。"""
from __future__ import annotations

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.exceptions import ERR_DEMO_ONLY, AppError, ForbiddenError
from app.core.security import verify_password
from app.models.account import (
    DeletionRequest,
    RefreshToken,
    User,
    UserConsent,
    UserPreference,
    UserProfile,
)
from app.schemas.auth import UserOut
from app.schemas.user import (
    AccountDeleteRequest,
    ConsentCreate,
    ConsentOut,
    PreferenceOut,
    PreferenceUpdate,
    UserUpdate,
)
from app.services.auth_service import add_audit
from app.utils.timeutil import now_utc


def serialize_me(user: User) -> dict:
    profile = user.profile
    preference = user.preference
    return {
        "user": UserOut.model_validate(user).model_dump(mode="json"),
        "profile": {
            "gender": profile.gender if profile else None,
            "birth_year": profile.birth_year if profile else None,
            "city": profile.city if profile else None,
            "bio": profile.bio if profile else None,
        },
        "preference": PreferenceOut.model_validate(preference).model_dump(mode="json") if preference else None,
    }


async def update_me(db: AsyncSession, user: User, payload: UserUpdate, ip: str | None) -> dict:
    fields = payload.model_fields_set
    if "nickname" in fields and payload.nickname:
        user.nickname = payload.nickname
    if "avatar_url" in fields:
        user.avatar_url = payload.avatar_url

    profile_fields = {"gender", "birth_year", "city", "bio"}
    if fields & profile_fields:
        profile = await db.get(UserProfile, user.id)
        if not profile:
            profile = UserProfile(user_id=user.id)
            db.add(profile)
        for key in fields & profile_fields:
            setattr(profile, key, getattr(payload, key))
    add_audit(
        db,
        actor_id=user.id,
        actor_type="user",
        action="user.update_profile",
        resource="user",
        resource_id=str(user.id),
        detail={"fields": sorted(fields)},
        ip=ip,
    )
    await db.commit()
    await db.refresh(user)
    return serialize_me(user)


async def get_preferences(db: AsyncSession, user: User) -> PreferenceOut:
    preference = await db.get(UserPreference, user.id)
    if not preference:
        preference = UserPreference(user_id=user.id)
        db.add(preference)
        await db.commit()
        await db.refresh(preference)
    return PreferenceOut.model_validate(preference)


async def update_preferences(db: AsyncSession, user: User, payload: PreferenceUpdate) -> PreferenceOut:
    preference = await db.get(UserPreference, user.id)
    if not preference:
        preference = UserPreference(user_id=user.id)
        db.add(preference)
        await db.flush()
    for key in payload.model_fields_set:
        value = getattr(payload, key)
        if value is not None:
            setattr(preference, key, value)
    if preference.budget_min is not None and preference.budget_max is not None and preference.budget_min > preference.budget_max:
        raise AppError(42200, "最低预算不能高于最高预算", 422)
    await db.commit()
    await db.refresh(preference)
    return PreferenceOut.model_validate(preference)


async def list_consents(db: AsyncSession, user: User) -> list[ConsentOut]:
    rows = (
        await db.scalars(
            select(UserConsent).where(UserConsent.user_id == user.id).order_by(UserConsent.created_at.desc())
        )
    ).all()
    return [ConsentOut.model_validate(row) for row in rows]


async def upsert_consent(db: AsyncSession, user: User, payload: ConsentCreate, ip: str | None) -> ConsentOut:
    row = await db.scalar(
        select(UserConsent).where(
            UserConsent.user_id == user.id,
            UserConsent.consent_type == payload.consent_type,
            UserConsent.version == payload.version,
        )
    )
    now = now_utc()
    if row:
        row.granted = payload.granted
        row.source = payload.source
        if payload.granted:
            row.granted_at = now
            row.revoked_at = None
        else:
            row.revoked_at = now
    else:
        row = UserConsent(
            user_id=user.id,
            consent_type=payload.consent_type,
            version=payload.version,
            granted=payload.granted,
            granted_at=now if payload.granted else None,
            revoked_at=None if payload.granted else now,
            source=payload.source,
        )
        db.add(row)
    add_audit(
        db,
        actor_id=user.id,
        actor_type="user",
        action="user.consent",
        resource="consent",
        resource_id=payload.consent_type,
        detail={"granted": payload.granted, "version": payload.version},
        ip=ip,
    )
    await db.commit()
    await db.refresh(row)
    return ConsentOut.model_validate(row)


async def delete_account(db: AsyncSession, user: User, payload: AccountDeleteRequest, ip: str | None) -> None:
    if user.is_demo:
        raise ForbiddenError("演示账号不支持注销", code=ERR_DEMO_ONLY)
    if user.password_hash and not verify_password(payload.password or "", user.password_hash):
        raise AppError(40100, "当前密码不正确，无法注销账号", 401)

    now = now_utc()
    # 匿名化保留统计记录，登录凭证与手机号/邮箱立即清除
    user.status = "deleted"
    user.nickname = "已注销用户"
    user.email = None
    user.phone = None
    user.password_hash = None
    user.avatar_url = None
    await db.execute(
        update(RefreshToken)
        .where(RefreshToken.user_id == user.id, RefreshToken.revoked_at.is_(None))
        .values(revoked_at=now)
    )
    db.add(DeletionRequest(user_id=user.id, reason=payload.reason, status="completed", processed_at=now))
    add_audit(
        db,
        actor_id=user.id,
        actor_type="user",
        action="user.delete_account",
        resource="user",
        resource_id=str(user.id),
        ip=ip,
    )
    await db.commit()
