"""pytest 全局配置：使用第一阶段专用测试库 hairbee_foundation_test，只清理本模块表与 hairbee:rl: 限流键，不重置共享库。"""
from __future__ import annotations

import os
import secrets
import subprocess
import sys
from pathlib import Path

import psycopg
import pytest
import redis as sync_redis

# 测试专用口令：每次运行随机生成，仓库中不留固定口令；
# 测试用例通过导入本常量来断言「演示账号不走走正式入口」等行为。
ADMIN_BOOTSTRAP_PASSWORD = "Adm-" + secrets.token_urlsafe(12)
DEMO_USER_PASSWORD = "Dmo-" + secrets.token_urlsafe(12)

SERVICE_DIR = Path(__file__).resolve().parents[2]
if str(SERVICE_DIR) not in sys.path:
    sys.path.insert(0, str(SERVICE_DIR))

TEST_DATABASE_URL = os.environ.get(
    "TEST_DATABASE_URL", "postgresql+asyncpg://hairbee:hairbee_dev@127.0.0.1:55432/hairbee_foundation_test"
)
TEST_REDIS_URL = os.environ.get("TEST_REDIS_URL", "redis://127.0.0.1:56379/1")

# 必须在导入 app 之前覆盖环境变量
os.environ["DATABASE_URL"] = TEST_DATABASE_URL
os.environ["REDIS_URL"] = TEST_REDIS_URL
os.environ["APP_ENV"] = "test"
os.environ["DEMO_MODE"] = "true"
os.environ["LOG_JSON"] = "false"
os.environ["LOG_LEVEL"] = "WARNING"
os.environ["SECRET_KEY"] = "test-secret-key-for-pytest-only-not-production-2026"
os.environ["RATE_LIMIT_ENABLED"] = "true"
os.environ["RATE_LIMIT_LOGIN_PER_MINUTE"] = "6"
os.environ["RATE_LIMIT_REGISTER_PER_MINUTE"] = "100"
os.environ["AUTO_BOOTSTRAP_ADMIN"] = "true"
os.environ["ADMIN_BOOTSTRAP_USERNAME"] = "admin"
os.environ["ADMIN_BOOTSTRAP_PASSWORD"] = ADMIN_BOOTSTRAP_PASSWORD
os.environ["ADMIN_BOOTSTRAP_EMAIL"] = "admin@hairbee.local"
os.environ["DEMO_USER_ACCOUNT"] = "demo@hairbee.local"
os.environ["DEMO_USER_PASSWORD"] = DEMO_USER_PASSWORD
os.environ["DEMO_DATA_DIR"] = str(SERVICE_DIR.parents[1] / "data" / "demo")

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402


def _sync_dsn() -> str:
    return TEST_DATABASE_URL.replace("postgresql+asyncpg://", "postgresql://")


def _ensure_database() -> None:
    """若第一阶段专用测试库不存在则自动创建并启用 pgvector（不修改已有库）。"""
    from psycopg import sql

    base_dsn = _sync_dsn()
    target = base_dsn.rsplit("/", 1)[-1].split("?", 1)[0]
    maint_dsn = base_dsn.rsplit("/", 1)[0] + "/postgres"
    with psycopg.connect(maint_dsn, autocommit=True) as conn:
        exists = conn.execute("SELECT 1 FROM pg_database WHERE datname = %s", (target,)).fetchone()
        if not exists:
            conn.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(target)))
    with psycopg.connect(base_dsn, autocommit=True) as conn:
        conn.execute("CREATE EXTENSION IF NOT EXISTS vector")


@pytest.fixture(scope="session", autouse=True)
def migrate_test_database() -> None:

    """对测试库执行真实 Alembic 迁移（幂等）。"""
    _ensure_database()
    env = {**os.environ, "DATABASE_URL": TEST_DATABASE_URL}
    result = subprocess.run(
        [sys.executable, "-m", "alembic", "upgrade", "head"],
        cwd=str(SERVICE_DIR),
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if result.returncode != 0:
        raise RuntimeError(f"测试库迁移失败: {result.stderr}\n{result.stdout}")


@pytest.fixture(autouse=True)
def reset_state(migrate_test_database) -> None:
    """每个用例前只清理本模块声明的业务表与 hairbee:rl: 限流键，绝不触碰其他任务的表。"""
    from app.core.database import Base

    tables = [t for t in Base.metadata.sorted_tables if t.name != "alembic_version"]
    table_sql = ", ".join(f'"{t.name}"' for t in tables)
    with psycopg.connect(_sync_dsn(), autocommit=True) as conn:
        with conn.cursor() as cur:
            if table_sql:
                cur.execute(f"TRUNCATE TABLE {table_sql} RESTART IDENTITY CASCADE")
    r = sync_redis.Redis.from_url(TEST_REDIS_URL)
    try:
        keys = list(r.scan_iter(match="hairbee:rl:*", count=200))
        if keys:
            r.delete(*keys)
    finally:
        r.close()


@pytest.fixture()
def client():
    with TestClient(app) as test_client:
        yield test_client


def unwrap(response):
    body = response.json()
    assert "code" in body and "message" in body and "request_id" in body, body
    return body


def auth_header(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}
