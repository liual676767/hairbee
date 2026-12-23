"""硬性规则过滤测试：成分排除（含俗称别名）、预算、特殊人群、需就医信号、合规门禁。"""
from __future__ import annotations

import copy

from conftest import PERSONA_P1, PERSONA_P2

from app.recommendation.constants import MEDICAL_REFERRAL_NOTICE
from app.recommendation.filters import evaluate_filters, resolve_ingredient_term
from app.recommendation.schemas import RecommendationOptions, UserProfile


def _products(engine):
    version = engine.repo.get_current_version("product")
    return engine.repo.load_products(version["id"], approved_only=True)


def _uid(outcome):
    return {p["product_uid"] for p in outcome.allowed}


def _excluded_map(outcome):
    return {e["product_uid"]: {r["code"] for r in e["reasons"]} for e in outcome.exclusions}


class TestIngredientTermResolution:
    def test_aliases_and_groups(self):
        assert resolve_ingredient_term("硅油")["group"] == "silicone"
        assert resolve_ingredient_term("silicone")["group"] == "silicone"
        assert resolve_ingredient_term("聚二甲基硅氧烷")["group"] == "silicone"
        assert resolve_ingredient_term("硫酸盐")["group"] == "sulfate"
        assert resolve_ingredient_term("SLES")["group"] == "sulfate"
        assert resolve_ingredient_term("香精")["group"] == "fragrance"
        assert resolve_ingredient_term("酒精")["group"] == "alcohol"
        assert resolve_ingredient_term("水杨酸")["group"] == "salicylic_acid"
        assert resolve_ingredient_term("OCT")["group"] == "oct"
        assert resolve_ingredient_term("咖啡因")["group"] == "caffeine"
        unknown = resolve_ingredient_term("某个不存在成分")
        assert unknown["group"] is None and unknown["normalized"] == "某个不存在成分"


class TestPersonaOneFilters:
    def test_silicone_and_budget_strict(self, engine):
        products = _products(engine)
        profile = UserProfile.model_validate(PERSONA_P1)
        outcome = evaluate_filters(products, profile, RecommendationOptions())
        ex_map = _excluded_map(outcome)
        # 硅油排除：含硅油的商品都被排除并给出命中成分
        for p in products:
            if any(i.get("canonical_group") == "silicone" for i in p["ingredients"]):
                assert "INGREDIENT_EXCLUDED" in ex_map[p["product_uid"]], p["product_uid"]
                reason = next(r for r in next(e for e in outcome.exclusions if e["product_uid"] == p["product_uid"])["reasons"] if r["code"] == "INGREDIENT_EXCLUDED")
                assert reason["detail"]["matches"][0]["term"] == "硅油"
                assert any("聚二甲基硅氧烷" in m for m in reason["detail"]["matches"][0]["matched_ingredients"])
        # 预算严格模式：所有允准商品 ≤ 60 元；超预算的被 BUDGET_EXCEEDED 排除
        assert all(p["price_cents"] <= 6000 for p in outcome.allowed)
        assert any("BUDGET_EXCEEDED" in codes for codes in ex_map.values())
        assert ex_map["DEMO-P-022"] == {"BUDGET_EXCEEDED"}  # ¥65 无硅油，仅因预算被排除
        assert "DEMO-P-001" in _uid(outcome) and "DEMO-P-014" in _uid(outcome)
        # 统计一致
        assert outcome.total_approved == len(products) == len(outcome.allowed) + len(outcome.exclusions)
        assert sum(outcome.by_reason.values()) >= len(outcome.exclusions)
        assert outcome.medical_referral is False

    def test_flexible_budget_keeps_over_budget_products(self, engine):
        products = _products(engine)
        profile = UserProfile.model_validate(PERSONA_P1)
        strict = evaluate_filters(products, profile, RecommendationOptions(budget_mode="strict"))
        flexible = evaluate_filters(products, profile, RecommendationOptions(budget_mode="flexible"))
        assert "DEMO-P-022" not in _uid(strict)
        assert "DEMO-P-022" in _uid(flexible)
        assert flexible.budget["mode"] == "flexible"
        flex_ex_map = _excluded_map(flexible)
        assert not any("BUDGET_EXCEEDED" in codes for codes in flex_ex_map.values())
        assert len(flexible.allowed) > len(strict.allowed)


class TestSpecialPopulationFilters:
    def test_pregnancy_conservative_exclusions(self, engine):
        products = _products(engine)
        profile = UserProfile.model_validate({**PERSONA_P1, "budget_max": 300, "excluded_ingredients": [], "special_conditions": ["pregnancy"]})
        outcome = evaluate_filters(products, profile, RecommendationOptions())
        sources = {t["source"] for t in outcome.auto_terms}
        assert "auto_pregnancy_conservative" in sources
        groups = {t["group"] for t in outcome.auto_terms}
        assert {"salicylic_acid", "ketoconazole"} <= groups
        ex_map = _excluded_map(outcome)
        # 含水杨酸的 001 / 003(未发布) / 007 / 024 / 027 被排除
        for uid in ("DEMO-P-001", "DEMO-P-007", "DEMO-P-024", "DEMO-P-027"):
            assert "INGREDIENT_EXCLUDED" in ex_map[uid], uid
        # 标注孕期需咨询医生的 021（精油）被 PREGNANCY_CAUTION 排除
        assert "PREGNANCY_CAUTION" in ex_map["DEMO-P-021"]
        # 不含风险成分与注意事项的温和商品被保留
        assert "DEMO-P-004" in _uid(outcome) and "DEMO-P-018" in _uid(outcome)
        assert any("孕期" in n for n in outcome.notices)

    def test_scalp_injury_excludes_open_wound_products(self, engine):
        products = _products(engine)
        profile = UserProfile.model_validate({**PERSONA_P1, "budget_max": 300, "excluded_ingredients": [], "special_conditions": ["recent_scalp_injury"]})
        outcome = evaluate_filters(products, profile, RecommendationOptions())
        ex_map = _excluded_map(outcome)
        for p in products:
            if "open_wound_avoid" in p["cautions_tags"] or any(i.get("canonical_group") == "salicylic_acid" for i in p["ingredients"]):
                assert "DEMO-P-021" == p["product_uid"] or "SCALP_INJURY_CAUTION" in ex_map.get(p["product_uid"], set()) or "INGREDIENT_EXCLUDED" in ex_map.get(p["product_uid"], set()), p["product_uid"]

    def test_warning_signs_medical_referral_and_gentle_only(self, engine):
        products = _products(engine)
        profile = UserProfile.model_validate({**PERSONA_P1, "budget_max": 300, "excluded_ingredients": [], "warning_signs": ["severe_itching", "sudden_patchy_loss"]})
        outcome = evaluate_filters(products, profile, RecommendationOptions())
        assert outcome.medical_referral is True
        assert MEDICAL_REFERRAL_NOTICE in outcome.notices
        ex_map = _excluded_map(outcome)
        assert "WARNING_SIGNS_GENTLE_ONLY" in ex_map["DEMO-P-007"]  # 去屑+中等刺激
        assert "WARNING_SIGNS_GENTLE_ONLY" in ex_map["DEMO-P-026"]  # 修护型，非温和清洁方向
        gentle_tags = {"gentle_cleanse", "scalp_soothing", "hydrating"}
        assert outcome.allowed, "应保留温和清洁/舒缓类商品"
        for p in outcome.allowed:
            assert set(p["efficacy_tags"]) <= gentle_tags
            assert p["irritation_risk"] == "low"

    def test_under_18_age_restriction(self, engine):
        products = _products(engine)
        minor_adult_product = copy.deepcopy(next(p for p in products if p["product_uid"] == "DEMO-P-006"))
        minor_adult_product.update({"id": "synthetic-adult-only", "product_uid": "SYN-ADULT", "age_min": 18})
        profile = UserProfile.model_validate({"age_range": "under_18", "hair_type": "straight_fine", "scalp_oiliness": "normal", "care_goals": ["gentle_cleanse"], "special_conditions": ["none"], "warning_signs": ["none"], "budget_max": 300})
        outcome = evaluate_filters(products + [minor_adult_product], profile, RecommendationOptions())
        ex_map = _excluded_map(outcome)
        assert "AGE_RESTRICTED" in ex_map["SYN-ADULT"]

    def test_high_sensitivity_excludes_high_irritation_and_high_fragrance(self, engine):
        products = _products(engine)
        base = copy.deepcopy(next(p for p in products if p["product_uid"] == "DEMO-P-022"))
        harsh = copy.deepcopy(base)
        harsh.update({"id": "synthetic-harsh", "product_uid": "SYN-HARSH", "irritation_risk": "high", "fragrance_level": "high", "cautions_tags": []})
        profile = UserProfile.model_validate({**PERSONA_P2, "budget_max": 300, "special_conditions": ["none"], "excluded_ingredients": [], "fragrance_preference": "no_preference"})
        outcome = evaluate_filters(products + [harsh], profile, RecommendationOptions())
        ex_map = _excluded_map(outcome)
        assert {"HIGH_IRRITATION_FOR_SENSITIVE", "HIGH_FRAGRANCE_FOR_SENSITIVE"} <= ex_map["SYN-HARSH"]


class TestOtherHardRules:
    def test_excluded_brands_and_categories(self, engine):
        products = _products(engine)
        profile = UserProfile.model_validate({
            "hair_type": "straight_medium", "scalp_oiliness": "normal", "care_goals": ["oil_control"],
            "special_conditions": ["none"], "warning_signs": ["none"], "budget_max": 300,
            "excluded_brands": ["岚序"], "excluded_categories": ["conditioner"],
        })
        outcome = evaluate_filters(products, profile, RecommendationOptions())
        ex_map = _excluded_map(outcome)
        assert "EXCLUDED_BRAND" in ex_map["DEMO-P-001"] and "EXCLUDED_BRAND" in ex_map["DEMO-P-002"]
        assert "EXCLUDED_CATEGORY" in ex_map["DEMO-P-006"]
        assert all(p["brand_code"] != "lanxu" and p["category"] != "conditioner" for p in outcome.allowed)

    def test_compliance_gate_blocks_unapproved_and_unverified_special(self, engine):
        products = _products(engine)
        pending = copy.deepcopy(products[0])
        pending.update({"id": "synthetic-pending", "product_uid": "SYN-PENDING", "review_status": "pending"})
        special = copy.deepcopy(products[0])
        special.update({"id": "synthetic-special", "product_uid": "SYN-SPECIAL", "claim_type": "special", "registration_status": "demo_placeholder"})
        profile = UserProfile.model_validate(PERSONA_P1)
        outcome = evaluate_filters(products + [pending, special], profile, RecommendationOptions())
        ex_map = _excluded_map(outcome)
        assert "NOT_APPROVED" in ex_map["SYN-PENDING"]
        assert "SPECIAL_CLAIM_UNVERIFIED" in ex_map["SYN-SPECIAL"]

    def test_impossible_constraints_yield_empty_allowed(self, engine):
        products = _products(engine)
        profile = UserProfile.model_validate({
            "hair_type": "straight_fine", "scalp_oiliness": "oily", "care_goals": ["oil_control"],
            "special_conditions": ["none"], "warning_signs": ["none"], "budget_max": 10,
        })
        outcome = evaluate_filters(products, profile, RecommendationOptions())
        assert outcome.allowed == [] and len(outcome.exclusions) == len(products)
        assert "BUDGET_EXCEEDED" in outcome.by_reason
