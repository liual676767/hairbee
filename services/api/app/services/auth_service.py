"""认证领域服务：注册、登录、令牌轮换、登出、微信/演示入口。"""
from __future__ import annotations

import logging
import re
from datetime import datetime, timezone
from urllib.parse import urlencode

import httpx
from fastapi import Request
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.exceptions import (
    ERR_ACCOUNT_DISABLED,
    ERR_CONFLICT,
    ERR_DEMO_ONLY,
    ERR_PROVIDER_NOT_CONFIGURED,
    AppError,
    ConflictError,
    ForbiddenError,
    UnauthorizedError,
)
from app.core.rate_limit import client_ip
from app.core.redis_client import get_redis
from app.core.response import get_request_id
from app.core.security import (
    REFRESH,
    create_access_token,
    create_refresh_token,
    decode_token,
    generate_user_no,
    hash_password,
    hash_token,
    verify_password,
)
from app.core.config import settings as app_settings
from app.models.account import (
    AuditLog,
    RefreshToken,
    User,
    UserConsent,
    UserIdentity,
    UserPreference,
    UserProfile,
)
from app.schemas.auth import AuthResult, LogoutRequest, RegisterRequest, TokenPair, UserOut
from app.services.seed_service import ensure_demo_user
from app.utils.timeutil import now_utc

logger = logging.getLogger(__name__)

PHONE_RE = re.compile(r"^1[3-9]\d{9}$")
EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$")


def classify_account(account: str) -> tuple[str, str]:
    """返回 (类型 phone/email, 规范化账号)；不合法则抛出参数错误。"""
    normalized = account.strip().lower()
    if PHONE_RE.match(normalized):
        return "phone", normalized
    if EMAIL_RE.match(normalized):
        return "email", normalized
    raise AppError(42200, "请输入正确的手机号或邮箱", 422)


def _token_pair(access: str, refresh: str) -> TokenPair:
    return TokenPair(
        access_token=access,
        refresh_token=refresh,
        expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        refresh_expires_in=settings.REFRESH_TOKEN_EXPIRE_DAYS * 86400,
    )


async def issue_token_pair(
    db: AsyncSession, *, subject, user_type: str, is_demo: bool = False
) -> tuple[TokenPair, str]:
    refresh, jti, expire = create_refresh_token(subject=str(subject), user_type=user_type, is_demo=is_demo)
    access, _ = create_access_token(
        subject=str(subject), user_type=user_type, is_demo=is_demo, session_id=jti
    )
    db.add(
        RefreshToken(
            user_id=subject,
            jti=jti,
            token_hash=hash_token(refresh),
            user_type=user_type,
            expires_at=expire,
        )
    )
    await db.flush()
    return _token_pair(access, refresh), jti


def add_audit(
    db: AsyncSession,
    *,
    actor_id,
    actor_type: str,
    action: str,
    resource: str,
    resource_id: str | None = None,
    detail: dict | None = None,
    ip: str | None = None,
) -> None:
    db.add(
        AuditLog(
            actor_id=actor_id,
            actor_type=actor_type,
            action=action,
            resource=resource,
            resource_id=resource_id,
            detail=detail,
            ip=ip,
            request_id=get_request_id(),
        )
    )


async def _unique_user_no(db: AsyncSession) -> str:
    for _ in range(8):
        candidate = generate_user_no()
        exists = await db.scalar(select(User.id).where(User.user_no == candidate))
        if not exists:
            return candidate
    raise AppError(50000, "生成小蜜号失败，请稍后重试", 500)


async def register_user(db: AsyncSession, payload: RegisterRequest, request: Request) -> AuthResult:
    account_type, account = classify_account(payload.account)
    existing = await db.scalar(
        select(User.id).where((User.email == account) | (User.phone == account))
    )
    if existing:
        raise ConflictError("该手机号或邮箱已注册，请直接登录")

    user = User(
        user_no=await _unique_user_no(db),
        nickname=payload.nickname,
        email=account if account_type == "email" else None,
        phone=account if account_type == "phone" else None,
        password_hash=hash_password(payload.password),
        status="active",
        is_demo=False,
        membership_level="normal",
    )
    db.add(user)
    try:
        await db.flush()
    except IntegrityError as exc:
        await db.rollback()
        raise ConflictError("该手机号或邮箱已注册，请直接登录") from exc

    db.add(UserProfile(user_id=user.id))
    db.add(UserPreference(user_id=user.id))
    db.add(
        UserIdentity(
            user_id=user.id,
            provider="password",
            provider_uid=account,
        )
    )
    now = now_utc()
    for consent_type in ("privacy_policy", "terms_of_service"):
        db.add(
            UserConsent(
                user_id=user.id,
                consent_type=consent_type,
                version="1.0",
                granted=True,
                granted_at=now,
                source="register",
            )
        )
    add_audit(
        db,
        actor_id=user.id,
        actor_type="user",
        action="user.register",
        resource="user",
        resource_id=str(user.id),
        detail={"account_type": account_type},
        ip=client_ip(request),
    )
    try:
        await db.commit()
    except IntegrityError as exc:
        await db.rollback()
        raise ConflictError("该手机号或邮箱已注册，请直接登录") from exc

    pair, _jti = await issue_token_pair(db, subject=user.id, user_type="user", is_demo=False)
    await db.commit()
    await db.refresh(user)
    return AuthResult(token=pair, user=UserOut.model_validate(user), is_demo=False)


async def login_user(db: AsyncSession, account: str, password: str, request: Request) -> AuthResult:
    normalized = account.strip().lower()
    user = await db.scalar(select(User).where((User.email == normalized) | (User.phone == normalized)))
    if not user or not verify_password(password, user.password_hash):
        raise AppError(40100, "账号或密码不正确", 401, headers={"WWW-Authenticate": "Bearer"})
    if user.is_demo:
        raise ForbiddenError("演示账号请从演示入口进入", code=ERR_DEMO_ONLY)
    if user.status != "active":
        raise ForbiddenError("账号已被停用或注销，无法登录", code=ERR_ACCOUNT_DISABLED)

    now = now_utc()
    user.last_login_at = now
    add_audit(
        db,
        actor_id=user.id,
        actor_type="user",
        action="user.login",
        resource="user",
        resource_id=str(user.id),
        ip=client_ip(request),
    )
    await db.commit()
    pair, _jti = await issue_token_pair(db, subject=user.id, user_type="user", is_demo=False)
    await db.commit()
    await db.refresh(user)
    return AuthResult(token=pair, user=UserOut.model_validate(user), is_demo=False)


async def login_demo(db: AsyncSession, request: Request) -> AuthResult:
    if not settings.DEMO_MODE:
        raise ForbiddenError("演示模式未开启，当前为正式环境", code=ERR_DEMO_ONLY)
    user = await ensure_demo_user(db)
    user.last_login_at = now_utc()
    await db.commit()
    await db.refresh(user)
    pair, _jti = await issue_token_pair(db, subject=user.id, user_type="user", is_demo=True)
    await db.commit()
    add_audit(
        db,
        actor_id=user.id,
        actor_type="user",
        action="demo.login",
        resource="demo",
        resource_id=str(user.id),
        ip=client_ip(request),
    )
    await db.commit()
    return AuthResult(token=pair, user=UserOut.model_validate(user), is_demo=True)


async def login_wechat(db: AsyncSession, code: str, nickname: str | None, avatar_url: str | None, request: Request) -> AuthResult:
    if not settings.wechat_login_configured:
        raise AppError(
            ERR_PROVIDER_NOT_CONFIGURED,
            "微信登录尚未配置，请在服务端配置 WECHAT_APP_ID 与 WECHAT_APP_SECRET 后启用",
            503,
        )
    params = {
        "appid": settings.WECHAT_APP_ID,
        "secret": settings.WECHAT_APP_SECRET,
        "js_code": code,
        "grant_type": "authorization_code",
    }
    url = "https://api.weixin.qq.com/sns/jscode2session?" + urlencode(params)
    try:
        async with httpx.AsyncClient(timeout=8.0) as client:
            resp = await client.get(url)
            resp.raise_for_status()
            data = resp.json()
    except httpx.HTTPError as exc:
        logger.warning("微信 jscode2session 调用失败: %s", exc)
        raise AppError(50300, "微信登录服务暂时不可用，请稍后重试或使用账号密码登录", 503) from exc

    openid = data.get("openid")
    if not openid:
        logger.warning("微信登录返回异常: errcode=%s errmsg=%s", data.get("errcode"), data.get("errmsg"))
        raise AppError(40100, "微信授权失败，请重新发起登录", 401)

    identity = await db.scalar(
        select(UserIdentity).where(UserIdentity.provider == "wechat", UserIdentity.provider_uid == openid)
    )
    if identity:
        user = await db.get(User, identity.user_id)
        if not user or user.status != "active":
            raise ForbiddenError("账号已被停用或注销，无法登录", code=ERR_ACCOUNT_DISABLED)
    else:
        user = User(
            user_no=await _unique_user_no(db),
            nickname=nickname or "微信用户",
            avatar_url=avatar_url,
            status="active",
            is_demo=False,
        )
        db.add(user)
        await db.flush()
        db.add(UserProfile(user_id=user.id))
        db.add(UserPreference(user_id=user.id))
        db.add(UserIdentity(user_id=user.id, provider="wechat", provider_uid=openid))
    user.last_login_at = now_utc()
    add_audit(
        db,
        actor_id=user.id,
        actor_type="user",
        action="user.login_wechat",
        resource="user",
        resource_id=str(user.id),
        ip=client_ip(request),
    )
    await db.commit()
    await db.refresh(user)
    pair, _jti = await issue_token_pair(db, subject=user.id, user_type="user", is_demo=False)
    await db.commit()
    return AuthResult(token=pair, user=UserOut.model_validate(user), is_demo=False)


async def refresh_tokens(db: AsyncSession, refresh_token: str) -> AuthResult:
    payload = decode_token(refresh_token, expected_type=REFRESH)
    if payload.get("utype") != "user":
        raise UnauthorizedError("刷新凭证类型不正确", 40102)
    jti = payload["jti"]
    record = await db.scalar(select(RefreshToken).where(RefreshToken.jti == jti).with_for_update())
    if (
        not record or record.user_type != payload["utype"] or str(record.user_id) != payload["sub"]
        or record.revoked_at is not None or record.token_hash != hash_token(refresh_token)
    ):
        raise UnauthorizedError("刷新凭证无效或已失效，请重新登录", 40102)
    if record.expires_at <= now_utc():
        raise UnauthorizedError("登录已过期，请重新登录", 40101)

    user = await db.get(User, record.user_id)
    if not user or user.status != "active":
        raise UnauthorizedError("账号状态异常，请重新登录", 40100)
    if user.is_demo and not settings.DEMO_MODE:
        raise ForbiddenError("演示模式未开启", code=ERR_DEMO_ONLY)

    new_pair, new_jti = await issue_token_pair(db, subject=user.id, user_type="user", is_demo=user.is_demo)
    record.revoked_at = now_utc()
    record.replaced_by_jti = new_jti
    await db.commit()
    await db.refresh(user)
    return AuthResult(token=new_pair, user=UserOut.model_validate(user), is_demo=user.is_demo)


async def refresh_admin_tokens(db: AsyncSession, refresh_token: str) -> TokenPair:
    payload = decode_token(refresh_token, expected_type=REFRESH)
    if payload.get("utype") != "admin":
        raise UnauthorizedError("刷新凭证类型不正确", 40102)
    jti = payload["jti"]
    record = await db.scalar(select(RefreshToken).where(RefreshToken.jti == jti).with_for_update())
    if (
        not record or record.user_type != payload["utype"] or str(record.user_id) != payload["sub"]
        or record.revoked_at is not None or record.token_hash != hash_token(refresh_token)
    ):
        raise UnauthorizedError("刷新凭证无效或已失效，请重新登录", 40102)
    if record.expires_at <= now_utc():
        raise UnauthorizedError("登录已过期，请重新登录", 40101)
    from app.models.account import AdminUser

    admin = await db.get(AdminUser, record.user_id)
    if not admin or admin.status != "active":
        raise ForbiddenError("管理员账号不可用", code=ERR_ACCOUNT_DISABLED)
    new_pair, new_jti = await issue_token_pair(db, subject=admin.id, user_type="admin")
    record.revoked_at = now_utc()
    record.replaced_by_jti = new_jti
    await db.commit()
    return new_pair


async def logout_user(db: AsyncSession, user: User, payload: LogoutRequest, session_id: str) -> int:
    now = now_utc()
    if payload.all_devices:
        result = await db.execute(
            update(RefreshToken)
            .where(RefreshToken.user_id == user.id, RefreshToken.user_type == "user", RefreshToken.revoked_at.is_(None))
            .values(revoked_at=now)
        )
        await db.commit()
        return result.rowcount or 0

    # Only the authenticated session can be revoked, even if the browser
    # lost its refresh token or sent an outdated one after rotation.
    result = await db.execute(
        update(RefreshToken)
        .where(
            RefreshToken.user_id == user.id,
            RefreshToken.user_type == "user",
            RefreshToken.jti == session_id,
            RefreshToken.revoked_at.is_(None),
        )
        .values(revoked_at=now)
    )
    await db.commit()
    return result.rowcount or 0
