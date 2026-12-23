"""管理后台接口：登录、看板、用户管理。"""
from __future__ import annotations

import math
import uuid

from fastapi import APIRouter, Depends, Query, Request

from app.api.deps import CurrentAdmin, DbSession, require_permission
from app.core.exceptions import NotFoundError
from app.core.rate_limit import enforce_rate_limit
from app.core.response import ApiResponse, ok
from app.schemas.admin import (
    AdminAuthResult,
    AdminLoginRequest,
    AdminOut,
    AdminUserDetail,
    AdminUserItem,
    DashboardOverview,
)
from app.schemas.auth import MessageResult, RefreshRequest, TokenPair
from app.schemas.common import PageData
from app.services import admin_service, auth_service

router = APIRouter(prefix="/admin", tags=["管理后台"])


@router.post("/auth/login", response_model=ApiResponse[AdminAuthResult], summary="管理员登录")
async def admin_login(payload: AdminLoginRequest, request: Request, db: DbSession) -> dict:
    await enforce_rate_limit(request, "admin_login", 8)
    ip = request.client.host if request.client else None
    admin, pair = await admin_service.authenticate_admin(db, payload.username, payload.password, ip)
    return ok(AdminAuthResult(token=pair, admin=admin_service.admin_to_schema(admin)), "登录成功")


@router.post("/auth/refresh", response_model=ApiResponse[TokenPair], summary="刷新管理员令牌")
async def admin_refresh(payload: RefreshRequest, db: DbSession) -> dict:
    pair = await auth_service.refresh_admin_tokens(db, payload.refresh_token)
    return ok(pair, "令牌已刷新")


@router.get("/auth/me", response_model=ApiResponse[AdminOut], summary="当前管理员信息")
async def admin_me(admin: CurrentAdmin) -> dict:
    return ok(admin_service.admin_to_schema(admin))


@router.post("/auth/logout", response_model=ApiResponse[MessageResult], summary="管理员退出")
async def admin_logout(request: Request, admin: CurrentAdmin, db: DbSession) -> dict:
    ip = request.client.host if request.client else None
    await admin_service.admin_logout(db, admin, ip)
    return ok(MessageResult(message="已退出管理后台", action="relogin"), "已退出登录")


@router.get("/dashboard/overview", response_model=ApiResponse[DashboardOverview], summary="运营数据看板")
async def dashboard_overview(
    db: DbSession,
    admin=Depends(require_permission("dashboard:view")),
    range_days: int = Query(default=7, ge=1, le=30),
) -> dict:
    data = await admin_service.build_dashboard(db, range_days=range_days)
    return ok(data)


@router.get("/users", response_model=ApiResponse[PageData[AdminUserItem]], summary="用户列表（脱敏）")
async def admin_users(
    db: DbSession,
    admin=Depends(require_permission("users:view")),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    keyword: str | None = Query(default=None, max_length=60),
    status: str | None = Query(default=None, pattern="^(active|disabled|deleted)$"),
    user_type: str | None = Query(default=None, pattern="^(formal|demo)$"),
) -> dict:
    items, total = await admin_service.list_users(
        db, page=page, page_size=page_size, keyword=keyword, status=status, user_type=user_type
    )
    return ok(
        PageData[AdminUserItem](
            items=items, page=page, page_size=page_size, total=total, has_more=page * page_size < total
        )
    )


@router.get("/users/{user_id}", response_model=ApiResponse[AdminUserDetail], summary="用户详情（脱敏）")
async def admin_user_detail(
    user_id: uuid.UUID,
    db: DbSession,
    admin=Depends(require_permission("users:view")),
) -> dict:
    detail = await admin_service.get_user_detail(db, user_id)
    if not detail:
        raise NotFoundError("用户不存在")
    return ok(detail)
