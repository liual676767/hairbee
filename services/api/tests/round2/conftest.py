"""Agent D 知识库统一测试夹具（tests/round2）。

隔离策略（对应 docs/round2/INTERFACE_FREEZE.md §4）：
  * 使用 Agent D 独占测试库 `hairbee_d_test`（TEST_DATABASE_URL / RECO_TEST_DATABASE_URL），
    库名必须以 `_test` 结尾，否则拒绝运行；
  * 在库内新建本会话专属 schema（`kb_round2_xxxxxxxx`），reco_* 迁移与第三阶段
    knowledge_chunks 表都建在该 schema 内，不触碰 public 下其他套件的表；
  * 会话结束只 DROP 本会话创建的 schema，不 DROP 数据库、不 TRUNCATE 其他 schema；
  * 不依赖 tests/ai 或 tests/recommendation 的 conftest（同名 conftest 会 ImportError，
    本项目既定做法是分套件运行）。
"""
from __future__ import annotations

import os
import sys
import uuid
from pathlib import Path

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

SERVICE_DIR = Path(__file__).resolve().parents[2]
if str(SERVICE_DIR) not in sys.path:
    sys.path.insert(0, str(SERVICE_DIR))

TEST_DB_URL = os.environ.get(
    "RECO_TEST_DATABASE_URL",
    os.environ.get("TEST_DATABASE_URL", "postgresql+psycopg://hairbee:hairbee_dev@127.0.0.1:55432/hairbee_d_test"),
)
TEST_SCHEMA = "kb_round2_" + uuid.uuid4().hex[:8]

KB_LABEL_CARE = "洗护方法与功效证据知识库"
LOCAL_HASH_PROVIDER = "local_hash"
LOCAL_HASH_MODEL = "hash-ngram-1024-v1"


def _assert_safe_test_db(url: str) -> None:
    db_name = url.rsplit("/", 1)[-1].split("?", 1)[0]
    if not db_name.endswith("_test"):
        raise RuntimeError(f"拒绝在非测试数据库上运行 tests/round2：{db_name}（库名必须以 _test 结尾）")


@pytest.fixture(scope="session")
def db_url() -> str:
    _assert_safe_test_db(TEST_DB_URL)
    return TEST_DB_URL


@pytest.fixture(scope="session")
def kb_engine(db_url):
    """本会话专属 schema 的 Engine（connect_args 里固定 search_path）。"""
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
        redis_url=os.environ.get("TEST_REDIS_URL", "redis://127.0.0.1:56379/5"),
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

