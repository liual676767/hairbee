"""密码哈希与 JWT 令牌工具。"""
from __future__ import annotations

import hashlib
import secrets
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any

import bcrypt
import jwt

from app.core.config import settings
from app.core.exceptions import ERR_TOKEN_EXPIRED, ERR_TOKEN_INVALID, UnauthorizedError

ACCESS = "access"
REFRESH = "refresh"


def hash_password(password: str) -> str:
    if len(password.encode("utf-8")) > 72:
        raise ValueError("密码过长")
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt(rounds=12)).decode("utf-8")


def verify_password(password: str, password_hash: str | None) -> bool:
    if not password_hash:
        return False
    try:
        return bcrypt.checkpw(password.encode("utf-8"), password_hash.encode("utf-8"))
    except ValueError:
        return False


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def create_token(
    *,
    subject: str,
    token_type: str,
    user_type: str,
    expires_delta: timedelta,
    extra: dict[str, Any] | None = None,
) -> tuple[str, str, datetime]:
    """返回 (token, jti, 过期时间 UTC)。"""
    now = datetime.now(timezone.utc)
    jti = uuid.uuid4().hex
    expire = now + expires_delta
    payload: dict[str, Any] = {
        "sub": str(subject),
        "typ": token_type,
        "utype": user_type,
        "jti": jti,
        "iss": settings.JWT_ISSUER,
        "iat": now,
        "exp": expire,
    }
    if extra:
        payload.update(extra)
    token = jwt.encode(payload, settings.SECRET_KEY, algorithm=settings.JWT_ALGORITHM)
    return token, jti, expire


def create_access_token(*, subject: str, user_type: str, session_id: str | None = None, is_demo: bool = False) -> tuple[str, datetime]:
    if settings.is_production and not session_id:
        raise ValueError("生产环境访问令牌必须绑定会话")
    token, _jti, expire = create_token(
        subject=subject,
        token_type=ACCESS,
        user_type=user_type,
        expires_delta=timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES),
        extra={"is_demo": is_demo, "sid": session_id},
    )
    return token, expire


def create_refresh_token(*, subject: str, user_type: str, is_demo: bool = False) -> tuple[str, str, datetime]:
    return create_token(
        subject=subject,
        token_type=REFRESH,
        user_type=user_type,
        expires_delta=timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS),
        extra={"is_demo": is_demo},
    )


def decode_token(token: str, expected_type: str | None = None) -> dict[str, Any]:
    try:
        payload = jwt.decode(
            token,
            settings.SECRET_KEY,
            algorithms=[settings.JWT_ALGORITHM],
            issuer=settings.JWT_ISSUER,
            options={"require": ["exp", "iat", "sub", "jti", "typ"]},
        )
    except jwt.ExpiredSignatureError as exc:
        raise UnauthorizedError("登录已过期，请重新登录", code=ERR_TOKEN_EXPIRED) from exc
    except jwt.PyJWTError as exc:
        raise UnauthorizedError("登录凭证无效", code=ERR_TOKEN_INVALID) from exc
    if expected_type and payload.get("typ") != expected_type:
        raise UnauthorizedError("登录凭证类型不正确", code=ERR_TOKEN_INVALID)
    return payload


def generate_user_no() -> str:
    """生成对用户展示的小蜜号：HX + 8 位大写字母数字。"""
    alphabet = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
    return "HX" + "".join(secrets.choice(alphabet) for _ in range(8))
