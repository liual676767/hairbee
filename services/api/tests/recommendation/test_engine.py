"""推荐引擎端到端测试：画像匹配过程、九维得分、最终依据、数据来源不变量、缓存与降级。"""
from __future__ import annotations

import uuid

import pytest
from sqlalchemy import create_engine, text

from conftest import ALL_PERSONAS, PERSONA_P1, PERSONA_P2, PERSONA_P3, PERSONA_P4, PERSONA_P5, TEST_DB_URL, product_groups, unique_user

from app.recommendation.constants import DEMO_PRODUCT_NOTICE, ENGINE_VERSION
from app.recommendation.engine import RecommendationEngine
from app.recommendation.errors import RecoEngineNotReadyError, RecoNotFoundError, RecoValidationError
from app.recommendation.schemas import RecommendationRequest


def _run(engine, persona, user_key=None, options=None):
    payload = {"user_key": user_key or unique_user("engine"), "profile": persona}
    if options:
        payload["options"] = options
    request = RecommendationRequest.model_validate(payload)
    return request, engine.recommend(request)


def _approved_products(engine):
    version = engine.repo.get_current_version("product")
    return {p["id"]: p for p in engine.repo.load_products(version["id"], approved_only=True)}


class TestPersonaMatchingProcess:
    @pytest.mark.parametrize("persona_key", list(ALL_PERSONAS))
    def test_every_persona_gets_traceable_recommendations(self, engine, persona_key):
        persona = ALL_PERSONAS[persona_key]
        _, res = _run(engine, persona, user_key=f"persona-{persona_key}")
        recs = res["recommendations"]
        assert len(recs) >= 1, persona_key
        assert res["engine_version"] == ENGINE_VERSION
        assert res["dataset"]["is_demo_dataset"] is True and res["dataset"]["demo_banner"]
        assert "synthetic_demo_dataset_v1" in res["dataset"]["demo_banner"]
        policy = res["data_policy"]
        assert policy["all_results_from_product_db"] is True and policy["llm_generated_products"] is False
        assert policy["returned_count"] == len(recs) and policy["returned_ids_verified_in_db"] is True
        assert policy["approved_only"] is True and policy["candidate_pool_size"] == 29

        db_products = _approved_products(engine)
        trace = res["trace"]
        assert trace["hard_filter"]["total_approved"] == 29
        assert trace["hard_filter"]["allowed"] + trace["hard_filter"]["excluded"] == 29
        assert trace["recall"]["recalled"] == trace["scoring"]["candidates_scored"]
        assert len(trace["diversity"]["selected"]) == len(recs)
        assert trace["scoring"]["candidates_scored"] >= len(recs)

        scores_seen = []
        for idx, rec in enumerate(recs, start=1):
            product = rec["product"]
            assert product["id"] in db_products, "推荐结果必须来自商品数据库"
            db_p = db_products[product["id"]]
            assert product["product_uid"] == db_p["product_uid"]
            assert product["price_cents"] == db_p["price_cents"]
            assert product["name"] == db_p["name"] and product["brand"] == db_p["brand"]
            assert rec["rank"] == idx
            assert product["is_demo"] is True and product["purchase_url"] is None
            assert product["demo_notice"] == DEMO_PRODUCT_NOTICE
            # 每个维度都有原始分、权重、加权分与中文依据
            dims = rec["dimension_scores"]
            assert len(dims) == 9
            assert abs(sum(d["weight"] for d in dims) - 1.0) < 1e-6
            for d in dims:
                assert 0.0 <= d["score"] <= 1.0
                assert abs(d["weighted_score"] - round(d["score"] * d["weight"], 4)) < 1e-3
                assert isinstance(d["reasons"], list) and len(d["reasons"]) >= 1
                assert d["key"] != "semantic_relevance" or d["evidence"]
            assert abs(sum(d["weighted_score"] for d in dims) - rec["final_score"]) < 2e-3
            assert len(rec["why_recommended"]) >= 4
            assert any("综合排序" in w for w in rec["why_recommended"])
            assert len(rec["matched_factors"]) >= 1
            assert rec["cautions"] and any("演示数据" in c for c in rec["cautions"])
            scores_seen.append(rec["final_score"])
        assert scores_seen == sorted(scores_seen, reverse=True), "最终排序必须按综合得分降序"
        # 同一画像不重复推荐同一商品
        uids = [r["product"]["product_uid"] for r in recs]
        assert len(uids) == len(set(uids))

        # 持久化快照可回放
        stored = engine.get_recommendation(res["recommendation_id"])
        assert stored["response"]["recommendations"][0]["product"]["product_uid"] == uids[0]
        assert stored["user_key"] == res["user_key"]

    def test_p1_oil_control_volume_silicone_free_budget_60(self, engine):
        _, res = _run(engine, PERSONA_P1, user_key=unique_user("p1"), options={"limit": 3})
        recs = res["recommendations"]
        assert len(recs) == 3
        db_products = _approved_products(engine)
        for rec in recs:
            product = rec["product"]
            assert product["price_yuan"] <= 60.0
            assert "silicone" not in product_groups(db_products[product["id"]])
        assert [r["product"]["brand_code"] for r in recs] == list(dict.fromkeys(r["product"]["brand_code"] for r in recs))
        top = recs[0]
        assert top["product"]["product_uid"] == "DEMO-P-001"
        dims = {d["key"]: d for d in top["dimension_scores"]}
        assert dims["efficacy_match"]["score"] == 1.0 and dims["semantic_relevance"]["score"] == 1.0
        assert "控油" in top["why_recommended"][0] and "蓬松" in top["why_recommended"][0]
        # 硬过滤过程可读：排除的硅油商品与超预算商品均有记录
        hf = res["trace"]["hard_filter"]
        assert hf["by_reason"].get("BUDGET_EXCEEDED", 0) > 0 and hf["by_reason"].get("INGREDIENT_EXCLUDED", 0) > 0
        excluded = {e["product_uid"]: [r["code"] for r in e["reasons"]] for e in hf["exclusions"]}
        assert "INGREDIENT_EXCLUDED" in excluded["DEMO-P-029"] or "INGREDIENT_EXCLUDED" in excluded["DEMO-P-030"]
        # 召回与降级透明
        recall = res["trace"]["recall"]
        assert recall["vector"]["provider"] == "local_hash" and recall["vector"]["semantic"] is False
        assert res["meta"]["degraded"] is True and "LOCAL_HASH_DEMO_VECTOR_NON_SEMANTIC" in res["meta"]["degraded_reasons"]
        assert res["trace"]["profile_effective"]["effective_goals"] == {"oil_control": 1.0, "volume": 1.0}

    def test_p2_sensitive_fragrance_free_no_irritants(self, engine):
        _, res = _run(engine, PERSONA_P2, user_key=unique_user("p2"))
        db_products = _approved_products(engine)
        assert len(res["recommendations"]) == 3
        for rec in res["recommendations"]:
            p = db_products[rec["product"]["id"]]
            groups = product_groups(p)
            assert "fragrance" not in groups and "alcohol" not in groups
            assert p["irritation_risk"] != "high"
            assert p["price_cents"] <= 12000
        top = res["recommendations"][0]
        assert "scalp_soothing" in top["product"]["efficacy_tags"]
        hf = res["trace"]["hard_filter"]
        assert hf["by_reason"].get("INGREDIENT_EXCLUDED", 0) >= 10
        excluded = {e["product_uid"]: {r["code"] for r in e["reasons"]} for e in hf["exclusions"]}
        assert "INGREDIENT_EXCLUDED" in excluded["DEMO-P-029"]

    def test_p3_dandruff_moderate_top_has_anti_dandruff(self, engine):
        _, res = _run(engine, PERSONA_P3, user_key=unique_user("p3"))
        recs = res["recommendations"]
        assert len(recs) >= 2
        assert "anti_dandruff" in recs[0]["product"]["efficacy_tags"]
        assert recs[0]["product"]["price_yuan"] <= 100.0
        assert any("去屑" in w for w in recs[0]["why_recommended"])
        eff = {d["key"]: d for d in recs[0]["dimension_scores"]}["efficacy_match"]
        assert "去屑" in eff["reasons"][0]
        # 头皮适配中头屑/瘙痒分量应有满分佐证
        scalp = {d["key"]: d for d in recs[0]["dimension_scores"]}["scalp_fit"]
        assert scalp["evidence"]["components"]["dandruff"] == 1.0

    def test_p4_damaged_hair_repair_products(self, engine):
        _, res = _run(engine, PERSONA_P4, user_key=unique_user("p4"))
        recs = res["recommendations"]
        assert len(recs) == 3
        assert "repair_damage" in recs[0]["product"]["efficacy_tags"]
        for rec in recs:
            assert rec["product"]["price_yuan"] <= 150.0
            assert set(rec["product"]["efficacy_tags"]) & {"repair_damage", "hydrating", "frizz_control"}

    def test_p5_pregnancy_conservative_and_notices(self, engine):
        _, res = _run(engine, PERSONA_P5, user_key=unique_user("p5"))
        recs = res["recommendations"]
        db_products = _approved_products(engine)
        assert len(recs) >= 2
        for rec in recs:
            p = db_products[rec["product"]["id"]]
            groups = product_groups(p)
            assert "salicylic_acid" not in groups and "alcohol" not in groups
            assert "pregnancy_consult" not in p["cautions_tags"]
            assert p["price_cents"] <= 20000
            assert p["product_uid"] != "DEMO-P-016"
        notices = " ".join(res["trace"]["notices"])
        assert "孕期" in notices or "特殊人群" in notices
        assert any("特殊人群" in n for n in res["trace"]["notices"])
        auto_terms = res["trace"]["hard_filter"]["effective_exclusions"]["auto_terms"]
        assert {"水杨酸", "酮康唑"} <= {t["raw"] for t in auto_terms}

    def test_p5_pregnancy_never_returns_unverified_special_claim(self, engine):
        _, res = _run(engine, {**PERSONA_P5, "budget_max": 500, "excluded_ingredients": []}, user_key=unique_user("p5b"))
        uids = [r["product"]["product_uid"] for r in res["recommendations"]]
        assert "DEMO-P-016" not in uids and "DEMO-P-031" not in uids


class TestTracesAndPolicy:
    def test_medical_referral_mode(self, engine):
        profile = {**PERSONA_P1, "budget_max": 300, "excluded_ingredients": [], "warning_signs": ["sudden_patchy_loss", "severe_itching"]}
        _, res = _run(engine, profile, user_key=unique_user("referral"))
        assert res["trace"]["profile_effective"]["medical_referral"] is True
        assert any("皮肤科" in n for n in res["trace"]["notices"])
        for rec in res["recommendations"]:
            assert set(rec["product"]["efficacy_tags"]) <= {"gentle_cleanse", "scalp_soothing", "hydrating"}
            assert rec["product"]["irritation_risk"] == "low"

    def test_no_allowed_products_returns_empty_without_fabrication(self, engine):
        profile = {
            "hair_type": "straight_fine", "scalp_oiliness": "oily", "care_goals": ["oil_control"],
            "special_conditions": ["none"], "warning_signs": ["none"], "budget_max": 5,
        }
        _, res = _run(engine, profile, user_key=unique_user("empty"))
        assert res["recommendations"] == []
        assert res["data_policy"]["returned_count"] == 0 and res["data_policy"]["allowed_after_hard_filter"] == 0
        assert res["trace"]["hard_filter"]["allowed"] == 0
        assert any("没有符合全部硬性条件" in n for n in res["trace"]["notices"])
        assert res["trace"]["recall"]["skipped_reason"] == "no_allowed_products_after_hard_filter"

    def test_invalid_weight_overrides_rejected(self, engine):
        with pytest.raises(RecoValidationError) as exc:
            _run(engine, PERSONA_P1, options={"weights": {"not_a_dimension": 1.0}})
        assert exc.value.error_key == "RECO_WEIGHTS_INVALID"

    def test_custom_weights_change_trace_and_scores(self, engine):
        _, default_res = _run(engine, PERSONA_P1, user_key=unique_user("w0"))
        _, custom_res = _run(engine, PERSONA_P1, user_key=unique_user("w1"), options={"weights": {"efficacy_match": 0.6, "semantic_relevance": 0.4, "scalp_fit": 0.0, "hair_type_fit": 0.0, "safety_fit": 0.0, "ingredient_pref": 0.0, "price_fit": 0.0, "feedback_affinity": 0.0, "evidence_quality": 0.0}})
        w = custom_res["trace"]["request"]["weights"]
        assert abs(w["efficacy_match"] - 0.6) < 1e-6 and abs(w["semantic_relevance"] - 0.4) < 1e-6
        assert custom_res["trace"]["request"]["weights_meta"]["normalized"] is True
        assert default_res["recommendations"][0]["product"]["product_uid"] == "DEMO-P-001"
        assert custom_res["recommendations"][0]["product"]["product_uid"] == "DEMO-P-001"

    def test_custom_diversity_relaxes_when_requested(self, engine):
        _, res = _run(engine, PERSONA_P3, user_key=unique_user("div2"), options={"limit": 5, "max_per_brand": 2, "max_per_category": 3})
        recs = res["recommendations"]
        assert 3 <= len(recs) <= 5
        brands = [r["product"]["brand_code"] for r in recs]
        assert max(brands.count(b) for b in set(brands)) <= 2
        assert res["trace"]["diversity"]["config"]["max_per_brand"] == 2


class TestCacheAndPersistence:
    def test_cache_miss_then_hit_and_use_cache_false(self, memory_engine):
        user_key = unique_user("cache")
        request, first = _run(memory_engine, PERSONA_P1, user_key=user_key)
        assert first["meta"]["cache"] == "miss"
        second = memory_engine.recommend(request)
        assert second["meta"]["cache"] == "hit"
        assert second["recommendation_id"] == first["recommendation_id"]
        assert second["recommendations"][0]["product"]["product_uid"] == first["recommendations"][0]["product"]["product_uid"]
        third = memory_engine.recommend(RecommendationRequest.model_validate({**request.model_dump(), "options": {**request.model_dump()["options"], "use_cache": False}}))
        assert third["meta"]["cache"] == "miss" and third["recommendation_id"] != first["recommendation_id"]
        stored = memory_engine.list_recommendations(user_key=user_key, limit=10)
        assert len(stored) == 2

    def test_get_recommendation_not_found(self, engine):
        with pytest.raises(RecoNotFoundError) as exc:
            engine.get_recommendation(str(uuid.uuid4()))
        assert exc.value.error_key == "RECO_RECOMMENDATION_NOT_FOUND"
        with pytest.raises(RecoNotFoundError):
            engine.get_recommendation("not-a-uuid")

    def test_status_reports_dataset_and_policy(self, engine, seeded):
        status = engine.status()
        assert status["module"] == "recommendation" and status["engine_version"] == ENGINE_VERSION
        assert status["product_dataset"]["published"] is True
        assert status["product_dataset"]["counts"]["approved"] == 29
        assert status["knowledge_dataset"]["counts"]["documents_total"] == 53
        assert status["embedding"]["provider"] == "local_hash" and status["embedding"]["semantic"] is False
        assert len(status["dimensions"]) == 9
        assert status["data_policy"]["llm_generates_products"] is False
        assert status["data_policy"]["demo_products_have_purchase_url"] is False
        assert "演示" in status["demo_data_notice"]


class TestEmptyDatabaseInvariant:
    def test_no_published_version_raises_instead_of_fabricating(self, test_settings, embedder):
        from app.recommendation.cache import NullCache
        from app.recommendation.db import RecoDatabase

        schema = "reco_empty_" + uuid.uuid4().hex[:8]
        admin = create_engine(TEST_DB_URL)
        with admin.begin() as conn:
            conn.execute(text(f'CREATE SCHEMA "{schema}"'))
        admin.dispose()
        db = RecoDatabase(TEST_DB_URL, connect_args={"options": f"-csearch_path={schema},public"})
        try:
            db.apply_migrations(test_settings.migrations_dir)
            eng = RecommendationEngine(db, test_settings, embedder=embedder, cache=NullCache())
            status = eng.status()
            assert status["product_dataset"]["published"] is False
            with pytest.raises(RecoEngineNotReadyError) as exc:
                _run(eng, PERSONA_P1, user_key="empty-db")
            assert exc.value.error_key == "RECO_ENGINE_NOT_READY"
        finally:
            try:
                with db.engine.begin() as conn:
                    conn.execute(text(f'DROP SCHEMA IF EXISTS "{schema}" CASCADE'))
            finally:
                db.dispose()
