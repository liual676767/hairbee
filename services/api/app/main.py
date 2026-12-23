"""FastAPI 应用入口：中间件、异常处理、健康检查、生命周期。"""
from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.api.v1.router import api_router
from app.core.config import settings
from app.core.database import AsyncSessionLocal, engine
from app.core.exceptions import ERR_INTERNAL, ERR_NOT_FOUND, ERR_VALIDATION, AppError
from app.core.logging import setup_logging
from app.core.middleware import RequestContextMiddleware
from app.core.redis_client import close_redis, ping_redis
from app.core.response import fail
from app.services.seed_service import ensure_core_data

logger = logging.getLogger("hairbee.app")


@asynccontextmanager
async def lifespan(app: FastAPI):
    setup_logging()
    logger.info(
        "启动 %s v%s env=%s demo_mode=%s",
        settings.APP_NAME,
        settings.APP_VERSION,
        settings.APP_ENV,
        settings.DEMO_MODE,
    )
    try:
        async with AsyncSessionLocal() as session:
            await ensure_core_data(session)
    except Exception as exc:  # noqa: BLE001
        logger.error("启动引导数据检查失败（请确认数据库已迁移）: %s", exc)
    yield
    await close_redis()
    await engine.dispose()
    logger.info("服务已停止")


app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description=(
        "发小蜜（HairBee）后端 API。第一阶段已实现：系统配置、认证与令牌轮换、用户资料/偏好/授权/注销、"
        "独立演示模式、管理后台登录与真实运营看板。检测、知识库、推荐、养护等接口将在后续阶段按文档实现。"
    ),
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_url="/openapi.json",
    lifespan=lifespan,
)

app.add_middleware(RequestContextMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["X-Request-ID"],
)


# ----------------------------- 异常处理器 -----------------------------
@app.exception_handler(AppError)
async def handle_app_error(request: Request, exc: AppError) -> JSONResponse:
    return JSONResponse(
        status_code=exc.status_code,
        content=fail(exc.code, exc.message, exc.detail),
        headers=exc.headers,
    )


@app.exception_handler(RequestValidationError)
async def handle_validation_error(request: Request, exc: RequestValidationError) -> JSONResponse:
    fields = []
    for err in exc.errors():
        loc = ".".join(str(item) for item in err.get("loc", []) if item not in ("body", "query", "path"))
        msg = str(err.get("msg", "参数不合法")).replace("Value error, ", "")
        fields.append({"field": loc or "body", "message": msg})
    return JSONResponse(
        status_code=422,
        content=fail(ERR_VALIDATION, fields[0]["message"] if fields else "请求参数校验失败", fields),
    )


@app.exception_handler(StarletteHTTPException)
async def handle_http_exception(request: Request, exc: StarletteHTTPException) -> JSONResponse:
    messages = {404: "接口不存在", 405: "请求方法不被支持"}
    message = messages.get(exc.status_code, str(exc.detail) if exc.detail else "请求失败")
    code = ERR_NOT_FOUND if exc.status_code == 404 else exc.status_code * 100
    return JSONResponse(status_code=exc.status_code, content=fail(code, message), headers=getattr(exc, "headers", None))


@app.exception_handler(IntegrityError)
async def handle_integrity_error(request: Request, exc: IntegrityError) -> JSONResponse:
    logger.warning("数据库约束冲突: %s", exc.__class__.__name__)
    return JSONResponse(status_code=409, content=fail(40900, "数据已存在或与当前状态冲突，请刷新后重试"))


@app.exception_handler(SQLAlchemyError)
async def handle_db_error(request: Request, exc: SQLAlchemyError) -> JSONResponse:
    logger.exception("数据库操作异常")
    return JSONResponse(status_code=500, content=fail(ERR_INTERNAL, "数据服务暂时不可用，请稍后重试"))


@app.exception_handler(Exception)
async def handle_unexpected_error(request: Request, exc: Exception) -> JSONResponse:
    logger.exception("未处理的服务器异常: %s", exc.__class__.__name__)
    return JSONResponse(status_code=500, content=fail(ERR_INTERNAL, "服务器开小差了，请稍后重试"))


# ----------------------------- 基础路由 -----------------------------
@app.get("/health/live", tags=["健康检查"], summary="存活检查")
async def health_live() -> dict:
    return {"status": "ok", "service": settings.APP_NAME, "version": settings.APP_VERSION}


@app.get("/health/ready", tags=["健康检查"], summary="就绪检查（数据库/pgvector/Redis）")
async def health_ready() -> JSONResponse:
    checks: dict[str, dict] = {}
    overall_ok = True

    try:
        async with AsyncSessionLocal() as session:
            await session.execute(text("SELECT 1"))
            vector_version = await session.scalar(
                text("SELECT extversion FROM pg_extension WHERE extname = 'vector'")
            )
        checks["database"] = {"ok": True, "engine": "PostgreSQL"}
        checks["pgvector"] = {
            "ok": bool(vector_version),
            "version": vector_version,
            **({} if vector_version else {"message": "未启用 vector 扩展"}),
        }
        if not vector_version:
            overall_ok = False
    except Exception as exc:  # noqa: BLE001
        overall_ok = False
        checks["database"] = {"ok": False, "message": exc.__class__.__name__}

    redis_ok = await ping_redis()
    checks["redis"] = {"ok": redis_ok, "message": "PONG" if redis_ok else "连接失败"}
    if not redis_ok:
        overall_ok = False

    body = {"status": "ok" if overall_ok else "degraded", "checks": checks}
    if not overall_ok:
        return JSONResponse(status_code=503, content=body)
    return JSONResponse(status_code=200, content=body)


app.include_router(api_router, prefix=settings.API_V1_PREFIX)
