"""FastAPI 依赖：运行期单例（DB/Engine/Pipeline）、管理端鉴权（standalone 模式）。"""
from __future__ import annotations

import secrets
from typing import Any

from fastapi import Header

from .cache import build_cache
from .config import RecoSettings, get_reco_settings
from .db import RecoDatabase
from .embeddings import build_embedder
from .engine import RecommendationEngine
from .errors import RecoAdminAuthError
from .pipeline import PipelineService

_runtime: dict[str, Any] = {}


def _get_runtime() -> dict[str, Any]:
    if not _runtime:
        settings: RecoSettings = get_reco_settings()
        db = RecoDatabase(
            settings.database_url,
            pool_size=settings.db_pool_size,
            max_overflow=settings.db_max_overflow,
            connect_timeout_seconds=settings.db_connect_timeout_seconds,
        )
        embedder = build_embedder(settings)
        cache = build_cache(settings)
        engine = RecommendationEngine(db, settings, embedder=embedder, cache=cache)
        pipeline = PipelineService(db, settings, embedder=embedder)
        _runtime.update({"settings": settings, "db": db, "engine": engine, "pipeline": pipeline})
    return _runtime


def reset_runtime() -> None:
    """释放运行期单例（测试或配置热更新时调用）。"""
    db: RecoDatabase | None = _runtime.get("db")
    if db is not None:
        try:
            db.dispose()
        except Exception:  # pragma: no cover
            pass
    _runtime.clear()


def get_settings_dep() -> RecoSettings:
    return _get_runtime()["settings"]


def get_engine() -> RecommendationEngine:
    return _get_runtime()["engine"]


def get_pipeline() -> PipelineService:
    return _get_runtime()["pipeline"]


def require_admin(x_admin_token: str | None = Header(default=None, alias="X-Admin-Token")) -> str:
    """管理端接口鉴权（独立开发模式）：X-Admin-Token 与环境变量 RECO_ADMIN_TOKEN 比对。

    未配置 RECO_ADMIN_TOKEN 时 fail-closed 返回 503；缺失/错误返回 401。
    合并到主服务后由基础域统一 JWT + RBAC 中间件替换本依赖。
    """
    settings: RecoSettings = _get_runtime()["settings"]
    expected = settings.admin_token or ""
    if not expected:
        raise RecoAdminAuthError(
            "管理端接口未配置 RECO_ADMIN_TOKEN，已按 fail-closed 原则拒绝访问", "RECO_ADMIN_TOKEN_NOT_CONFIGURED", 503
        )
    if not x_admin_token or not secrets.compare_digest(str(x_admin_token), expected):
        raise RecoAdminAuthError("管理端鉴权失败：缺少或错误的 X-Admin-Token 请求头", "RECO_ADMIN_UNAUTHORIZED", 401)
    return "admin"
