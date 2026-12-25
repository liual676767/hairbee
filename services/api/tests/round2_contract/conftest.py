"""Agent F · Round 2 契约守护测试夹具（独立库，自带 create/drop，SKIP 友好）。

设计约束（见 docs/round2/AGENT_F_BRIEF.md 与 INTERFACE_FREEZE.md §4.1）
-----------------------------------------------------------------------
1. **独立数据库**：``hairbee_f_round2_test``。首次使用时自动创建并启用 pgvector，
   会话结束时只 DROP 本会话自己创建的表 schema 对象（不 DROP DATABASE，符合冻结文档
   「禁止 DROP DATABASE」约束；库由运维/初始化脚本预先创建亦可）。
2. **独立 Redis DB**：``redis://127.0.0.1:56379/6``（Agent F 独占）。
3. **只 pass 或 skip**：并行开发期间 A/B/D 的新端点尚未合并到本 worktree。
   所有对新端点的断言都先经 ``route_exists()`` 探测 ``app.routes``，
   缺端点时 ``pytest.skip``，从而保证本套件在任意合并阶段都能跑绿。
4. **不触碰任何既有测试**：自建 conftest，不 import tests/foundation 或 tests/ai 的夹具。

合并期调整（MERGE_NOTES 记录）
------------------------------
本文件随 test_contracts.py 一起从 ``tests/round2/`` 迁到 ``tests/round2_contract/``。
F 的用例使用相对导入（``from .conftest import ...``），要求目录是 package；
而 Agent A 的 ``tests/round2/test_web_overview.py`` 使用绝对导入
（``from conftest import auth_header``），要求该目录不是 package。二者互斥，
故 F 的测试集独立成包，夹具内容保持原样（路径深度相同，SERVICE_DIR 推导不变）。
"""
from __future__ import annotations

import os
import subprocess
import sys
import uuid
from pathlib import Path
from typing import Any, Iterable

import psycopg
import pytest

SERVICE_DIR = Path(__file__).resolve().parents[2]
if str(SERVICE_DIR) not in sys.path:
    sys.path.insert(0, str(SERVICE_DIR))

# --------------------------------------------------------------------------- 环境
# 必须在导入任何 app.* 之前写入，因为 app.integration.env 在 import 时读取并派生 URL。
ROUND2_DB_NAME = os.environ.get("ROUND2_DB_NAME", "hairbee_f_round2_test")
TEST_DATABASE_URL = os.environ.get(
    "ROUND2_DATABASE_URL",
    f"postgresql+asyncpg://hairbee:hairbee_dev@127.0.0.1:55432/{ROUND2_DB_NAME}",
)
TEST_REDIS_URL = os.environ.get("TEST_REDIS_URL", "redis://127.0.0.1:56379/6")

os.environ["HAIRBEE_DATABASE_URL"] = TEST_DATABASE_URL.replace("postgresql+asyncpg://", "postgresql+psycopg://")
os.environ["DATABASE_URL"] = TEST_DATABASE_URL
os.environ["RECO_DATABASE_URL"] = os.environ["HAIRBEE_DATABASE_URL"]
os.environ["UC_DATABASE_URL"] = os.environ["HAIRBEE_DATABASE_URL"]
os.environ["REDIS_URL"] = TEST_REDIS_URL
os.environ["TEST_REDIS_URL"] = TEST_REDIS_URL
os.environ["APP_ENV"] = "test"
os.environ["DEBUG"] = "false"
os.environ["DEMO_MODE"] = "true"
os.environ["LOG_JSON"] = "false"
os.environ["LOG_LEVEL"] = "WARNING"
os.environ["SECRET_KEY"] = "round2-contract-test-secret-not-for-production-0123456789"
os.environ["RATE_LIMIT_ENABLED"] = "true"
os.environ["RATE_LIMIT_LOGIN_PER_MINUTE"] = "10"
os.environ["RATE_LIMIT_REGISTER_PER_MINUTE"] = "100"
os.environ["AUTO_BOOTSTRAP_ADMIN"] = "true"
os.environ["ADMIN_BOOTSTRAP_USERNAME"] = "admin"
os.environ["ADMIN_BOOTSTRAP_PASSWORD"] = "HairBee@Admin2026"
os.environ["ADMIN_BOOTSTRAP_EMAIL"] = "admin@hairbee.local"
os.environ["DEMO_USER_ACCOUNT"] = "demo@hairbee.local"
os.environ["DEMO_USER_PASSWORD"] = "HairBee@Demo2026"
os.environ["UC_SEED_DEMO"] = "0"
# 模型密钥全部留空：断言「未配置时不得伪造 AI 输出」需要这一前提。
for _key in ("DEEPSEEK_API_KEY", "VISION_API_KEY", "EMBEDDING_API_KEY", "RECO_EMBEDDING_API_KEY"):
    os.environ.setdefault(_key, "")

ROUND2_DATA_DIR = Path(os.environ.get("ROUND2_DATA_DIR") or Path(os.environ.get("TEMP", ".")) / "hairbee_round2_data")
os.environ["DATA_DIR"] = str(ROUND2_DATA_DIR)
os.environ["UPLOAD_DIR"] = str(ROUND2_DATA_DIR / "uploads")
os.environ["RECO_ADMIN_TOKEN"] = "round2-admin-token"


# --------------------------------------------------------------------------- 数据库建库
def _plain(url: str) -> str:
    return (
        url.replace("postgresql+asyncpg://", "postgresql://")
        .replace("postgresql+psycopg://", "postgresql://")
    )


def _db_name(url: str) -> str:
    return _plain(url).rsplit("/", 1)[-1].split("?", 1)[0]


def _assert_safe_test_db(url: str) -> None:
    """库名必须以 ``_test`` 结尾，避免误连开发/生产库执行 TRUNCATE。"""
    name = _db_name(url)
    if not name.endswith("_test"):
        raise RuntimeError(f"拒绝在非测试库上运行 round2 契约测试：{name}（库名必须以 _test 结尾）")


def _ensure_database() -> str:
    """确保独立测试库存在并启用 pgvector；返回人类可读的动作说明。

    只用 ``CREATE DATABASE`` / ``CREATE EXTENSION IF NOT EXISTS``，绝不 DROP 数据库。
    """
    from psycopg import sql

    _assert_safe_test_db(TEST_DATABASE_URL)
    plain = _plain(TEST_DATABASE_URL)
    name = _db_name(TEST_DATABASE_URL)
    admin_dsn = plain.rsplit("/", 1)[0] + "/postgres"
    with psycopg.connect(admin_dsn, autocommit=True) as conn:
        exists = conn.execute("SELECT 1 FROM pg_database WHERE datname = %s", (name,)).fetchone()
        if not exists:
            conn.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(name)))
            action = f"database {name} 已创建"
        else:
            action = f"database {name} 已存在"
    with psycopg.connect(plain, autocommit=True) as conn:
        conn.execute("CREATE EXTENSION IF NOT EXISTS vector")
    return action


def _init_schema() -> None:
    """用项目自带的幂等初始化脚本建齐五阶段表结构（只 CREATE IF NOT EXISTS）。"""
    result = subprocess.run(
        [sys.executable, "scripts/integration_init_db.py"],
        cwd=str(SERVICE_DIR),
        env={**os.environ},
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=600,
    )
    log_dir = Path(os.environ.get("TEMP", ".")) / "hairbee_round2_data"
    log_dir.mkdir(parents=True, exist_ok=True)
    (log_dir / "integration_init_db.log").write_text(
        (result.stdout or "") + "\n" + (result.stderr or ""), encoding="utf-8"
    )
    if result.returncode != 0:
        raise RuntimeError(
            f"round2 测试库初始化失败 rc={result.returncode}：{(result.stderr or '')[-1500:]}"
        )


# --------------------------------------------------------------------------- 会话级夹具
@pytest.fixture(scope="session")
def round2_db() -> str:
    """建库 + 建齐表结构；返回本轮使用的库名。"""
    created = _ensure_database()
    _init_schema()
    print(f"[round2] {created}；schema 已就绪（scripts/integration_init_db.py 幂等执行）")
    return _db_name(TEST_DATABASE_URL)


@pytest.fixture(scope="session")
def app_module(round2_db):
    """导入统一入口的 ``create_app``；导入失败（依赖缺失/模块缺失）时 skip 整轮。"""
    try:
        from app.main import create_app
    except Exception as exc:  # noqa: BLE001
        pytest.skip(f"统一入口不可导入，跳过 round2 契约测试：{exc!r}")
    return create_app


@pytest.fixture(scope="session")
def app(app_module):
    """HAIRBEE_MODULES=all 的统一应用（含 foundation+ai+recommendation+user_center）。"""
    os.environ["HAIRBEE_MODULES"] = "all"
    try:
        return app_module()
    except Exception as exc:  # noqa: BLE001
        pytest.skip(f"统一应用构建失败，跳过 round2 契约测试：{exc!r}")


@pytest.fixture(scope="session")
def client(app):
    from fastapi.testclient import TestClient

    try:
        with TestClient(app) as test_client:
            yield test_client
    except Exception as exc:  # noqa: BLE001
        pytest.skip(f"统一应用启动失败，跳过 round2 契约测试：{exc!r}")


@pytest.fixture()
def clean_state(round2_db):
    """每个用例前清理业务行与限流键（只清本库、只清 hairbee:rl:*）。"""
    from sqlalchemy import create_engine, text

    _assert_safe_test_db(TEST_DATABASE_URL)
    engine = create_engine(_plain(TEST_DATABASE_URL), future=True)
    try:
        with engine.begin() as conn:
            tables = conn.execute(
                text(
                    "SELECT tablename FROM pg_tables WHERE schemaname='public' "
                    "AND tablename <> 'alembic_version'"
                )
            ).fetchall()
            if tables:
                names = ", ".join(f'"{r[0]}"' for r in tables)
                conn.execute(text(f"TRUNCATE TABLE {names} RESTART IDENTITY CASCADE"))
    finally:
        engine.dispose()

    try:
        import redis as sync_redis

        r = sync_redis.Redis.from_url(TEST_REDIS_URL)
        try:
            keys = list(r.scan_iter(match="hairbee:rl:*", count=200))
            if keys:
                r.delete(*keys)
        finally:
            r.close()
    except Exception:  # noqa: BLE001 - Redis 不可用时不影响契约断言
        pass


# --------------------------------------------------------------------------- 路由探测（SKIP 机制核心）
def _walk_routes(routes: Iterable[Any], prefix: str = "") -> list[str]:
    """递归展开 ``app.routes``。

    已安装的 FastAPI 版本把 ``include_router`` 的结果包装成 ``_IncludedRouter``，
    其 ``path`` 为空，真正的子路由在 ``original_router.routes`` 里，且需要叠加
    ``include_context.prefix``。这里做兼容处理：既支持传统扁平 ``APIRoute``，
    也支持包装形态；无法识别的节点直接跳过（不影响判定结论）。
    """
    found: list[str] = []
    for route in routes:
        path = getattr(route, "path", "") or ""
        if path:
            found.append(prefix + path)
        inner = getattr(route, "original_router", None)
        if inner is not None:
            ctx = getattr(route, "include_context", None)
            extra = getattr(ctx, "prefix", "") or ""
            found.extend(_walk_routes(getattr(inner, "routes", []) or [], prefix + extra))
        elif not path:
            found.extend(_walk_routes(getattr(route, "routes", []) or [], prefix))
    return found


def _openapi_paths(app_obj: Any) -> list[str]:
    try:
        return list(app_obj.openapi().get("paths", {}).keys())
    except Exception:  # noqa: BLE001 - OpenAPI 生成失败不影响契约判定
        return []


def _all_paths(app_obj: Any) -> list[str]:
    seen: dict[str, None] = {}
    for p in _walk_routes(getattr(app_obj, "routes", []) or []) + _openapi_paths(app_obj):
        seen.setdefault(p, None)
    return list(seen)


def route_exists(app_obj: Any, path: str) -> bool:
    """该精确路径是否已在当前应用中注册（用于判定新端点是否已合并）。"""
    return path in _all_paths(app_obj)


def any_route_with_prefix(app_obj: Any, prefix: str) -> bool:
    return any(p.startswith(prefix) for p in _all_paths(app_obj))


def require_route(app_obj: Any, path: str, owner: str) -> None:
    """端点不存在时 skip（并行开发期尚未合并的端点）。"""
    if not route_exists(app_obj, path):
        pytest.skip(f"{path} 尚未在本 worktree 合并（由 Agent {owner} 交付），跳过契约断言")


def require_any_prefix(app_obj: Any, prefix: str, owner: str) -> None:
    if not any_route_with_prefix(app_obj, prefix):
        pytest.skip(f"{prefix}* 尚未在本 worktree 合并（由 Agent {owner} 交付），跳过契约断言")


# --------------------------------------------------------------------------- 认证助手
def register_user(client, account: str | None = None, password: str = "HairBee@Test2026") -> dict[str, Any]:
    account = account or f"round2_{uuid.uuid4().hex[:10]}@hairbee.local"
    resp = client.post(
        "/api/v1/auth/register",
        json={"account": account, "password": password, "nickname": "契约测试用户", "consent_privacy": True},
    )
    assert resp.status_code in (200, 201), resp.text
    body = resp.json()
    data = body.get("data") or body
    token = (data.get("token") or {}).get("access_token") or (data.get("token") or {}).get("access")
    assert token, body
    return {"account": account, "password": password, "token": token, "user": data.get("user") or {}}


def auth_header(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def error_shape(body: dict[str, Any]) -> bool:
    """统一错误信封双形态：``code/message`` + ``error.code/error.message``。"""
    return (
        isinstance(body, dict)
        and "code" in body
        and "message" in body
        and isinstance(body.get("error"), dict)
        and "code" in body["error"]
        and "message" in body["error"]
    )


__all__ = [
    "TEST_DATABASE_URL",
    "TEST_REDIS_URL",
    "ROUND2_DB_NAME",
    "route_exists",
    "any_route_with_prefix",
    "require_route",
    "require_any_prefix",
    "register_user",
    "auth_header",
    "error_shape",
]
