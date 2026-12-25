"""Round 2 / Agent A 测试夹具（独立库 hairbee_a_test + Redis DB 3）。

隔离策略（依据 docs/round2/INTERFACE_FREEZE.md §4.1）
----------------------------------------------------
- 数据库：``hairbee_a_test``（A 独占），会话开始时重建 ``public`` schema 并启用 pgvector；
- Redis：``redis://127.0.0.1:56379/3``（A 独占），每个用例前只清理 ``hairbee:rl:*``
  与 ``hairbee:advisor:*`` 前缀键；
- 不触碰 foundation / reco / uc 的任何既有测试文件与测试库。

被测应用
--------
用统一入口 ``create_app(modules=("foundation", "recommendation", "user_center"))``：
- foundation 提供权威 JWT（``/api/v1/auth/*``）与 ``users`` 表；
- user_center 提供 ``uc_*`` 表与 ``/api/v1/user-center/*``（身份经 auth_bridge 桥接）；
- recommendation 提供真实商品库（本夹具导入并发布演示数据集，用于验证首页推荐来自数据库）。

注意：本文件只在 ``pytest tests/round2`` 时加载；与 ``tests/foundation/conftest.py``
同名但不共享，两套测试必须**分开**执行（项目既定做法）。
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import psycopg
import pytest
import redis as sync_redis

SERVICE_DIR = Path(__file__).resolve().parents[2]
if str(SERVICE_DIR) not in sys.path:
    sys.path.insert(0, str(SERVICE_DIR))

TEST_DATABASE_URL = os.environ.get(
    "TEST_DATABASE_URL", "postgresql+asyncpg://hairbee:hairbee_dev@127.0.0.1:55432/hairbee_a_test"
)
TEST_REDIS_URL = os.environ.get("TEST_REDIS_URL", "redis://127.0.0.1:56379/3")

os.environ["DATABASE_URL"] = TEST_DATABASE_URL
os.environ["REDIS_URL"] = TEST_REDIS_URL
os.environ["RECO_REDIS_URL"] = TEST_REDIS_URL
# 推荐域在测试中关闭缓存：避免与开发库共享 Redis 缓存条目，测的是真实数据库结果。
os.environ["RECO_CACHE_ENABLED"] = "false"
os.environ["APP_ENV"] = "test"
os.environ["DEMO_MODE"] = "true"
os.environ["LOG_JSON"] = "false"
os.environ["LOG_LEVEL"] = "WARNING"
os.environ["SECRET_KEY"] = "test-secret-key-for-pytest-only-not-production-2026"
os.environ["RATE_LIMIT_ENABLED"] = "true"
os.environ["RATE_LIMIT_LOGIN_PER_MINUTE"] = "20"
os.environ["RATE_LIMIT_REGISTER_PER_MINUTE"] = "100"
os.environ["AUTO_BOOTSTRAP_ADMIN"] = "true"
os.environ["ADMIN_BOOTSTRAP_USERNAME"] = "admin"
os.environ["ADMIN_BOOTSTRAP_PASSWORD"] = "HairBee@Admin2026"
os.environ["ADMIN_BOOTSTRAP_EMAIL"] = "admin@hairbee.local"
os.environ["DEMO_USER_ACCOUNT"] = "demo@hairbee.local"
os.environ["DEMO_USER_PASSWORD"] = "HairBee@Demo2026"
os.environ["DEMO_DATA_DIR"] = str(SERVICE_DIR.parents[1] / "data" / "demo")

PRODUCT_VERSION_TAG = "round2-a-products-v1"


def _sync_dsn(url: str | None = None) -> str:
    base = url or TEST_DATABASE_URL
    return (
        base.replace("postgresql+asyncpg://", "postgresql://")
        .replace("postgresql+psycopg://", "postgresql://")
    )


def _ensure_database() -> None:
    """确保 A 独占测试库存在（不存在则创建），并重建 public schema。"""
    from psycopg import sql

    base_dsn = _sync_dsn()
    target = base_dsn.rsplit("/", 1)[-1].split("?", 1)[0]
    maint_dsn = base_dsn.rsplit("/", 1)[0] + "/postgres"
    with psycopg.connect(maint_dsn, autocommit=True) as conn:
        exists = conn.execute("SELECT 1 FROM pg_database WHERE datname = %s", (target,)).fetchone()
        if not exists:
            conn.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(target)))
    with psycopg.connect(base_dsn, autocommit=True) as conn:
        # 只清理 A 独占库的 public schema，保证每次会话干净且可重复
        conn.execute("DROP SCHEMA IF EXISTS public CASCADE")
        conn.execute("CREATE SCHEMA public")
        conn.execute("CREATE EXTENSION IF NOT EXISTS vector")


@pytest.fixture(scope="session", autouse=True)
def prepared_database() -> None:
    """建库 → 第一阶段 Alembic 迁移 → 第四阶段迁移 + 导入发布演示商品数据集。"""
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
        raise RuntimeError(f"A 测试库迁移失败: {result.stderr}\n{result.stdout}")

    _seed_recommendation_dataset()


def _seed_recommendation_dataset() -> None:
    """把演示商品数据集真实导入 A 测试库并发布（供首页推荐与顾问商品引用）。"""
    from app.recommendation.cache import NullCache
    from app.recommendation.config import RecoSettings
    from app.recommendation.db import RecoDatabase
    from app.recommendation.engine import RecommendationEngine
    from app.recommendation.embeddings import LocalHashEmbedder
    from app.recommendation.pipeline import PipelineService

    reco_url = _sync_dsn().replace("postgresql://", "postgresql+psycopg://", 1)
    settings = RecoSettings(
        database_url=reco_url,
        admin_token="round2-a-admin-token",
        cache_enabled=False,
        embedding_provider="local_hash",
        embedding_model="hash-ngram-1024-v1",
        embedding_dim=1024,
        recall_vector_k=24,
        recall_lexical_k=24,
    )
    db = RecoDatabase(reco_url)
    try:
        db.apply_migrations(settings.migrations_dir)
        embedder = LocalHashEmbedder(1024)
        pipeline = PipelineService(db, settings, embedder=embedder)
        imported = pipeline.import_products(
            [settings.demo_dataset_dir / "products.v1.jsonl"], PRODUCT_VERSION_TAG, actor="pytest-a"
        )
        version_id = imported["version"]["id"]
        pipeline.apply_suggestions(version_id, reviewer="pytest-a")
        published = pipeline.publish(version_id, actor="pytest-a")
        assert published["version"]["is_current"], published
        # 预热一次 engine，确保索引/嵌入与后续应用内实例一致（索引已由 publish 构建）
        engine = RecommendationEngine(db, settings, embedder=embedder, cache=NullCache())
        assert engine.repo.get_current_version("product"), "商品数据集未发布"
    finally:
        db.dispose()


@pytest.fixture(autouse=True)
def reset_redis() -> None:
    """每个用例前只清理本套件使用的限流键与顾问会话键。"""
    r = sync_redis.Redis.from_url(TEST_REDIS_URL)
    try:
        keys = list(r.scan_iter(match="hairbee:rl:*", count=200)) + list(
            r.scan_iter(match="hairbee:advisor:*", count=200)
        )
        if keys:
            r.delete(*keys)
    finally:
        r.close()


@pytest.fixture(scope="session")
def app(prepared_database):
    from app.integration.advisor_router import register as register_advisor
    from app.main import create_app

    application = create_app(modules=("foundation", "recommendation", "user_center"))
    # 模拟主控合并动作：顾问路由通过 register(app) 挂载（幂等）。
    # 必须在 TestClient 启动前完成——FastAPI 0.168 的 include_router 是惰性包装，
    # 启动后再挂载不会生效，也会让「第二个 TestClient」破坏同一 app 的 anyio portal。
    register_advisor(application)
    return application


@pytest.fixture(scope="session")
def client(app):
    from fastapi.testclient import TestClient

    with TestClient(app) as test_client:
        yield test_client


# ---------------------------------------------------------------- 常用工具
@pytest.fixture()
def register_user(client):
    """注册一个随机账号并返回 ``(user, token)``，避免用例间账号冲突。"""
    import uuid

    account = f"139{uuid.uuid4().int % 100000000:08d}"

    def _register(nickname: str = "回归用户") -> tuple[dict, dict]:
        resp = client.post(
            "/api/v1/auth/register",
            json={
                "account": account,
                "password": "HairBee@2026",
                "nickname": nickname,
                "consent_privacy": True,
            },
        )
        assert resp.status_code == 200, resp.text
        body = resp.json()
        assert body["code"] == 0, body
        return body["data"]["user"], body["data"]["token"]

    return _register


def auth_header(token: str | dict) -> dict[str, str]:
    access = token["access_token"] if isinstance(token, dict) else token
    return {"Authorization": f"Bearer {access}"}
