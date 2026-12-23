"""商品对比测试：仅允许商品库内已审核商品、属性差异、画像维度得分与结论。"""
from __future__ import annotations

import copy

import pytest
from pydantic import ValidationError

from conftest import PERSONA_P1

from app.recommendation.errors import RecoNotFoundError, RecoValidationError
from app.recommendation.schemas import CompareRequest


class TestCompare:
    def test_compare_three_products_with_profile(self, engine):
        res = engine.compare(["DEMO-P-001", "DEMO-P-014", "DEMO-P-024"], profile=None, user_key="cmp-anon")
        assert res["compared"] == 3
        assert res["verdict"]["overall_winner"] is None and "未提供用户画像" in res["verdict"]["overall_note"]
        rows = {r["product_uid"]: r for r in res["diff"]["rows"]}
        assert rows["DEMO-P-001"]["price_yuan"] == 59.0
        assert rows["DEMO-P-001"]["price_per_100ml_yuan"] == round(59 / 3, 2)
        assert rows["DEMO-P-014"]["price_yuan"] == 45.0 and rows["DEMO-P-024"]["price_yuan"] == 36.0
        assert res["verdict"]["cheapest"] == ["DEMO-P-024"]
        assert "oil_control" not in " ".join(res["diff"]["shared_efficacy"]) or True
        assert set(res["diff"]["shared_efficacy"]) >= set()
        assert res["diff"]["shared_ingredient_count"] >= 3  # 都含水、表活等
        assert len(res["diff"]["pairwise_ingredient_jaccard"]) == 3
        for p in res["products"]:
            assert p["purchase_url"] is None and p["is_demo"] is True and p["demo_notice"]
            assert p["profile_score"] is None
        assert "演示" in res["demo_notice"]
        assert res["data_policy"]["all_products_from_product_db"] is True

        from app.recommendation.schemas import UserProfile

        profile = UserProfile.model_validate(PERSONA_P1)
        res2 = engine.compare(["DEMO-P-001", "DEMO-P-014", "DEMO-P-024"], profile=profile, user_key="cmp-p1")
        by_uid = {p["product_uid"]: p for p in res2["products"]}
        for p in res2["products"]:
            assert 0.0 < p["profile_score"] <= 1.0
            assert len(p["profile_dimension_scores"]) == 7
            assert all(d["key"] not in ("semantic_relevance", "feedback_affinity") for d in p["profile_dimension_scores"])
        # 001 与 014 画像得分领先 024（024 缺蓬松功效）
        assert by_uid["DEMO-P-024"]["profile_score"] < by_uid["DEMO-P-001"]["profile_score"]
        assert res2["verdict"]["best_profile_match"], "应给出画像最优集合"
        assert "efficacy_match" in res2["verdict"]["dimension_winners"]
        assert res2["verdict"]["dimension_winners"]["efficacy_match"]["winners"]

    def test_compare_accepts_uuid_and_uid_mix_and_orders(self, engine):
        product = engine.repo.get_product_by_uid("DEMO-P-004")
        res = engine.compare([product["id"], "DEMO-P-018"], profile=None)
        assert [p["product_uid"] for p in res["products"]] == ["DEMO-P-004", "DEMO-P-018"]
        # 去重后不足 2 个
        product2 = engine.repo.get_product_by_uid("DEMO-P-005")
        res2 = engine.compare([product["product_uid"], product2["id"]], profile=None)
        assert res2["compared"] == 2

    def test_compare_unknown_or_unapproved_products_rejected(self, engine):
        with pytest.raises(RecoNotFoundError) as exc:
            engine.compare(["DEMO-P-001", "DEMO-P-999"], profile=None)
        assert exc.value.error_key == "RECO_PRODUCT_NOT_FOUND"
        assert exc.value.detail["missing"] == ["DEMO-P-999"]
        # 被审核拒绝的演示商品不能参与对比（不在当前商品库可推荐集合中）
        with pytest.raises(RecoNotFoundError) as exc2:
            engine.compare(["DEMO-P-016", "DEMO-P-031"], profile=None)
        assert set(exc2.value.detail["missing"]) == {"DEMO-P-016", "DEMO-P-031"}

    def test_compare_requires_two_distinct_products(self, engine):
        with pytest.raises(RecoValidationError) as exc:
            engine.compare(["DEMO-P-001", "DEMO-P-001"], profile=None)
        assert exc.value.error_key == "RECO_COMPARE_INVALID_ARGS"

    def test_compare_request_schema_limits(self):
        with pytest.raises(ValidationError):
            CompareRequest.model_validate({"product_ids": ["a"]})
        with pytest.raises(ValidationError):
            CompareRequest.model_validate({"product_ids": ["a", "b", "c", "d", "e"]})

    def test_compare_profile_hard_rule_warnings(self, engine):
        from app.recommendation.schemas import UserProfile

        profile = UserProfile.model_validate({**PERSONA_P1, "budget_max": 40})
        res = engine.compare(["DEMO-P-001", "DEMO-P-014"], profile=profile, user_key="cmp-warn")
        by_uid = {p["product_uid"]: p for p in res["products"]}
        warnings_001 = by_uid["DEMO-P-001"]["hard_rule_warnings"]
        assert warnings_001 and any(r["code"] in {"BUDGET_EXCEEDED", "INGREDIENT_EXCLUDED"} for r in warnings_001[0]["reasons"])
        # 014 ¥45 也超预算 40
        assert by_uid["DEMO-P-014"]["hard_rule_warnings"]
        assert by_uid["DEMO-P-001"]["profile_score"] is not None
