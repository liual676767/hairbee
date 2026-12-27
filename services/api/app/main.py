"""发小蜜 HairBee 统一 FastAPI 入口（第六阶段集成）。

本文件是**第六阶段新增的接线入口**，不覆盖、不改写任何阶段的原始入口：

- ``app/main_foundation.py``  第一阶段原始入口（原 ``app/main.py``，从 Git 恢复，内容零改动）
- ``app/main_ai.py``         第三阶段原始入口（原 worktree ``app/main.py``，内容零改动）
- ``app/main_user_center.py``第五阶段原始入口（原共享区 ``app/main.py``，内容零改动）

统一入口负责：
1. 数据库 URL 归一化（``HAIRBEE_DATABASE_URL`` → 各阶段所需驱动形式）；
2. 按 ``HAIRBEE_MODULES`` 选择性挂载各阶段路由、生命周期与异常处理器；
3. 统一错误信封（``app.integration.envelope``，双形态兼容）；
4. 统一认证（第一阶段权威 JWT + 第五阶段个人中心身份桥接）；
5. 统一前端静态资源托管。

模块选择（``HAIRBEE_MODULES``，默认 ``all``）
--------------------------------------------
- ``foundation``    第一阶段：认证 / RBAC / 用户资料 / 管理后台 / 健康检查
- ``ai``            第三阶段：18 个 ``/api/v1`` AI 接口 + 五智能体调度
- ``recommendation``第四阶段：商品库 / 知识库 / 推荐引擎 / 反馈 / 管理端
- ``user_center``   第五阶段：36 个 ``/api/v1/user-center/*`` 接口

当 ``create_app`` 收到第五阶段注入的 ``database=`` 或第三阶段注入的 ``settings=`` 时，
自动收敛为对应单模块应用，从而在**不修改任何阶段测试文件**的前提下复跑各阶段既有测试。
"""

from __future__ import annotations

import logging
import os
import uuid
from contextlib import asynccontextmanager
from datetime import date
from pathlib import Path
from typing import Any, Iterable

import httpx
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.integration.env import ALL_MODULES, apply_database_env, resolve_modules

# 必须在导入任何阶段模块（app.core.* / app.config / app.recommendation.* / app.user_center.*）之前执行
SYNC_DATABASE_URL, ASYNC_DATABASE_URL = apply_database_env()

logger = logging.getLogger("hairbee.main")
PROJECT_ROOT = Path(__file__).resolve().parents[3]
UNIFIED_VERSION = "7.0.0"

DESCRIPTION = """
发小蜜（HairBee）统一后端 API（第六阶段集成）。

- 认证权威入口：第一阶段 `/api/v1/auth/*`（bcrypt + JWT 双令牌 + refresh 轮换 + RBAC）
- 个人中心：`/api/v1/user-center/*`（第五阶段 36 个接口，身份由第一阶段令牌桥接）
- AI 分析：`/api/v1/analyses/*`、`/api/v1/reports/*`、`/api/v1/ai/*`（第三阶段）
- 推荐与知识库：`/api/v1/recommendations`、`/api/v1/products`、`/api/v1/knowledge/*`（第四阶段）

**诚实性约束**：未配置真实模型密钥时，分析任务进入 `blocked_config` 并明确列出待接入服务，
绝不伪造模型输出；微信 / 支付 / 邀请奖励 / 短信未接入时固定返回 503。
"""


def _mount_spa(app: FastAPI, dist: Path, *, prefix: str = "", name: str = "web") -> None:
    """托管构建后的前端静态资源（history fallback）。

    ``prefix`` 用于把第二套前端挂到子路径（例如 ``/user-center``）：该前端必须用
    ``vite build --base=<prefix>/`` 构建，路由 base 才能与静态路径一致。
    带前缀的挂载必须**先于**根路径 catch-all 注册，否则会被根 SPA 吞掉。
    """
    if not (dist.is_dir() and (dist / "index.html").is_file()):
        return
    assets_dir = dist / "assets"
    if assets_dir.is_dir():
        app.mount(f"{prefix}/assets", StaticFiles(directory=str(assets_dir)), name=f"{name}-assets")
    resolved_root = dist.resolve()

    @app.get(f"{prefix}/{{full_path:path}}", include_in_schema=False)
    def serve_spa(full_path: str) -> FileResponse:
        if full_path.split("/", 1)[0].lower() in {"api", "admin", "docs", "openapi.json", "redoc", "uploads", "ops"}:
            # 未知 API 路径必须走统一错误信封，不能回落到 index.html
            raise StarletteHTTPException(status_code=404, detail="接口不存在")
        if full_path:
            candidate = (resolved_root / full_path).resolve()
            if resolved_root in candidate.parents and candidate.is_file():
                return FileResponse(candidate)
        return FileResponse(resolved_root / "index.html")

    if prefix:

        @app.get(prefix, include_in_schema=False)
        def serve_spa_root() -> FileResponse:
            return FileResponse(resolved_root / "index.html")


def create_app(
    settings: Any | None = None,
    http_transport: httpx.AsyncBaseTransport | None = None,
    *,
    database: Any | None = None,
    seed_demo: bool | None = None,
    seed_today: date | None = None,
    web_dist: Path | None = None,
    modules: Iterable[str] | None = None,
) -> FastAPI:
    """构建统一应用。

    签名同时兼容三个阶段的原始调用方式：
    - 第三阶段：``create_app(settings, http_transport=...)``
    - 第五阶段：``create_app(database=..., seed_demo=..., seed_today=..., web_dist=...)``
    - 第一阶段：模块级 ``app``（``from app.main import app``）
    """
    selected = resolve_modules(modules, settings=settings, database=database)

    # 单模块兼容模式：直接委托给该阶段的原始入口，保证既有测试语义完全不变。
    if selected == ("user_center",):
        from app.main_user_center import create_app as create_uc_app

        return create_uc_app(database=database, seed_demo=seed_demo, seed_today=seed_today, web_dist=web_dist)
    if selected == ("ai",):
        from app.main_ai import create_app as create_ai_app

        return create_ai_app(settings, http_transport=http_transport)

    logger.info("构建统一应用 modules=%s", ",".join(selected))
    hooks: dict[str, list[Any]] = {"startup": [], "shutdown": []}
    # 第十一阶段：正式环境关闭交互式 API 文档，避免公开暴露全部接口与参数结构
    _docs_enabled = True
    if "foundation" in selected:
        from app.core.config import settings as _doc_settings_probe

        _docs_enabled = not _doc_settings_probe.is_production

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        for hook in hooks["startup"]:
            await hook(app)
        try:
            yield
        finally:
            for hook in reversed(hooks["shutdown"]):
                await hook(app)

    app = FastAPI(
        title="发小蜜 HairBee API（统一入口）",
        version=UNIFIED_VERSION,
        description=DESCRIPTION,
        docs_url="/docs" if _docs_enabled else None,
        redoc_url="/redoc" if _docs_enabled else None,
        openapi_url="/openapi.json" if _docs_enabled else None,
        lifespan=lifespan,
    )
    app.state.modules = selected
    app.state.sync_database_url = SYNC_DATABASE_URL

    # ----------------------------- 统一请求 ID -----------------------------
    @app.middleware("http")
    async def unified_request_id(request: Request, call_next):
        request_id = request.headers.get("X-Request-ID") or request.headers.get("X-Request-Id") or uuid.uuid4().hex
        request.state.request_id = request_id
        try:
            from app.core.response import set_request_id

            set_request_id(request_id)
        except Exception:  # pragma: no cover - 第一阶段模块未启用时
            pass
        response = await call_next(request)
        response.headers["X-Request-ID"] = request_id
        response.headers["X-Request-Id"] = request_id
        return response

    from app.integration.envelope import register_exception_handlers

    register_exception_handlers(app)

    # ----------------------------- 第一阶段 -----------------------------
    if "foundation" in selected:
        from app.core.config import settings as foundation_settings
        from app.core.database import AsyncSessionLocal, engine as foundation_engine
        from app.core.logging import setup_logging
        from app.core.middleware import RequestContextMiddleware
        from app.core.redis_client import close_redis
        from app.services.seed_service import ensure_core_data

        app.add_middleware(RequestContextMiddleware)
        app.state.foundation_settings = foundation_settings

        async def _foundation_startup(_app: FastAPI) -> None:
            setup_logging()
            try:
                async with AsyncSessionLocal() as session:
                    await ensure_core_data(session)
            except Exception as exc:  # noqa: BLE001
                logger.error("第一阶段引导数据检查失败（请确认已执行 alembic upgrade head）: %s", exc)

        async def _foundation_shutdown(_app: FastAPI) -> None:
            await close_redis()
            await foundation_engine.dispose()

        hooks["startup"].append(_foundation_startup)
        hooks["shutdown"].append(_foundation_shutdown)

        from app.api.v1.router import api_router as foundation_router

        app.include_router(foundation_router, prefix=foundation_settings.API_V1_PREFIX)

        @app.get("/health/live", tags=["健康检查"], summary="存活检查")
        async def health_live() -> dict:
            return {"status": "ok", "service": foundation_settings.APP_NAME, "version": UNIFIED_VERSION}

        @app.get("/health/ready", tags=["健康检查"], summary="就绪检查（数据库/pgvector/Redis）")
        async def health_ready() -> JSONResponse:
            import asyncio

            from sqlalchemy import text as sa_text

            checks: dict[str, dict] = {}
            overall_ok = True
            try:
                async def _probe_db() -> Any:
                    async with AsyncSessionLocal() as session:
                        await session.execute(sa_text("SELECT 1"))
                        return await session.scalar(
                            sa_text("SELECT extversion FROM pg_extension WHERE extname = 'vector'")
                        )

                # 第十一阶段：健康探测必须有界超时，数据库半死时不能拖死探针本身
                vector_version = await asyncio.wait_for(_probe_db(), timeout=5.0)
                checks["database"] = {"ok": True, "engine": "PostgreSQL"}
                checks["pgvector"] = {"ok": bool(vector_version), "version": vector_version}
                if not vector_version:
                    overall_ok = False
            except Exception as exc:  # noqa: BLE001
                overall_ok = False
                checks["database"] = {"ok": False, "message": exc.__class__.__name__}

            from app.core.redis_client import ping_redis

            redis_ok = False
            try:
                redis_ok = await asyncio.wait_for(ping_redis(), timeout=2.0)
            except Exception:  # noqa: BLE001 - Redis 仅作缓存/限流/锁，降级不应摘除可服务的实例
                redis_ok = False
            checks["redis"] = {"ok": redis_ok, "message": "PONG" if redis_ok else "连接失败"}

            status = "ok" if (overall_ok and redis_ok) else ("degraded" if overall_ok else "down")
            body = {"status": status, "checks": checks, "modules": list(selected)}
            return JSONResponse(status_code=200 if overall_ok else 503, content=body)

    # ----------------------------- 第三阶段 -----------------------------
    if "ai" in selected:
        from app.config import Settings as AISettings
        from app.config import get_settings as get_ai_settings
        from app.runtime import Runtime

        ai_settings = settings if isinstance(settings, AISettings) else get_ai_settings()
        ai_settings = ai_settings.model_copy(update={"database_url": SYNC_DATABASE_URL})
        app.state.settings = ai_settings

        async def _ai_startup(_app: FastAPI) -> None:
            runtime = Runtime(ai_settings, http_transport=http_transport)
            _app.state.runtime = runtime
            _app.state.ai_runtime = runtime
            from app.integration.account_purge import register_runtime

            register_runtime(runtime)
            await runtime.startup()

        async def _ai_shutdown(_app: FastAPI) -> None:
            runtime = getattr(_app.state, "ai_runtime", None)
            if runtime is not None:
                await runtime.shutdown()

        hooks["startup"].append(_ai_startup)
        hooks["shutdown"].append(_ai_shutdown)

        from app.api.router import router as ai_router

        app.include_router(ai_router)
        if "foundation" in selected:
            # 第十一阶段：统一入口下 AI 分析接口必须登录且按归属校验；
            # 单模块 AI 部署（无 foundation）保持第三阶段匿名会话契约。
            app.state.ai_require_auth = True

    # ----------------------------- 第四阶段 -----------------------------
    if "recommendation" in selected:
        from app.recommendation.api import router as recommendation_router

        app.include_router(recommendation_router)
        if "foundation" in selected:
            # 第十一阶段：统一入口下推荐/反馈接口必须登录，且 user_key 绑定为登录用户 ID，
            # 防止匿名 user_key 被客户端伪造后越权读他人推荐/反馈或冒名写入。
            app.state.reco_require_identity = True

    # ----------------------------- 第五阶段 -----------------------------
    if "user_center" in selected:
        from app.user_center import models as _uc_models  # noqa: F401  注册 uc_ 表到 Base.metadata
        from app.user_center.config import get_uc_config
        from app.user_center.db import UCDatabase
        from app.user_center.router import uc_router
        from app.user_center.seed_service import seed_all

        uc_config = get_uc_config()
        uc_database = database or UCDatabase(os.getenv("UC_DATABASE_URL", "").strip() or SYNC_DATABASE_URL)
        app.state.db = uc_database
        app.state.uc_config = uc_config

        async def _uc_startup(_app: FastAPI) -> None:
            uc_database.init_schema()
            should_seed = uc_config.seed_demo if seed_demo is None else seed_demo
            with uc_database.session() as session:
                seed_all(session, with_demo=should_seed, today=seed_today)

        async def _uc_shutdown(_app: FastAPI) -> None:
            uc_database.dispose()

        hooks["startup"].append(_uc_startup)
        hooks["shutdown"].append(_uc_shutdown)

        unified_auth = "foundation" in selected
        if unified_auth:
            # 统一认证：第一阶段令牌权威，第五阶段 auth_router 不挂载（路径冲突），
            # require_auth 由桥接依赖覆盖（不修改第五阶段源码）。
            from app.integration.auth_bridge import build_auth_me_router, make_unified_require_auth
            from app.user_center.deps import require_auth as uc_require_auth

            app.dependency_overrides[uc_require_auth] = make_unified_require_auth()
            app.include_router(build_auth_me_router(), prefix="/api/v1")
        else:
            from app.user_center.router import auth_router

            app.include_router(auth_router, prefix="/api/v1")

        app.include_router(uc_router, prefix="/api/v1")

        # 第六阶段：登录用户 ↔ AI 分析任务桥接（仅在 ai + user_center 同时启用时挂载）
        if "ai" in selected:
            from app.integration.analysis_router import build_analysis_router, ensure_schema
            from app.integration.report_bridge import delete_derived_report
            from app.user_center.deps import configure_report_cascade

            async def _analysis_links_startup(_app: FastAPI) -> None:
                ensure_schema()

            hooks["startup"].append(_analysis_links_startup)
            app.include_router(build_analysis_router(), prefix="/api/v1")

            # 删除个人中心单条报告时，同步清理第三阶段派生数据
            # （reports 行 / 照片文件 / 快照缓存），满足用户隐私预期。
            configure_report_cascade(delete_derived_report)

    # 第七阶段：OPC 智能运营中心（Vue3 管理后台 API）
    if "foundation" in selected and "user_center" in selected and "recommendation" in selected:
        from sqlalchemy import create_engine

        from app.integration.env import resolve_database_urls
        from app.ops.insights import InsightsService
        from app.ops.router import configure as configure_ops_router
        from app.ops.router import router as ops_router
        from app.ops.schema import ensure_ops_schema
        from app.ops.service import OpsService

        _ops_sync_url, _ = resolve_database_urls()
        ops_engine = create_engine(_ops_sync_url, pool_pre_ping=True, pool_size=2, max_overflow=1, future=True)
        ops_service = OpsService(ops_engine)
        ops_insights = InsightsService(ops_engine)

        async def _ops_startup(_app: FastAPI) -> None:
            from starlette.concurrency import run_in_threadpool

            await run_in_threadpool(ensure_ops_schema, ops_engine)
            configure_ops_router(ops_service, ops_insights)
            _app.state.ops_service = ops_service
            _app.state.ops_insights = ops_insights

        async def _ops_shutdown(_app: FastAPI) -> None:
            ops_engine.dispose()

        hooks["startup"].append(_ops_startup)
        hooks["shutdown"].append(_ops_shutdown)
        app.include_router(ops_router, prefix="/api/v1")

    # ----------------------------- CORS（最外层） -----------------------------
    cors_origins: list[str]
    if "foundation" in selected:
        from app.core.config import settings as _fs

        cors_origins = _fs.cors_origins
    elif "ai" in selected:
        cors_origins = app.state.settings.cors_origin_list
    else:
        cors_origins = [o.strip() for o in os.getenv("CORS_ORIGINS", "*").split(",") if o.strip()]
    # 第十一阶段：浏览器禁止 `Access-Control-Allow-Origin: *` 与 credentials 同用；
    # 若配置为通配符则关闭 credentials，避免任意站点携带凭据跨域读取。
    _allow_credentials = "*" not in cors_origins
    app.add_middleware(
        CORSMiddleware,
        allow_origins=cors_origins,
        allow_credentials=_allow_credentials,
        allow_methods=["*"],
        allow_headers=["*"],
        expose_headers=["X-Request-ID", "X-Request-Id"],
    )

    # ----------------------------- 前端静态资源 -----------------------------
    # 第五阶段前端（22 页）统一模式产物：apps/web-user-center/dist-unified，
    # 由 `npm run build:unified`（--base=/user-center/ + VITE_AUTH_MODE=foundation）生成。
    # 必须先注册子路径挂载，再注册根 SPA。
    uc_dist = Path(
        os.getenv(
            "HAIRBEE_UC_WEB_DIST",
            str(PROJECT_ROOT / "apps" / "web-user-center" / "dist-unified"),
        )
    )
    _mount_spa(app, uc_dist, prefix="/user-center", name="uc-web")

    ops_dist = Path(os.getenv("HAIRBEE_OPS_WEB_DIST", str(PROJECT_ROOT / "apps" / "web-admin" / "dist")))
    if _docs_enabled:
        _mount_spa(app, ops_dist, prefix="/admin", name="ops-web")

    # Round 2：AI 顾问对话端点（Agent B，冻结契约 §2.2-1）。
    # 必须在 SPA catch-all 之前挂载，否则 `/api/v1/advisor/messages` 会被静态站点兜住返回 index.html。
    # 依赖 ai 模块提供的 runtime（cache/gateway），因此仅在 ai 启用时挂载；register 本身幂等。
    if "ai" in selected:
        from app.integration.advisor_router import register as register_advisor

        register_advisor(app)

    dist = web_dist if web_dist is not None else Path(os.getenv("HAIRBEE_WEB_DIST", str(PROJECT_ROOT / "apps" / "web" / "dist")))
    _mount_spa(app, dist)

    return app


def __getattr__(name: str) -> Any:
    """惰性提供 ASGI 应用：``from app.main import app`` 或 ``uvicorn app.main:app``。"""
    if name == "app":
        return create_app()
    raise AttributeError(name)


if __name__ == "__main__":  # pragma: no cover
    import uvicorn

    uvicorn.run(create_app(), host="127.0.0.1", port=int(os.getenv("PORT", "8020")))
