"""发小蜜 HairBee 个人中心服务入口（第五阶段）。

仅挂载 /api/v1/auth 与 /api/v1/user-center，以及构建后的个人中心前端静态资源。
不修改其他并行任务模块；跨模块整合由第六阶段统一完成。
"""
from __future__ import annotations

import logging
import os
from datetime import date
from functools import lru_cache
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from .config import PROJECT_ROOT, get_settings
from .user_center import models as _uc_models  # noqa: F401  — 注册 uc_ 表到 Base.metadata
from .user_center.config import get_uc_config
from .user_center.db import UCDatabase
from .user_center.errors import UCError
from .user_center.router import auth_router, uc_router
from .user_center.seed_service import seed_all

logger = logging.getLogger("hairbee.main")

# 第六阶段集成（仅路径适配，不改行为）：原默认路径为 <root>/apps/web/dist；
# 集成目录里 apps/web 已被第二阶段前端占用，第五阶段前端位于 apps/web-user-center，
# 因此允许用 UC_WEB_DIST_DIR 覆盖。未设置时保持原始默认值。
WEB_DIST_DIR = Path(os.getenv("UC_WEB_DIST_DIR", str(PROJECT_ROOT / "apps" / "web" / "dist")))


@lru_cache(maxsize=1)
def get_database() -> UCDatabase:
    settings = get_settings()
    # 第五阶段独立数据库地址优先；未设置时沿用全局 DATABASE_URL（PostgreSQL）。
    url = os.getenv("UC_DATABASE_URL", "").strip() or settings.database_url
    if url.startswith("sqlite:///"):
        raw = url.split(":///", 1)[-1]
        if raw and raw != ":memory:":
            Path(raw).expanduser().resolve().parent.mkdir(parents=True, exist_ok=True)
    return UCDatabase(url)


def _error_payload(code: str, message: str, details: dict[str, Any] | None = None) -> dict[str, Any]:
    return {"error": {"code": code, "message": message, "details": details or {}}}


def create_app(
    database: UCDatabase | None = None,
    *,
    seed_demo: bool | None = None,
    seed_today: date | None = None,
    web_dist: Path | None = None,
) -> FastAPI:
    settings = get_settings()
    db = database or get_database()
    config = get_uc_config()

    # 先注册全部模型，再建表（幂等，不删除/重置已有表）。
    db.init_schema()
    should_seed_demo = config.seed_demo if seed_demo is None else seed_demo
    with db.session() as session:
        seed_all(session, with_demo=should_seed_demo, today=seed_today)

    app = FastAPI(
        title="发小蜜 HairBee · 个人中心 API（第五阶段）",
        version="5.0.0",
        description=(
            "个人中心全部业务接口。所有 /api/v1/user-center 接口均需要 `Authorization: Bearer <token>`，"
            "并按登录用户做数据归属校验；微信、支付、邀请奖励服务尚未接入，明确返回未配置状态。"
        ),
        docs_url="/api/docs",
        redoc_url="/api/redoc",
        openapi_url="/api/openapi.json",
    )
    app.state.db = db
    app.state.settings = settings

    origins = settings.cors_origin_list
    app.add_middleware(
        CORSMiddleware,
        allow_origins=origins,
        allow_credentials=False,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.exception_handler(UCError)
    async def handle_uc_error(_request: Request, exc: UCError) -> JSONResponse:
        headers = {}
        if exc.status_code == 401:
            headers["WWW-Authenticate"] = "Bearer"
        return JSONResponse(
            status_code=exc.status_code,
            content=_error_payload(exc.code, exc.message, exc.details),
            headers=headers,
        )

    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(_request: Request, exc: RequestValidationError) -> JSONResponse:
        issues = [
            {
                "field": ".".join(str(part) for part in err.get("loc", []) if part != "body"),
                "message": err.get("msg", "参数不合法"),
                "type": err.get("type", "value_error"),
            }
            for err in exc.errors()
        ]
        first = issues[0]["message"] if issues else "请求参数不合法"
        return JSONResponse(
            status_code=422,
            content=_error_payload("VALIDATION_ERROR", f"请求参数不合法：{first}", {"issues": issues}),
        )

    @app.exception_handler(HTTPException)
    async def handle_http_error(_request: Request, exc: HTTPException) -> JSONResponse:
        message = exc.detail if isinstance(exc.detail, str) else "请求失败"
        code = "NOT_FOUND" if exc.status_code == 404 else "HTTP_ERROR"
        return JSONResponse(status_code=exc.status_code, content=_error_payload(code, message))

    @app.get("/api/v1/health", tags=["系统"], summary="健康检查")
    def health() -> dict[str, Any]:
        return {"status": "ok", "service": "hairbee-user-center", "version": "5.0.0"}

    app.include_router(auth_router, prefix="/api/v1")
    app.include_router(uc_router, prefix="/api/v1")

    dist = web_dist if web_dist is not None else WEB_DIST_DIR
    assets_dir = dist / "assets"
    if dist.is_dir() and (dist / "index.html").is_file():
        if assets_dir.is_dir():
            app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="web-assets")

        @app.get("/{full_path:path}", include_in_schema=False)
        def serve_spa(full_path: str) -> FileResponse:
            if full_path.startswith("api/") or full_path == "api":
                raise HTTPException(status_code=404, detail="接口不存在")
            resolved_root = dist.resolve()
            if full_path:
                candidate = (resolved_root / full_path).resolve()
                if resolved_root in candidate.parents and candidate.is_file():
                    return FileResponse(candidate)
            return FileResponse(resolved_root / "index.html")
    else:

        @app.get("/", include_in_schema=False)
        def root_info() -> dict[str, Any]:
            return {
                "service": "hairbee-user-center",
                "version": "5.0.0",
                "message": "个人中心前端尚未构建：请在 apps/web 执行 npm run build",
                "docs": "/api/docs",
                "health": "/api/v1/health",
            }

    logger.info("HairBee user-center app created (env=%s, seed_demo=%s)", config.env, should_seed_demo)
    return app


def __getattr__(name: str) -> Any:
    """惰性提供 ASGI 应用，避免仅导入 create_app 时触发数据库连接。"""
    if name == "app":
        return create_app()
    raise AttributeError(name)


if __name__ == "__main__":  # pragma: no cover
    import uvicorn

    uvicorn.run(create_app(), host="127.0.0.1", port=int(os.getenv("PORT", "8000")))
