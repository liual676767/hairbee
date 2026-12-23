"""FastAPI 依赖：数据库会话、当前用户/管理员、权限校验、客户端 IP。"""
from __future__ import annotations

from typing import Annotated

from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.database import get_db
from app.core.exceptions import (
    ERR_ACCOUNT_DISABLED,
    ERR_DEMO_ONLY,
    ERR_FORBIDDEN,
    ERR_TOKEN_INVALID,
    ForbiddenError,
    UnauthorizedError,
)
from app.core.security import ACCESS, decode_token
from app.models.account import AdminUser, User

bearer_scheme = HTTPBearer(auto_error=False, description="Bearer 访问令牌")

DbSession = Annotated[AsyncSession, Depends(get_db)]


def get_client_ip(request: Request) -> str | None:
    return request.client.host if request.client else None


async def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: AsyncSession = Depends(get_db),
) -> User:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise UnauthorizedError("请先登录")
    payload = decode_token(credentials.credentials, expected_type=ACCESS)
    if payload.get("utype") != "user":
        raise UnauthorizedError("登录凭证类型不正确", code=ERR_TOKEN_INVALID)
    user = await db.get(User, payload["sub"])
    if not user:
        raise UnauthorizedError("账号不存在或登录已失效")
    if user.status != "active":
        raise ForbiddenError("账号已被停用或注销", code=ERR_ACCOUNT_DISABLED)
    if user.is_demo and not settings.DEMO_MODE:
        raise ForbiddenError("演示模式未开启", code=ERR_DEMO_ONLY)
    return user


async def get_current_admin(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: AsyncSession = Depends(get_db),
) -> AdminUser:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise UnauthorizedError("请先登录管理后台")
    payload = decode_token(credentials.credentials, expected_type=ACCESS)
    if payload.get("utype") != "admin":
        raise UnauthorizedError("请使用管理员账号登录", code=ERR_FORBIDDEN)
    admin = await db.scalar(select(AdminUser).where(AdminUser.id == payload["sub"]))
    if not admin:
        raise UnauthorizedError("管理员账号不存在或登录已失效")
    if admin.status != "active":
        raise ForbiddenError("管理员账号已被停用", code=ERR_ACCOUNT_DISABLED)
    return admin


def require_permission(permission_code: str):
    async def _checker(admin: AdminUser = Depends(get_current_admin)) -> AdminUser:
        granted = {p.code for p in admin.role.permissions} if admin.role else set()
        if permission_code not in granted:
            raise ForbiddenError(f"缺少操作权限：{permission_code}", code=ERR_FORBIDDEN)
        return admin

    return _checker


CurrentUser = Annotated[User, Depends(get_current_user)]
CurrentAdmin = Annotated[AdminUser, Depends(get_current_admin)]
