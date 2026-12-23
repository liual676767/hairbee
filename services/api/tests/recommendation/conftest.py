"""第四阶段推荐域测试夹具。

隔离策略：
  * 测试库使用独立的 hairbee_test 数据库（不触碰共享的 hairbee 库）；
  * 每个 pytest 会话在 hairbee_test 内创建独立 schema（reco_test_xxxxxxxx），连接参数
    options=-csearch_path=<schema>,public，会话结束仅 DROP 本会话创建的 schema；
  * 会话级导入一次演示数据集与四大知识库（test-knowledge-v1 / test-products-v1），
    业务测试通过 user_key 等维度隔离，不依赖测试执行顺序。
"""
from __future__ import annotations

import os
import sys
import uuid
from pathlib import Path

import pytest
from sqlalchemy import text

SERVICE_DIR = Path(__file__).resolve().parents[2]
if str(SERVICE_DIR) not in sys.path:
    sys.path.insert(0, str(SERVICE_DIR))

TEST_DB_URL = os.environ.get(
    "RECO_TEST_DATABASE_URL", "postgresql+psycopg://hairbee:hairbee_dev@127.0.0.1:55432/hairbee_test"
)
TEST_SCHEMA = "reco_test_" + uuid.uuid4().hex[:8]
ADMIN_TOKEN = "test-admin-token"


@pytest.fixture(scope="session")
def test_settings():
    from app.recommendation.config import RecoSettings

    return RecoSettings(
        database_url=TEST_DB_URL,
        admin_token=ADMIN_TOKEN,
        cache_enabled=False,
        embedding_provider="local_hash",
        embedding_model="hash-ngram-1024-v1",
        embedding_dim=1024,
        recall_vector_k=24,
        recall_lexical_k=24,
    )


@pytest.fixture(scope="session")
def test_db(test_settings):
    from sqlalchemy import create_engine

    from app.recommendation.db import RecoDatabase

    # 先创建本会话专属 schema（search_path 中不存在的 schema 会被忽略而落到 public）
    admin_engine = create_engine(TEST_DB_URL)
    with admin_engine.begin() as conn:
        conn.execute(text(f'CREATE SCHEMA IF NOT EXISTS "{TEST_SCHEMA}"'))
    admin_engine.dispose()
    db = RecoDatabase(TEST_DB_URL, connect_args={"options": f"-csearch_path={TEST_SCHEMA},public"})
    db.apply_migrations(test_settings.migrations_dir)
    yield db
    try:
        with db.engine.begin() as conn:
            conn.execute(text(f'DROP SCHEMA IF EXISTS "{TEST_SCHEMA}" CASCADE'))
    finally:
        db.dispose()


@pytest.fixture(scope="session")
def embedder():
    from app.recommendation.embeddings import LocalHashEmbedder

    return LocalHashEmbedder(1024)


@pytest.fixture(scope="session")
def pipeline(test_db, test_settings, embedder):
    from app.recommendation.pipeline import PipelineService

    return PipelineService(test_db, test_settings, embedder=embedder)


@pytest.fixture(scope="session")
def seeded(test_db, test_settings, pipeline):
    k = pipeline.import_knowledge([test_settings.knowledge_dataset_dir], "test-knowledge-v1", actor="pytest")
    k_apply = pipeline.apply_suggestions(k["version"]["id"], reviewer="pytest-reviewer")
    k_pub = pipeline.publish(k["version"]["id"], actor="pytest")
    p = pipeline.import_products([test_settings.demo_dataset_dir / "products.v1.jsonl"], "test-products-v1", actor="pytest")
    p_apply = pipeline.apply_suggestions(p["version"]["id"], reviewer="pytest-reviewer")
    p_pub = pipeline.publish(p["version"]["id"], actor="pytest")
    return {
        "knowledge_version_id": k["version"]["id"],
        "product_version_id": p["version"]["id"],
        "knowledge_apply": k_apply,
        "product_apply": p_apply,
        "knowledge_publish": k_pub,
        "product_publish": p_pub,
        "knowledge_import": k,
        "product_import": p,
    }


@pytest.fixture(scope="session")
def engine(test_db, test_settings, embedder, seeded):
    from app.recommendation.cache import NullCache
    from app.recommendation.engine import RecommendationEngine

    return RecommendationEngine(test_db, test_settings, embedder=embedder, cache=NullCache())


@pytest.fixture()
def memory_engine(test_db, test_settings, embedder, seeded):
    from app.recommendation.cache import InMemoryCache
    from app.recommendation.engine import RecommendationEngine

    return RecommendationEngine(test_db, test_settings, embedder=embedder, cache=InMemoryCache())


def unique_user(prefix: str = "u") -> str:
    return f"{prefix}-{uuid.uuid4().hex[:10]}"


# 常用画像：油性细软、控油蓬松、预算 60、排除硅油
PERSONA_P1 = {
    "age_range": "18_24",
    "hair_type": "straight_fine",
    "scalp_oiliness": "oily",
    "dandruff": "none",
    "scalp_itching": "none",
    "scalp_sensitivity": "none",
    "hair_loss": "none",
    "chemical_treatment": ["none"],
    "warning_signs": ["none"],
    "care_goals": ["oil_control", "volume"],
    "fragrance_preference": "no_preference",
    "special_conditions": ["none"],
    "budget_max": 60,
    "excluded_ingredients": ["硅油"],
}
# 敏感头皮、香味敏感、舒缓、预算 120
PERSONA_P2 = {
    "age_range": "25_34",
    "hair_type": "straight_medium",
    "scalp_oiliness": "oily",
    "dandruff": "none",
    "scalp_itching": "occasional",
    "scalp_sensitivity": "high",
    "hair_loss": "none",
    "chemical_treatment": ["none"],
    "warning_signs": ["none"],
    "care_goals": ["scalp_soothing"],
    "fragrance_preference": "fragrance_free",
    "special_conditions": ["none"],
    "budget_max": 120,
    "excluded_ingredients": ["香精", "酒精"],
}
# 油性头皮 + 中度头屑 + 瘙痒、去屑、预算 100
PERSONA_P3 = {
    "age_range": "18_24",
    "hair_type": "straight_medium",
    "scalp_oiliness": "very_oily",
    "dandruff": "moderate",
    "scalp_itching": "frequent",
    "scalp_sensitivity": "mild",
    "hair_loss": "under_50",
    "chemical_treatment": ["none"],
    "warning_signs": ["none"],
    "care_goals": ["anti_dandruff", "oil_control"],
    "fragrance_preference": "no_preference",
    "special_conditions": ["none"],
    "budget_max": 100,
    "excluded_ingredients": [],
}
# 染烫受损、修护、预算 150
PERSONA_P4 = {
    "age_range": "25_34",
    "hair_type": "wavy",
    "scalp_oiliness": "normal",
    "dandruff": "none",
    "scalp_itching": "none",
    "scalp_sensitivity": "mild",
    "hair_loss": "none",
    "chemical_treatment": ["bleach", "dye"],
    "warning_signs": ["none"],
    "care_goals": ["repair_damage"],
    "fragrance_preference": "no_preference",
    "special_conditions": ["none"],
    "budget_max": 150,
    "excluded_ingredients": [],
}
# 孕期 + 掉发焦虑、预算 200、温和
PERSONA_P5 = {
    "age_range": "25_34",
    "hair_type": "straight_medium",
    "scalp_oiliness": "normal",
    "dandruff": "mild",
    "scalp_itching": "occasional",
    "scalp_sensitivity": "mild",
    "hair_loss": "over_100",
    "hair_loss_duration": "3_to_12_months",
    "thinning_areas": ["parting"],
    "chemical_treatment": ["none"],
    "warning_signs": ["none"],
    "care_goals": ["hair_loss_care", "scalp_soothing"],
    "fragrance_preference": "fragrance_free",
    "special_conditions": ["pregnancy"],
    "budget_max": 200,
    "excluded_ingredients": ["水杨酸"],
    "notes": "孕期想找温和的头皮护理产品，担心掉发",
}
ALL_PERSONAS = {"P1": PERSONA_P1, "P2": PERSONA_P2, "P3": PERSONA_P3, "P4": PERSONA_P4, "P5": PERSONA_P5}


def assert_no_silicone(product: dict) -> bool:
    return not any(ing.get("canonical_group") == "silicone" for ing in product["ingredients"])


def product_groups(product: dict) -> set[str]:
    return {ing["canonical_group"] for ing in product["ingredients"] if ing.get("canonical_group")}
