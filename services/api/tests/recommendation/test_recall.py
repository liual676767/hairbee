"""混合召回测试：查询构造、向量 + 词法 RRF、硬过滤集合约束与降级路径。"""
from __future__ import annotations

from conftest import PERSONA_P1, PERSONA_P3, product_groups

from app.recommendation.config import RecoSettings
from app.recommendation.embeddings import EmbeddingInfo
from app.recommendation.errors import RecoEmbeddingNotConfiguredError
from app.recommendation.filters import evaluate_filters
from app.recommendation.recall import RecallService, build_profile_query
from app.recommendation.repository import RecoRepository
from app.recommendation.schemas import RecommendationOptions, UserProfile


def _svc(engine, test_settings, embedder=None):
    return RecallService(RecoRepository(engine.db), embedder or engine.embedder, test_settings)


class TestQueryBuilder:
    def test_profile_query_contains_goal_and_signal_keywords(self):
        q = build_profile_query(UserProfile.model_validate({**PERSONA_P1, "preferred_ingredients": ["水杨酸"], "notes": "洗后希望发根立起来"}))
        assert "控油" in q["keywords"] and "蓬松" in q["keywords"]
        assert "油性头皮" in q["keywords"] and "细软" in q["keywords"]
        assert "水杨酸" in q["keywords"]
        assert "发根" in " ".join(q["keywords"]) or "立起来" in q["query_text"]
        assert len(q["keywords"]) <= 28
        assert q["query_text"]

    def test_query_empty_profile_defaults(self):
        q = build_profile_query(UserProfile())
        assert q["query_text"] == "头皮护理"


class TestHybridRecall:
    def test_candidates_are_subset_of_allowed_ids(self, engine, test_settings, seeded):
        product_version = engine.repo.get_current_version("product")
        products = engine.repo.load_products(product_version["id"], approved_only=True)
        assert len(products) == 29
        profile = UserProfile.model_validate(PERSONA_P3)
        outcome = evaluate_filters(products, profile, RecommendationOptions())
        allowed_ids = outcome.ids()
        assert 0 < len(allowed_ids) < len(products)

        candidates, meta = _svc(engine, test_settings).recall_products(product_version["id"], allowed_ids, profile)
        assert set(candidates) <= set(allowed_ids)
        assert meta["recalled"] == len(candidates) and meta["allowed"] == len(allowed_ids)
        by_id = {p["id"]: p for p in products}
        # 去屑画像的词法召回应当包含去屑类商品
        top_lex = sorted([c for c in candidates.values() if c.lexical_rank], key=lambda c: c.lexical_rank or 999)[:5]
        assert any("anti_dandruff" in by_id[c.product_id]["efficacy_tags"] for c in top_lex)

        # 向量召回真实执行（local_hash，非语义 → 显式 degraded 标注）
        assert meta["vector"]["used"] is True and meta["vector"]["status"] == "ok"
        assert meta["vector"]["provider"] == "local_hash" and meta["vector"]["semantic"] is False
        assert meta["vector"]["is_demo_vector"] is True
        assert meta["degraded"] is True and "LOCAL_HASH_DEMO_VECTOR_NON_SEMANTIC" in meta["degraded_reasons"]
        assert meta["vector"]["notice"]
        assert meta["lexical"]["used"] is True and meta["lexical"]["returned"] > 0

        best = max(candidates.values(), key=lambda c: c.rrf_norm)
        assert best.rrf_norm == 1.0
        for c in candidates.values():
            assert 0 < c.rrf_norm <= 1.0
            expected = 0.0
            if c.vector_rank is not None:
                expected += 1.0 / (60 + c.vector_rank)
            if c.lexical_rank is not None:
                expected += 1.0 / (60 + c.lexical_rank)
            assert abs(c.rrf_score - expected) < 1e-9
            assert c.sources == sorted((["vector"] if c.vector_rank else []) + (["lexical"] if c.lexical_rank else []))

    def test_recall_restricted_to_tiny_allowed_set(self, engine, test_settings, seeded):
        product_version = engine.repo.get_current_version("product")
        products = engine.repo.load_products(product_version["id"], approved_only=True)
        chosen = [p for p in products if p["product_uid"] in {"DEMO-P-004", "DEMO-P-018", "DEMO-P-020"}]
        allowed = [p["id"] for p in chosen]
        profile = UserProfile.model_validate(PERSONA_P3)
        candidates, meta = _svc(engine, test_settings).recall_products(product_version["id"], allowed, profile)
        assert set(candidates) <= set(allowed)
        assert meta["allowed"] == 3
        assert meta["not_recalled"] == [pid for pid in allowed if pid not in candidates]
        # 这些商品不含去屑功效，但词法仍可能因“舒缓/头皮”命中；关键是绝不能返回集合外商品
        assert meta["recalled"] == len(candidates)

    def test_empty_allowed_returns_no_candidates(self, engine, test_settings, seeded):
        version_id = engine.repo.get_current_version("product")["id"]
        candidates, meta = _svc(engine, test_settings).recall_products(
            version_id, [], UserProfile.model_validate(PERSONA_P1)
        )
        assert candidates == {} and meta["recalled"] == 0
        assert meta["vector"]["status"] == "not_attempted"


class _FailingEmbedder:
    def __init__(self):
        self.info = EmbeddingInfo(
            provider="openai_compatible", model="text-embedding-v3", dimension=1024, semantic=True, is_demo_vector=False, notice=None
        )
        self.calls = 0

    def embed(self, texts):
        self.calls += 1
        raise RecoEmbeddingNotConfiguredError("Embedding 服务限流/不可用（测试模拟）")


class TestDegradedPaths:
    def test_vector_failure_falls_back_to_lexical_only(self, engine, test_settings, seeded):
        version_id = engine.repo.get_current_version("product")["id"]
        products = engine.repo.load_products(version_id, approved_only=True)
        profile = UserProfile.model_validate(PERSONA_P3)
        allowed_ids = evaluate_filters(products, profile, RecommendationOptions()).ids()
        fake = _FailingEmbedder()
        # 先伪造与新 embedder 配置匹配的向量条数，使召回进入真实调用分支
        route = test_settings.recall_vector_k
        orig_count = engine.repo.count_embeddings
        try:
            engine.repo.count_embeddings = lambda *a, **k: 29  # type: ignore[method-assign]
            candidates, meta = RecallService(engine.repo, fake, test_settings).recall_products(version_id, allowed_ids, profile)
        finally:
            engine.repo.count_embeddings = orig_count  # type: ignore[method-assign]
        assert fake.calls == 1
        assert meta["vector"]["used"] is False and meta["vector"]["status"] == "failed"
        assert "VECTOR_RECALL_FAILED" in meta["degraded_reasons"]
        assert meta["degraded"] is True and meta["lexical"]["used"] is True
        assert candidates and all(c.vector_rank is None and "lexical" in c.sources for c in candidates.values())
        assert route > 0

    def test_missing_vectors_for_current_embedding_config_skips_vector(self, engine, test_settings, seeded):
        version_id = engine.repo.get_current_version("product")["id"]
        products = engine.repo.load_products(version_id, approved_only=True)
        profile = UserProfile.model_validate(PERSONA_P3)
        allowed_ids = evaluate_filters(products, profile, RecommendationOptions()).ids()

        class RealLookingEmbedder(_FailingEmbedder):
            def embed(self, texts):  # 不应被调用：库内没有该 provider/model 的向量
                raise AssertionError("索引缺失时不应调用 Embedding 服务")

        candidates, meta = RecallService(engine.repo, RealLookingEmbedder(), test_settings).recall_products(
            version_id, allowed_ids, profile
        )
        assert meta["vector"]["status"] == "index_missing_for_embedding_config"
        assert "VECTOR_INDEX_MISSING" in meta["degraded_reasons"]
        assert candidates and all("lexical" in c.sources for c in candidates.values())
