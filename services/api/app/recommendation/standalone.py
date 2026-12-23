"""独立运行入口（仅第四阶段模块）：uvicorn app.recommendation.standalone:app --port 8004

合并到主服务时不需要本文件，只需：
    from app.recommendation.api import router as recommendation_router
    app.include_router(recommendation_router)
并保留本文件的异常处理/请求 ID 约定（或由主服务统一处理）。
"""
from __future__ import annotations

import logging
import uuid

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from .api import router
from .constants import ENGINE_VERSION

logger = logging.getLogger("hairbee.recommendation.api")


def create_app() -> FastAPI:
    app = FastAPI(
        title="发小蜜 HairBee · 第四阶段（推荐引擎 / 知识库 / 商品库）",
        version=ENGINE_VERSION,
        description=(
            "独立开发工作区（feature/04-recommendation）。所有 /api/v1 接口返回统一结构 "
            "{code, message, data, request_id}；管理端接口需 X-Admin-Token 请求头；"
            "商品与知识数据默认使用明确标识的演示数据集，不包含真实品牌、真实价格或购买链接。"
        ),
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=False,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.middleware("http")
    async def _request_id_middleware(request: Request, call_next):  # type: ignore[no-untyped-def]
        rid = request.headers.get("X-Request-Id") or uuid.uuid4().hex
        request.state.request_id = rid
        response = await call_next(request)
        response.headers["X-Request-Id"] = rid
        return response

    @app.exception_handler(RequestValidationError)
    async def _validation_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
        errors = [
            {"loc": ".".join(str(p) for p in e.get("loc", [])), "msg": str(e.get("msg", ""))}
            for e in exc.errors()[:20]
        ]
        return JSONResponse(
            status_code=422,
            content={
                "code": 43101,
                "message": "请求参数校验失败",
                "data": None,
                "request_id": getattr(request.state, "request_id", None),
                "detail": {"error_key": "RECO_VALIDATION_FAILED", "errors": errors},
            },
        )

    from .errors import RecoError
    from starlette.exceptions import HTTPException as StarletteHTTPException

    @app.exception_handler(StarletteHTTPException)
    async def _http_error_handler(request: Request, exc: StarletteHTTPException) -> JSONResponse:
        code = 43404 if exc.status_code == 404 else 43405 if exc.status_code == 405 else 43400
        message = "接口不存在" if exc.status_code == 404 else ("请求方法不允许" if exc.status_code == 405 else str(exc.detail))
        return JSONResponse(
            status_code=exc.status_code,
            content={
                "code": code,
                "message": message,
                "data": None,
                "request_id": getattr(request.state, "request_id", None),
                "detail": {"error_key": "RECO_ROUTE_NOT_FOUND" if exc.status_code == 404 else "RECO_HTTP_ERROR", "path": request.url.path},
            },
        )

    @app.exception_handler(RecoError)
    async def _reco_error_handler(request: Request, exc: RecoError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content=exc.to_payload(getattr(request.state, "request_id", None)),
        )

    @app.exception_handler(Exception)
    async def _unhandled_handler(request: Request, exc: Exception) -> JSONResponse:  # pragma: no cover
        logger.exception("unhandled error on %s", request.url.path)
        return JSONResponse(
            status_code=500,
            content={
                "code": 43999,
                "message": "服务内部错误",
                "data": None,
                "request_id": getattr(request.state, "request_id", None),
                "detail": {"error_key": "RECO_INTERNAL_ERROR", "error": exc.__class__.__name__},
            },
        )

    @app.get("/health", tags=["health"], summary="健康检查（不访问数据库）")
    async def health(request: Request) -> dict:
        return {
            "code": 0,
            "message": "ok",
            "data": {"status": "up", "module": "recommendation", "engine_version": ENGINE_VERSION},
            "request_id": getattr(request.state, "request_id", None),
        }

    app.include_router(router)
    return app


app = create_app()
