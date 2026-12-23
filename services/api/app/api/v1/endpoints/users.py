"""当前用户资料、偏好与授权接口。"""
from __future__ import annotations

from fastapi import APIRouter, Request

from app.api.deps import CurrentUser, DbSession
from app.core.rate_limit import client_ip
from app.core.response import ApiResponse, ok
from app.schemas.auth import MessageResult
from app.schemas.user import (
    AccountDeleteRequest,
    ConsentCreate,
    ConsentOut,
    MeOut,
    PreferenceOut,
    PreferenceUpdate,
    UserUpdate,
)
from app.services import user_service

router = APIRouter(prefix="/users", tags=["用户"])


@router.get("/me", response_model=ApiResponse[MeOut], summary="获取当前用户资料")
async def get_me(user: CurrentUser, db: DbSession) -> dict:
    # 重新加载关联数据，确保读取最新资料
    await db.refresh(user, attribute_names=["profile", "preference"])
    return ok(user_service.serialize_me(user))


@router.patch("/me", response_model=ApiResponse[MeOut], summary="更新当前用户资料（PATCH）")
@router.put("/me", response_model=ApiResponse[MeOut], summary="更新当前用户资料（PUT，小程序端兼容）")
async def patch_me(payload: UserUpdate, request: Request, user: CurrentUser, db: DbSession) -> dict:
    data = await user_service.update_me(db, user, payload, client_ip(request))
    return ok(data, "资料已更新")


@router.get("/me/preferences", response_model=ApiResponse[PreferenceOut], summary="获取洗护偏好")
async def get_preferences(user: CurrentUser, db: DbSession) -> dict:
    return ok(await user_service.get_preferences(db, user))


@router.put("/me/preferences", response_model=ApiResponse[PreferenceOut], summary="更新洗护偏好")
async def put_preferences(payload: PreferenceUpdate, user: CurrentUser, db: DbSession) -> dict:
    data = await user_service.update_preferences(db, user, payload)
    return ok(data, "偏好已保存")


@router.get("/me/consents", response_model=ApiResponse[list[ConsentOut]], summary="查看授权记录")
async def get_consents(user: CurrentUser, db: DbSession) -> dict:
    return ok(await user_service.list_consents(db, user))


@router.post("/me/consents", response_model=ApiResponse[ConsentOut], summary="记录或撤回授权")
async def post_consent(payload: ConsentCreate, request: Request, user: CurrentUser, db: DbSession) -> dict:
    data = await user_service.upsert_consent(db, user, payload, client_ip(request))
    return ok(data, "授权状态已更新")


@router.delete("/me", response_model=ApiResponse[MessageResult], summary="注销账号")
async def delete_me(payload: AccountDeleteRequest, request: Request, user: CurrentUser, db: DbSession) -> dict:
    await user_service.delete_account(db, user, payload, client_ip(request))
    return ok(MessageResult(message="账号已注销，登录凭证已全部失效", action="relogin"), "账号已注销")
