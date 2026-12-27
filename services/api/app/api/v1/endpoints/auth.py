"""认证接口。"""
from __future__ import annotations

from fastapi import APIRouter, Depends, Request

from app.api.deps import CurrentUser, DbSession
from app.core.config import settings
from app.core.rate_limit import client_ip, enforce_rate_limit
from app.core.response import ApiResponse, ok
from app.schemas.auth import (
    AuthResult,
    LoginRequest,
    LogoutRequest,
    LogoutResult,
    RefreshRequest,
    RegisterRequest,
    TokenPair,
    WechatLoginRequest,
)
from app.services import auth_service

router = APIRouter(prefix="/auth", tags=["认证"])


@router.post("/register", response_model=ApiResponse[AuthResult], summary="注册账号")
async def register(payload: RegisterRequest, request: Request, db: DbSession) -> dict:
    await enforce_rate_limit(request, "register", settings.RATE_LIMIT_REGISTER_PER_MINUTE)
    result = await auth_service.register_user(db, payload, request)
    return ok(result, "注册成功")


@router.post("/login", response_model=ApiResponse[AuthResult], summary="账号密码登录")
async def login(payload: LoginRequest, request: Request, db: DbSession) -> dict:
    await enforce_rate_limit(request, "login", settings.RATE_LIMIT_LOGIN_PER_MINUTE)
    result = await auth_service.login_user(db, payload.account, payload.password, request)
    return ok(result, "登录成功")


@router.post("/refresh", response_model=ApiResponse[AuthResult], summary="刷新访问令牌（自动轮换）")
async def refresh(payload: RefreshRequest, db: DbSession) -> dict:
    result = await auth_service.refresh_tokens(db, payload.refresh_token)
    return ok(result, "令牌已刷新")


@router.post("/logout", response_model=ApiResponse[LogoutResult], summary="退出登录")
async def logout(payload: LogoutRequest, request: Request, db: DbSession, user: CurrentUser) -> dict:
    revoked = await auth_service.logout_user(db, user, payload, request.state.auth_session_id)
    return ok(LogoutResult(revoked=revoked, all_devices=payload.all_devices), "已退出登录")


@router.post("/wechat", response_model=ApiResponse[AuthResult], summary="微信小程序登录（需配置 AppID/Secret）")
async def wechat_login(payload: WechatLoginRequest, request: Request, db: DbSession) -> dict:
    await enforce_rate_limit(request, "login", settings.RATE_LIMIT_LOGIN_PER_MINUTE)
    result = await auth_service.login_wechat(db, payload.code, payload.nickname, payload.avatar_url, request)
    return ok(result, "登录成功")


@router.post("/demo", response_model=ApiResponse[AuthResult], summary="演示模式一键登录（仅 DEMO_MODE 开启时可用）")
async def demo_login(request: Request, db: DbSession) -> dict:
    # 演示登录会签发令牌并创建/复用演示账号，同样需要按 IP 限流，
    # 避免被用于批量探测账号或放大数据库写入。
    await enforce_rate_limit(request, "demo", settings.RATE_LIMIT_LOGIN_PER_MINUTE)
    result = await auth_service.login_demo(db, request)
    return ok(result, "已进入演示模式")
