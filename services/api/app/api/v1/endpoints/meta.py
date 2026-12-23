"""系统元信息与演示模式接口。"""
from __future__ import annotations

from fastapi import APIRouter

from app.api.deps import CurrentUser
from app.core.config import settings
from app.core.response import ApiResponse, ok
from app.schemas.meta import DemoOverview, FeatureFlags, MetaConfig
from app.services.demo_service import load_demo_overview

router = APIRouter(tags=["系统"])


@router.get("/meta/config", response_model=ApiResponse[MetaConfig], summary="获取客户端运行配置")
async def meta_config() -> dict:
    config = MetaConfig(
        app_name="发小蜜 HairBee",
        version=settings.APP_VERSION,
        app_env=settings.APP_ENV,
        mode="demo" if settings.DEMO_MODE else "production",
        timezone=settings.TIMEZONE,
        features=FeatureFlags(
            demo_mode=settings.DEMO_MODE,
            wechat_login=settings.wechat_login_configured,
            ai_analysis=False,
            knowledge_base=False,
            recommendation=False,
            care_plan=False,
            membership_payment=False,
        ),
    )
    return ok(config)


demo_router = APIRouter(prefix="/demo", tags=["演示模式"])


@demo_router.get("/overview", response_model=ApiResponse[DemoOverview], summary="获取演示数据快照（仅演示账号）")
async def demo_overview(user: CurrentUser) -> dict:
    if not user.is_demo:
        from app.core.exceptions import ERR_DEMO_ONLY, ForbiddenError

        raise ForbiddenError("演示数据仅对演示账号开放", code=ERR_DEMO_ONLY)
    return ok(load_demo_overview())
