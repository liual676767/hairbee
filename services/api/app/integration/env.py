"""第六阶段集成：数据库 URL 归一化与模块选择。

背景（冲突 C-02 / C-03）
------------------------
- 第一阶段 `app/core/config.py` 的 `DATABASE_URL` 必须是 ``postgresql+asyncpg://``（异步引擎）；
- 第三阶段 `app/config.py` 的 `DATABASE_URL` 必须是 ``postgresql+psycopg://``（同步引擎，
  且 `app/db.py` 会硬性拒绝非 postgresql 前缀）；
- 第四阶段只认 ``RECO_DATABASE_URL``；第五阶段只认 ``UC_DATABASE_URL``。

统一做法：引入权威变量 ``HAIRBEE_DATABASE_URL``（同步 psycopg 形式），
由本模块在导入任何阶段模块之前把派生值写入 ``os.environ``：

    DATABASE_URL       -> asyncpg 形式（第一阶段）
    RECO_DATABASE_URL  -> 同步形式（第四阶段；仅在未显式配置时补默认值）
    UC_DATABASE_URL    -> 同步形式（第五阶段；仅在未显式配置时补默认值）

第一阶段第三阶段的 AI 配置仍通过显式 Settings 对象传入同步 URL，不依赖环境变量。

模块选择
--------
``HAIRBEE_MODULES``（逗号分隔，默认 ``all``）决定统一入口挂载哪些阶段的路由与生命周期，
用于在不改动任何阶段测试文件的前提下，分别复跑各阶段既有测试套件。
"""

from __future__ import annotations

import os
from typing import Any, Iterable

ALL_MODULES: tuple[str, ...] = ("foundation", "ai", "recommendation", "user_center")

DEFAULT_SYNC_URL = "postgresql+psycopg://hairbee:hairbee_dev@127.0.0.1:55432/hairbee_v1"
DEFAULT_REDIS_URL = "redis://127.0.0.1:56379/0"


def _to_sync(url: str) -> str:
    if url.startswith("postgresql+asyncpg://"):
        return "postgresql+psycopg://" + url[len("postgresql+asyncpg://") :]
    if url.startswith("postgresql://"):
        return "postgresql+psycopg://" + url[len("postgresql://") :]
    return url


def _to_async(url: str) -> str:
    if url.startswith("postgresql+psycopg://"):
        return "postgresql+asyncpg://" + url[len("postgresql+psycopg://") :]
    if url.startswith("postgresql://"):
        return "postgresql+asyncpg://" + url[len("postgresql://") :]
    return url


def resolve_database_urls() -> tuple[str, str]:
    """返回 (同步 psycopg URL, 异步 asyncpg URL)。"""
    canonical = os.getenv("HAIRBEE_DATABASE_URL", "").strip()
    if canonical:
        sync_url = _to_sync(canonical)
    else:
        declared = os.getenv("DATABASE_URL", "").strip()
        sync_url = _to_sync(declared) if declared else DEFAULT_SYNC_URL
    return sync_url, _to_async(sync_url)


def apply_database_env() -> tuple[str, str]:
    """把归一化后的 URL 写入环境变量。必须在导入 app.core.* / app.config 之前调用。"""
    sync_url, async_url = resolve_database_urls()
    os.environ["DATABASE_URL"] = async_url
    os.environ.setdefault("RECO_DATABASE_URL", sync_url)
    os.environ.setdefault("UC_DATABASE_URL", sync_url)
    os.environ.setdefault("REDIS_URL", DEFAULT_REDIS_URL)
    return sync_url, async_url


def resolve_modules(
    modules: Iterable[str] | None,
    *,
    settings: Any | None = None,
    database: Any | None = None,
) -> tuple[str, ...]:
    """决定本次 ``create_app`` 挂载哪些阶段模块。

    显式 ``modules`` 优先；否则读取 ``HAIRBEE_MODULES``（默认 ``all``）。

    兼容性规则（不改动任何阶段测试文件）：
    - 第五阶段测试通过 ``create_app(database=UCDatabase(sqlite), ...)`` 注入独立库，
      此时只挂载 ``user_center``，保持其 24 项测试的语义与隔离性；
    - 第三阶段测试通过 ``create_app(settings, http_transport=...)`` 注入 AI Settings，
      此时只挂载 ``ai``，保持其 52 项测试的语义与隔离性。
    """
    if modules is not None:
        selected = tuple(dict.fromkeys(m.strip() for m in modules if m and m.strip()))
        return selected or ALL_MODULES

    raw = os.getenv("HAIRBEE_MODULES", "all").strip().lower()
    if raw in ("", "all", "*"):
        selected = ALL_MODULES
    else:
        selected = tuple(dict.fromkeys(part.strip() for part in raw.split(",") if part.strip()))

    if database is not None and len(selected) > 1:
        return ("user_center",)
    if settings is not None and len(selected) > 1:
        return ("ai",)
    return selected


def module_enabled(selected: Iterable[str], name: str) -> bool:
    return name in tuple(selected)
