"""多维加权排序单元测试：权重归一化、9 维度评分范围与可解释依据、各维度行为。"""
from __future__ import annotations

import pytest

from conftest import PERSONA_P1

from app.recommendation.errors import RecoValidationError
from app.recommendation.feedback import build_affinity
from app.recommendation.recall import RecallCandidate
from app.recommendation.schemas import RecommendationOptions, UserProfile
from app.recommendation.scoring import (
    DEFAULT_WEIGHTS,
    DIMENSION_KEYS,
    build_profile_context,
    normalize_weights,
    score_product,
)


def _products(engine):
    version = engine.repo.get_current_version("product")
    return {p["product_uid"]: p for p in engine.repo.load_products(version["id"], approved_only=True)}


def _ctx(weights=None, affinity=None, recall_meta=None, profile_overrides=None, options=None):
    profile = UserProfile.model_validate({**PERSONA_P1, **(profile_overrides or {})})
    w = weights or DEFAULT_WEIGHTS
    return build_profile_context(
        profile,
        options or RecommendationOptions(),
        w,
        affinity=affinity or {"has_history": False, "feedback_count": 0, "features": {}},
        recall_meta=recall_meta or {"vector": {"provider": "local_hash", "status": "ok"}, "lexical": {"status": "ok"}},
    )


class TestWeights:
    def test_default_weights_sum_to_one(self):
        assert abs(sum(DEFAULT_WEIGHTS.values()) - 1.0) < 1e-9
        assert set(DEFAULT_WEIGHTS) == set(DIMENSION_KEYS) and len(DIMENSION_KEYS) == 9

    def test_overrides_are_normalized(self):
        weights, meta = normalize_weights({"efficacy_match": 0.52, "scalp_fit": 0.36})
        assert abs(sum(weights.values()) - 1.0) < 1e-9
        assert weights["efficacy_match"] > DEFAULT_WEIGHTS["efficacy_match"] + 0.05
        assert weights["scalp_fit"] > DEFAULT_WEIGHTS["scalp_fit"] + 0.05
        assert meta["normalized"] is True and meta["requested_overrides"]["efficacy_match"] == 0.52
        assert meta["defaults"]["evidence_quality"] == 0.05

    def test_invalid_overrides_rejected(self):
        for bad in ({"unknown_dim": 0.5}, {"efficacy_match": -0.1}, {"efficacy_match": "abc"}, {"efficacy_match": True}):
            with pytest.raises(RecoValidationError) as exc:
                normalize_weights(bad)  # type: ignore[arg-type]
            assert exc.value.error_key == "RECO_WEIGHTS_INVALID"
        with pytest.raises(RecoValidationError):
            normalize_weights({k: 0.0 for k in DIMENSION_KEYS})


class TestScoreProduct:
    def test_nine_dimensions_range_weights_and_formula(self, engine):
        products = _products(engine)
        cand = RecallCandidate(product_id=products["DEMO-P-001"]["id"], vector_rank=1, vector_score=0.42, lexical_rank=1, lexical_score=1.0, keyword_hits=8, rrf_score=2 / 61, rrf_norm=0.93, sources=["lexical", "vector"])
        ctx = _ctx()
        result = score_product(products["DEMO-P-001"], ctx, cand)
        dims = result["dimensions"]
        assert [d.key for d in dims] == list(DIMENSION_KEYS)
        assert all(0.0 <= d.score <= 1.0 for d in dims)
        assert abs(sum(d.weight for d in dims) - 1.0) < 1e-9
        recomputed = round(sum(d.score * d.weight for d in dims), 4)
        assert result["final_score"] == recomputed
        for d in dims:
            assert d.reasons and isinstance(d.reasons[0], str)
            assert isinstance(d.evidence, dict)
            assert abs(d.weighted_score - round(d.score * d.weight, 6)) < 1e-9

    def test_deterministic(self, engine):
        products = _products(engine)
        ctx = _ctx()
        a = score_product(products["DEMO-P-014"], ctx, None)
        b = score_product(products["DEMO-P-014"], ctx, None)
        assert a["final_score"] == b["final_score"]
        assert [(d.key, d.score) for d in a["dimensions"]] == [(d.key, d.score) for d in b["dimensions"]]

    def test_efficacy_dimension_discriminates(self, engine):
        products = _products(engine)
        ctx = _ctx()  # P1: oil_control + volume
        good = {d.key: d for d in score_product(products["DEMO-P-001"], ctx, None)["dimensions"]}
        weak = {d.key: d for d in score_product(products["DEMO-P-013"], ctx, None)["dimensions"]}
        assert good["efficacy_match"].score == 1.0
        assert weak["efficacy_match"].score < 0.5
        assert "控油" in good["efficacy_match"].reasons[0] and "蓬松丰盈" in good["efficacy_match"].reasons[0]
        assert any("未覆盖" in r for r in weak["efficacy_match"].reasons)

    def test_scalp_and_hair_type_fit(self, engine):
        products = _products(engine)
        ctx = _ctx()
        p1 = {d.key: d for d in score_product(products["DEMO-P-001"], ctx, None)["dimensions"]}
        # DEMO-P-025 目标头皮为 normal/dry，不含 oily → 头皮适配明显低于 001（001 含 oily）
        p25 = {d.key: d for d in score_product(products["DEMO-P-025"], ctx, None)["dimensions"]}
        assert p1["scalp_fit"].score > p25["scalp_fit"].score
        assert p25["scalp_fit"].evidence["components"]["scalp_type"] < 0.5
        assert p1["hair_type_fit"].evidence["hair_type_component"] == 1.0
        assert p1["hair_type_fit"].score > 0.9
        # 染烫受损画像在修护产品上发质适配更高
        ctx_chem = _ctx(profile_overrides={"hair_type": "wavy", "chemical_treatment": ["bleach", "dye"], "care_goals": ["repair_damage"]})
        repair = {d.key: d for d in score_product(products["DEMO-P-010"], ctx_chem, None)["dimensions"]}
        plain = {d.key: d for d in score_product(products["DEMO-P-014"], ctx_chem, None)["dimensions"]}
        assert repair["hair_type_fit"].score > plain["hair_type_fit"].score

    def test_safety_fit_sensitivity_and_fragrance(self, engine):
        products = _products(engine)
        ctx_sens = _ctx(profile_overrides={"scalp_sensitivity": "high", "fragrance_preference": "fragrance_free"})
        gentle = {d.key: d for d in score_product(products["DEMO-P-004"], ctx_sens, None)["dimensions"]}
        fragranced = {d.key: d for d in score_product(products["DEMO-P-029"], ctx_sens, None)["dimensions"]}
        assert gentle["safety_fit"].score > fragranced["safety_fit"].score
        assert fragranced["safety_fit"].evidence["fragrance_component"] == 0.15
        assert gentle["safety_fit"].evidence["fragrance_component"] == 1.0

    def test_price_fit_strict_flexible_and_no_budget(self, engine):
        products = _products(engine)
        p22 = products["DEMO-P-022"]  # ¥65
        in_budget = {d.key: d for d in score_product(products["DEMO-P-001"], _ctx(), None)["dimensions"]}
        assert in_budget["price_fit"].score == 1.0 and "在预算上限 ¥60.00 以内" in in_budget["price_fit"].reasons[0]
        strict = {d.key: d for d in score_product(p22, _ctx(), None)["dimensions"]}
        assert 0.0 < strict["price_fit"].score < 1.0 and "超出预算上限" in strict["price_fit"].reasons[0]
        assert "严格模式" in strict["price_fit"].reasons[0]
        flex_profile = UserProfile.model_validate(PERSONA_P1)
        flex_ctx = build_profile_context(flex_profile, RecommendationOptions(budget_mode="flexible"), DEFAULT_WEIGHTS)
        flex = {d.key: d for d in score_product(p22, flex_ctx, None)["dimensions"]}
        assert flex["price_fit"].score == strict["price_fit"].score
        assert "弹性模式" in flex["price_fit"].reasons[0]
        nobudget_ctx = _ctx(profile_overrides={"budget_max": None})
        nob = {d.key: d for d in score_product(p22, nobudget_ctx, None)["dimensions"]}
        assert nob["price_fit"].score == 0.6

    def test_ingredient_pref(self, engine):
        products = _products(engine)
        ctx = _ctx(profile_overrides={"preferred_ingredients": ["水杨酸"], "free_from_preferences": ["silicone"]})
        with_pref = {d.key: d for d in score_product(products["DEMO-P-001"], ctx, None)["dimensions"]}
        without = {d.key: d for d in score_product(products["DEMO-P-014"], ctx, None)["dimensions"]}
        assert with_pref["ingredient_pref"].score > without["ingredient_pref"].score
        assert any("水杨酸" in r for r in with_pref["ingredient_pref"].reasons)
        assert with_pref["ingredient_pref"].evidence["matched_preferred_terms"] == ["水杨酸"]

    def test_feedback_affinity_neutral_and_personalized(self, engine):
        products = _products(engine)
        neutral = {d.key: d for d in score_product(products["DEMO-P-001"], _ctx(), None)["dimensions"]}
        assert neutral["feedback_affinity"].score == 0.5
        affinity = build_affinity([
            {"action": "like", "rating": 5, "brand_code": "lanxu", "category": "shampoo", "efficacy_tags": ["oil_control", "volume"], "ingredient_groups": ["salicylic_acid"], "product_uid": "DEMO-P-001"}
        ])
        ctx = _ctx(affinity=affinity)
        for_001 = {d.key: d for d in score_product(products["DEMO-P-001"], ctx, None)["dimensions"]}
        for_018 = {d.key: d for d in score_product(products["DEMO-P-018"], ctx, None)["dimensions"]}
        assert for_001["feedback_affinity"].score > 0.5
        assert for_001["feedback_affinity"].score > for_018["feedback_affinity"].score
        assert any("岚序" in r for r in for_001["feedback_affinity"].reasons)

    def test_semantic_relevance_uses_recall_evidence(self, engine):
        products = _products(engine)
        cand = RecallCandidate(product_id=products["DEMO-P-001"]["id"], vector_rank=2, vector_score=0.31, lexical_rank=1, lexical_score=1.0, keyword_hits=10, rrf_score=1 / 61 + 1 / 62, rrf_norm=0.8, sources=["lexical", "vector"])
        dims = {d.key: d for d in score_product(products["DEMO-P-001"], _ctx(), cand)["dimensions"]}
        assert dims["semantic_relevance"].score == 0.8
        assert any("同时被向量召回" in r for r in dims["semantic_relevance"].reasons)
        assert any("本地哈希向量" in r for r in dims["semantic_relevance"].reasons)
        # 无候选 → 0 分；未配置真实向量但 local_hash 不出现“降级”以外的误导
        no_cand = {d.key: d for d in score_product(products["DEMO-P-001"], _ctx(), None)["dimensions"]}
        assert no_cand["semantic_relevance"].score == 0.0

    def test_evidence_quality_penalizes_incomplete(self, engine):
        products = _products(engine)
        good = {d.key: d for d in score_product(products["DEMO-P-001"], _ctx(), None)["dimensions"]}
        incomplete = {**products["DEMO-P-001"], "usage": "", "cautions": "", "claim_text": "", "description": "短"}
        bad = {d.key: d for d in score_product(incomplete, _ctx(), None)["dimensions"]}
        assert good["evidence_quality"].score == 1.0
        assert bad["evidence_quality"].score < 0.7
        assert "缺少使用方法" in " ".join(bad["evidence_quality"].reasons)
