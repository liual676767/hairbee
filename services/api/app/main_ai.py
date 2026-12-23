"""FastAPI 入口（第三阶段 AI 智能体，独立工作树 feature/03-ai-agents）。"""
from __future__ import annotations

import logging
import uuid
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

import httpx
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException as StarletteHTTPException

from .api.router import router as api_router
from .config import WEB_DIR, Settings, get_settings
from .errors import ServiceError
from .runtime import Runtime

logger = logging.getLogger("hairbee.main")

DESCRIPTION = """
发小蜜 HairBee 第三阶段核心 AI 服务：五个独立智能体（Orchestrator / Vision / HairProfile / Recommendation / Content）
通过显式状态机、统一 AI Gateway、PostgreSQL + pgvector 与 Redis 协同完成头皮发质分析。

**身份认证要求**：本阶段尚未接入第五阶段用户中心，所有接口为匿名会话模式（不可枚举 UUID 资源、不校验
`Authorization`）；请在内部联调环境使用，正式登录鉴权由第五阶段统一接入。
**诚实性约束**：未配置真实模型密钥 / 模型 ID 时，分析进入 `blocked_config` 并明确列出待接入服务，绝不伪造模型输出。
"""


def _find_web_dir() -> Path | None:
    candidates = [
        WEB_DIR / "dist",
        WEB_DIR / "dist" / "build" / "h5",
        WEB_DIR / "dist" / "h5",
        WEB_DIR / "build" / "h5",
    ]
    for candidate in candidates:
        if (candidate / "index.html").is_file():
            return candidate
    return None


def create_app(settings: Settings | None = None, http_transport: httpx.AsyncBaseTransport | None = None) -> FastAPI:
    cfg = settings or get_settings()
    logging.getLogger().setLevel(getattr(logging, cfg.log_level.upper(), logging.INFO))

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        runtime = Runtime(cfg, http_transport=http_transport)
        app.state.runtime = runtime
        await runtime.startup()
        try:
            yield
        finally:
            await runtime.shutdown()

    app = FastAPI(
        title="发小蜜 HairBee API",
        version=cfg.app_version,
        description=DESCRIPTION,
        lifespan=lifespan,
        openapi_tags=[
            {"name": "system", "description": "健康检查与服务状态"},
            {"name": "ai", "description": "AI 接入状态、调用统计与费用"},
            {"name": "analyses", "description": "分析任务生命周期与多智能体调度"},
            {"name": "photos", "description": "照片上传、本地技术质检与文件读取"},
            {"name": "questionnaire", "description": "问卷提交"},
            {"name": "report", "description": "报告读取与导出"},
            {"name": "traces", "description": "智能体运行日志、状态机事件、模型调用日志"},
        ],
    )
    app.state.settings = cfg
    app.add_middleware(
        CORSMiddleware,
        allow_origins=cfg.cors_origin_list,
        allow_credentials=False,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.middleware("http")
    async def request_id_middleware(request: Request, call_next):
        request_id = request.headers.get("X-Request-ID") or uuid.uuid4().hex[:16]
        request.state.request_id = request_id
        response = await call_next(request)
        response.headers["X-Request-ID"] = request_id
        return response

    @app.exception_handler(ServiceError)
    async def service_error_handler(request: Request, exc: ServiceError):
        return JSONResponse(
            status_code=exc.status_code,
            content={
                "error": {
                    "code": exc.code,
                    "message": exc.message,
                    "details": exc.details,
                    "request_id": getattr(request.state, "request_id", None),
                }
            },
        )

    @app.exception_handler(RequestValidationError)
    async def validation_error_handler(request: Request, exc: RequestValidationError):
        issues: list[dict[str, Any]] = []
        for err in exc.errors()[:20]:
            issues.append(
                {
                    "field": ".".join(str(p) for p in err.get("loc", [])),
                    "message": err.get("msg", "invalid"),
                    "type": err.get("type", "value_error"),
                }
            )
        return JSONResponse(
            status_code=422,
            content={
                "error": {
                    "code": "VALIDATION_ERROR",
                    "message": "请求参数校验失败",
                    "details": {"issues": issues},
                    "request_id": getattr(request.state, "request_id", None),
                }
            },
        )

    @app.exception_handler(StarletteHTTPException)
    async def http_error_handler(request: Request, exc: StarletteHTTPException):
        return JSONResponse(
            status_code=exc.status_code,
            content={
                "error": {
                    "code": f"HTTP_{exc.status_code}",
                    "message": str(exc.detail),
                    "details": {},
                    "request_id": getattr(request.state, "request_id", None),
                }
            },
        )

    @app.exception_handler(Exception)
    async def unhandled_error_handler(request: Request, exc: Exception):
        logger.exception("未处理异常 request_id=%s", getattr(request.state, "request_id", None))
        return JSONResponse(
            status_code=500,
            content={
                "error": {
                    "code": "INTERNAL_ERROR",
                    "message": "服务器内部错误，请稍后重试",
                    "details": {},
                    "request_id": getattr(request.state, "request_id", None),
                }
            },
        )

    app.include_router(api_router)

    web_dir = _find_web_dir()
    if web_dir is not None:
        app.mount("/", StaticFiles(directory=str(web_dir), html=True), name="web")
    else:

        @app.get("/", include_in_schema=False)
        def root() -> dict[str, Any]:
            return {
                "service": cfg.app_name,
                "version": cfg.app_version,
                "docs": "/docs",
                "message": "前端构建产物尚未生成（apps/web），当前仅 API 可用。",
            }

    return app


app = create_app()
