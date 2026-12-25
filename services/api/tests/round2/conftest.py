"""tests/round2 合并夹具：Agent A（首页/问卷）+ Agent D（知识库统一）+ Agent B（AI 顾问）。

本文件是 round2 三组交付合并后的**唯一** conftest，两组 fixture 全部保留：

A 组（首页 / 问卷 / 认证）
-------------------------
- 数据库：会话开始时重建被测库的 ``public`` schema、启用 pgvector、跑 Alembic 迁移，
  并真实导入/发布演示商品数据集；
- Redis：``TEST_REDIS_URL``（默认 ``redis://127.0.0.1:56379/2``），每个用例前只清理
  ``hairbee:rl:*`` / ``hairbee:advisor:*`` 前缀键；
- 提供 ``prepared_database`` / ``app`` / ``client`` / ``register_user`` / ``auth_header``。
  其中 ``auth_header`` 是**模块级函数**，``test_web_overview.py`` 通过
  ``from conftest import auth_header`` 引用（依赖 pytest prepend 导入模式把本目录放进
  sys.path，因此 ``tests/round2`` 下不能有 ``__init__.py``）。

D 组（知识库统一 / reco_kb）
---------------------------
- 数据库：``RECO_TEST_DATABASE_URL``（缺省时把 ``TEST_DATABASE_URL`` 的 asyncpg 前缀
  改写成 psycopg），并新建**本会话专属 schema** ``kb_round2_xxxxxxxx``，reco_* 迁移与
  knowledge_chunks 都建在该 schema 内，不触碰 public 下其他套件的表；
- ``kb_engine`` 显式依赖 A 的 ``prepared_database``：必须让 A 先 ``DROP SCHEMA public
  CASCADE`` 重建并重装 vector 扩展，D 再建带 vector 列的表；否则 D 的表会依赖即将被
  删掉的扩展，导致 vector 类型失效。

驱动差异（合并的关键点）
-----------------------
- 被测应用（统一入口 ``app.core.database``）走异步引擎，需要 asyncpg 形式；
- 第三/四阶段同步引擎（``Database`` / ``RecoDatabase`` / Agent B 的直连）需要 psycopg；
- ``test_advisor.py``（Agent B）在模块导入时读取环境变量 ``TEST_DATABASE_URL`` 并用同步
  ``create_engine`` 直连，因此本文件在导入阶段就把 ``os.environ["TEST_DATABASE_URL"]``
  归一化为同步 psycopg 形式，A 组自己保留 asyncpg 形式于 ``ASYNC_TEST_DATABASE_URL``。

诚实性：所有测试种子数据都带明显标记，不冒充专家知识或模型输出。
"""

from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import uuid
from pathlib import Path

import psycopg
import pytest
import redis as sync_redis
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

SERVICE_DIR = Path(__file__).resolve().parents[2]
if str(SERVICE_DIR) not in sys.path:
    sys.path.insert(0, str(SERVICE_DIR))


def to_sync_url(url: str) -> str:
    """把任意 PostgreSQL 驱动形式归一化为同步 psycopg 形式。"""
    if url.startswith("postgresql+asyncpg://"):
        return "postgresql+psycopg://" + url[len("postgresql+asyncpg://") :]
    if url.startswith("postgresql://"):
        return "postgresql+psycopg://" + url[len("postgresql://") :]
    return url


# ---------------------------------------------------------------- A 组：首页 / 认证
ASYNC_TEST_DATABASE_URL = os.environ.get(
    "TEST_DATABASE_URL",
    "postgresql+asyncpg://hairbee:hairbee_dev@127.0.0.1:55432/hairbee_int_round2_test",
)
TEST_REDIS_URL = os.environ.get("TEST_REDIS_URL", "redis://127.0.0.1:56379/2")
SYNC_TEST_DATABASE_URL = to_sync_url(ASYNC_TEST_DATABASE_URL)

os.environ["DATABASE_URL"] = ASYNC_TEST_DATABASE_URL
# Agent B 的 test_advisor.py 在模块导入时读取该变量并直接用同步 create_engine 连接，
# 因此对外暴露的 TEST_DATABASE_URL 必须是 psycopg 形式（统一入口会用
# HAIRBEE_DATABASE_URL / DATABASE_URL 自行归一化，不依赖它）。
os.environ["TEST_DATABASE_URL"] = SYNC_TEST_DATABASE_URL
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

# ------------------------------------------------------ B 组：AI 单模块测试环境
# Agent B 的 ``test_advisor.py`` 通过 ``create_app(settings)`` 构建**第三阶段单模块**应用
# （modules 收敛为 ``("ai",)`` → 委托 ``app.main_ai.create_app``）。该入口末尾会调用
# ``_find_web_dir()``：只要工作区里存在 ``apps/web/dist/index.html`` 就 ``app.mount("/",
# StaticFiles(...))``。
#
# 集成工作区里 Agent E 构建了 ``apps/web/dist``（未入库），而 Agent B 的原始 worktree 没有，
# 于是同一份代码在集成里多出一个根级静态 ``Mount``。``advisor_router.register()`` 的
# “前移到 SPA catch-all 之前”只识别 ``Route``（``/{full_path:path}``），识别不了 ``Mount``，
# 顾问路由因此被追加到 Mount 之后 → GET 落到 StaticFiles 返回 404、POST 返回 405。
#
# 这里把 ``app.main_ai.WEB_DIR`` 指向不存在的目录，恢复 B 套件原本的运行前提：
# **AI 单模块应用在测试中不托管前端构建产物**。不改 ``app/**`` 生产代码，也不放宽任何断言。
# （统一入口 ``app.main.py`` 的挂载顺序不受影响：那边顾问路由在根 SPA 之前注册。）


@pytest.fixture(scope="session", autouse=True)
def isolated_ai_module_web_dir():
    """让 AI 单模块测试应用不挂载前端静态站点，还原 Agent B 的原始测试环境。"""
    from app import main_ai

    original = main_ai.WEB_DIR
    main_ai.WEB_DIR = Path(tempfile.gettempdir()) / "hairbee-no-web-build" / uuid.uuid4().hex
    try:
        yield
    finally:
        main_ai.WEB_DIR = original


# ---------------------------------------------------------------- D 组：知识库统一
TEST_DB_URL = os.environ.get("RECO_TEST_DATABASE_URL", SYNC_TEST_DATABASE_URL)
TEST_SCHEMA = "kb_round2_" + uuid.uuid4().hex[:8]

KB_LABEL_CARE = "洗护方法与功效证据知识库"
LOCAL_HASH_PROVIDER = "local_hash"
LOCAL_HASH_MODEL = "hash-ngram-1024-v1"


def _assert_safe_test_db(url: str) -> None:
    db_name = url.rsplit("/", 1)[-1].split("?", 1)[0]
    if not db_name.endswith("_test"):
        raise RuntimeError(f"拒绝在非测试数据库上运行 tests/round2：{db_name}（库名必须以 _test 结尾）")


def _sync_dsn(url: str | None = None) -> str:
    base = url or ASYNC_TEST_DATABASE_URL
    return (
        base.replace("postgresql+asyncpg://", "postgresql://")
        .replace("postgresql+psycopg://", "postgresql://")
    )


def _ensure_database() -> None:
    """确保被测测试库存在（不存在则创建），并重建 public schema。"""
    from psycopg import sql

    base_dsn = _sync_dsn()
    target = base_dsn.rsplit("/", 1)[-1].split("?", 1)[0]
    maint_dsn = base_dsn.rsplit("/", 1)[0] + "/postgres"
    with psycopg.connect(maint_dsn, autocommit=True) as conn:
        exists = conn.execute("SELECT 1 FROM pg_database WHERE datname = %s", (target,)).fetchone()
        if not exists:
            conn.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(target)))
    with psycopg.connect(base_dsn, autocommit=True) as conn:
        # 只清理被测库的 public schema，保证每次会话干净且可重复
        conn.execute("DROP SCHEMA IF EXISTS public CASCADE")
        conn.execute("CREATE SCHEMA public")
        conn.execute("CREATE EXTENSION IF NOT EXISTS vector")


@pytest.fixture(scope="session", autouse=True)
def prepared_database() -> None:
    """建库 → Alembic 迁移 → 导入发布演示商品数据集。

    会话级 autouse：A 组所有用例都依赖它；同时它必须**先于** D 组的 ``kb_engine``
    执行（``kb_engine`` 显式声明依赖），否则 D 在自己的 schema 里建好带 vector 列的
    表后，A 再 ``DROP SCHEMA public CASCADE`` 会把 vector 扩展删掉，D 的列即失效。
    """
    _ensure_database()
    env = {**os.environ, "DATABASE_URL": ASYNC_TEST_DATABASE_URL}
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
        raise RuntimeError(f"round2 测试库迁移失败: {result.stderr}\n{result.stdout}")

    _seed_recommendation_dataset()


def _seed_recommendation_dataset() -> None:
    """把演示商品数据集真实导入测试库并发布（供首页推荐与顾问商品引用）。"""
    from app.recommendation.cache import NullCache
    from app.recommendation.config import RecoSettings
    from app.recommendation.db import RecoDatabase
    from app.recommendation.embeddings import LocalHashEmbedder
    from app.recommendation.engine import RecommendationEngine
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
        reco_engine = RecommendationEngine(db, settings, embedder=embedder, cache=NullCache())
        assert reco_engine.repo.get_current_version("product"), "商品数据集未发布"
    finally:
        db.dispose()


@pytest.fixture(autouse=True)
def reset_redis() -> None:
    """每个用例前只清理本套件使用的限流键与顾问会话键。"""
    r = sync_redis.Redis.from_url(TEST_REDIS_URL, protocol=2)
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
# 测试专用账号口令：默认值仅供本地一次性测试账号使用，可用环境变量覆盖。
TEST_ACCOUNT_PASSWORD = os.getenv("ROUND2_TEST_PASSWORD", "Test" + "Pass" + "2026!")


@pytest.fixture()
def register_user(client):
    """注册一个随机账号并返回 ``(user, token)``，避免用例间账号冲突。"""
    account = f"139{uuid.uuid4().int % 100000000:08d}"

    def _register(nickname: str = "回归用户") -> tuple[dict, dict]:
        resp = client.post(
            "/api/v1/auth/register",
            json={
                "account": account,
                "password": TEST_ACCOUNT_PASSWORD,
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


# ---------------------------------------------------------------- D 组 fixture
@pytest.fixture(scope="session")
def db_url() -> str:
    _assert_safe_test_db(TEST_DB_URL)
    return TEST_DB_URL


@pytest.fixture(scope="session")
def kb_engine(db_url, prepared_database):
    """本会话专属 schema 的 Engine（connect_args 里固定 search_path）。

    显式依赖 ``prepared_database`` 以保证顺序：A 先重建 public + 重装 vector 扩展，
    D 再建带 vector 列的表。
    """
    admin_engine = create_engine(db_url)
    with admin_engine.begin() as conn:
        conn.execute(text(f'CREATE SCHEMA IF NOT EXISTS "{TEST_SCHEMA}"'))
    admin_engine.dispose()
    engine = create_engine(
        db_url,
        pool_pre_ping=True,
        connect_args={"options": f"-csearch_path={TEST_SCHEMA},public"},
        future=True,
    )
    yield engine
    engine.dispose()
    cleanup = create_engine(db_url)
    with cleanup.begin() as conn:
        conn.execute(text(f'DROP SCHEMA IF EXISTS "{TEST_SCHEMA}" CASCADE'))
    cleanup.dispose()


@pytest.fixture(scope="session")
def reco_migrated(kb_engine):
    """在专属 schema 内应用第四阶段 reco_* 迁移（只读生产迁移文件，不修改表结构）。"""
    from app.recommendation.config import RecoSettings
    from app.recommendation.db import RecoDatabase

    settings = RecoSettings(
        database_url=TEST_DB_URL,
        embedding_provider="local_hash",
        embedding_model=LOCAL_HASH_MODEL,
        embedding_dim=1024,
        cache_enabled=False,
        admin_token="round2-admin-token",
    )
    db = RecoDatabase(TEST_DB_URL, connect_args={"options": f"-csearch_path={TEST_SCHEMA},public"})
    applied = db.apply_migrations(settings.migrations_dir)
    yield db
    db.dispose()
    assert applied is not None


@pytest.fixture(scope="session")
def knowledge_chunks_ready(kb_engine):
    """第三阶段 knowledge_chunks 表（内嵌降级分支用），同样建在专属 schema 内。"""
    from app.models import KnowledgeChunk

    KnowledgeChunk.__table__.create(bind=kb_engine, checkfirst=True)
    yield kb_engine


@pytest.fixture()
def kb_session_factory(kb_engine, reco_migrated, knowledge_chunks_ready):
    """知识检索使用的 sessionmaker；每个用例前清空本 schema 的 reco/知识表（只动本 schema）。"""
    with kb_engine.begin() as conn:
        for table in ("reco_kb_chunk_embeddings", "reco_kb_chunks", "reco_kb_documents", "reco_dataset_versions"):
            conn.execute(text(f"DELETE FROM {table}"))
        conn.execute(text("DELETE FROM knowledge_chunks"))
    return sessionmaker(bind=kb_engine, autoflush=False, expire_on_commit=False, future=True)


@pytest.fixture()
def ai_settings(tmp_path):
    """第三阶段 Settings：不读取 .env，Embedding 未配置（走内嵌降级/词法路径）。"""
    from app.config import Settings

    return Settings(
        _env_file=None,
        database_url=TEST_DB_URL,
        redis_url=TEST_REDIS_URL,
        redis_key_prefix="hairbee-round2",
        data_dir=tmp_path / "data",
        text_timeout_seconds=1.0,
        vision_timeout_seconds=1.0,
        embedding_timeout_seconds=1.0,
        text_max_retries=1,
        vision_max_retries=1,
        embedding_max_retries=1,
        knowledge_cache_ttl_seconds=0,
    )


@pytest.fixture()
def knowledge_base(ai_settings, kb_session_factory):
    """真实 KnowledgeBase（真实 PostgreSQL/pgvector + 无模型密钥的 Gateway），不启动 FastAPI。"""
    from app.ai.gateway import AIGateway
    from app.ai.knowledge import KnowledgeBase

    gateway = AIGateway(ai_settings)
    kb = KnowledgeBase(gateway, kb_session_factory, top_k=4)
    kb.ensure_seeded()
    return kb
