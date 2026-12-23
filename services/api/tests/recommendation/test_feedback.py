"""用户反馈与反馈亲和度测试。"""
from __future__ import annotations

import pytest
from pydantic import ValidationError

from conftest import PERSONA_P2, unique_user

from app.recommendation.errors import RecoNotFoundError
from app.recommendation.feedback import action_weight, build_affinity, score_product_affinity
from app.recommendation.schemas import FeedbackCreate, RecommendationRequest


class TestAffinityMath:
    def test_action_weights_and_rating_adjustment(self):
        assert action_weight("like") == 1.0
        assert action_weight("would_repurchase") == 1.5
        assert action_weight("irritation") == -1.5
        assert action_weight("neutral") == 0.0
        assert action_weight("like", rating=5) > action_weight("like", rating=3)
        assert action_weight("dislike", rating=1) < action_weight("dislike", rating=3)

    def test_build_affinity_aggregates_features(self):
        history = [
            {"action": "like", "rating": 4, "brand_code": "lanxu", "category": "shampoo", "efficacy_tags": ["oil_control"], "ingredient_groups": ["zinc_pca"]},
            {"action": "irritation", "rating": None, "brand_code": "nanzhi", "category": "shampoo", "efficacy_tags": ["gentle_cleanse"], "ingredient_groups": ["fragrance"]},
            {"action": "neutral", "rating": None, "brand_code": "xxx", "category": "shampoo", "efficacy_tags": [], "ingredient_groups": []},
        ]
        aff = build_affinity(history)
        assert aff["has_history"] is True and aff["feedback_count"] == 2
        assert aff["features"]["brand:lanxu"] > 0 and aff["features"]["brand:nanzhi"] < 0
        assert aff["features"]["efficacy:oil_control"] > 0 and aff["features"]["ingredient:fragrance"] < 0
        assert build_affinity([])["has_history"] is False

    def test_score_product_affinity_neutral_and_directional(self):
        product = {
            "brand": "岚序（虚构演示品牌）", "brand_code": "lanxu", "category": "shampoo",
            "efficacy_tags": ["oil_control", "volume"],
            "ingredients": [{"canonical_group": "zinc_pca"}, {"canonical_group": "salicylic_acid"}, {"canonical_group": None}],
        }
        score, reasons, ev = score_product_affinity(product, {"has_history": False, "feedback_count": 0, "features": {}})
        assert score == 0.5 and "中性值 0.5" in reasons[0] and ev["has_history"] is False

        pos = build_affinity([{"action": "like", "rating": 5, "brand_code": "lanxu", "category": "shampoo", "efficacy_tags": ["oil_control"], "ingredient_groups": ["zinc_pca"]}])
        s_pos, r_pos, ev_pos = score_product_affinity(product, pos)
        assert s_pos > 0.5 and any("岚序" in r for r in r_pos)
        assert ev_pos["brand_raw"] > 0

        neg = build_affinity([{"action": "irritation", "brand_code": "lanxu", "category": "shampoo", "efficacy_tags": ["oil_control"], "ingredient_groups": ["zinc_pca"]}])
        s_neg, _, _ = score_product_affinity(product, neg)
        assert s_neg < 0.5


class TestFeedbackRecording:
    def test_record_list_stats_and_recommendation_link(self, engine):
        user_key = unique_user("fb")
        req = RecommendationRequest.model_validate({"user_key": user_key, "profile": PERSONA_P2, "options": {"limit": 3}})
        res = engine.recommend(req)
        top = res["recommendations"][0]["product"]
        assert top["is_demo"] is True

        created = engine.record_feedback(FeedbackCreate.model_validate({
            "recommendation_id": res["recommendation_id"], "user_key": user_key, "product_uid": top["product_uid"],
            "action": "like", "rating": 5, "reason_tags": ["洗后不刺激", "头皮舒缓"], "comment": "敏感头皮用着舒服",
        }))
        assert created["product_uid"] == top["product_uid"] and created["action_label"] == "喜欢"
        assert created["in_recommendation"] is True and created["recommendation_id"] == res["recommendation_id"]
        assert created["rating"] == 5 and created["reason_tags"] == ["洗后不刺激", "头皮舒缓"]

        listed = engine.list_feedback(user_key=user_key)
        assert len(listed) == 1 and listed[0]["id"] == created["id"] and listed[0]["product_name"] == top["name"]
        stats = engine.feedback_stats(user_key)
        assert stats == {"user_key": user_key, "by_action": {"like": 1}, "total": 1}

        # user_key 缺省时继承推荐记录的用户
        second = engine.record_feedback(FeedbackCreate.model_validate({"recommendation_id": res["recommendation_id"], "product_uid": top["product_uid"], "action": "would_repurchase", "rating": 5}))
        assert second["user_key"] == user_key
        assert engine.feedback_stats(user_key)["total"] == 2

    def test_feedback_validation_and_unknown_targets(self, engine):
        with pytest.raises(ValidationError):
            FeedbackCreate.model_validate({"user_key": "u", "product_uid": "DEMO-P-001", "action": "amazing"})
        with pytest.raises(ValidationError):
            FeedbackCreate.model_validate({"user_key": "u", "product_uid": "DEMO-P-001", "action": "like", "rating": 9})
        with pytest.raises(ValidationError):
            FeedbackCreate.model_validate({"user_key": "u", "action": "like"})
        with pytest.raises(RecoNotFoundError) as exc:
            engine.record_feedback(FeedbackCreate.model_validate({"user_key": "u", "product_uid": "DEMO-P-999", "action": "like"}))
        assert exc.value.error_key == "RECO_PRODUCT_NOT_FOUND"
        with pytest.raises(RecoNotFoundError) as exc2:
            engine.record_feedback(FeedbackCreate.model_validate({"user_key": "u", "product_uid": "DEMO-P-001", "action": "like", "recommendation_id": "11111111-1111-1111-1111-111111111111"}))
        assert exc2.value.error_key == "RECO_RECOMMENDATION_NOT_FOUND"

    def test_feedback_changes_next_recommendation_affinity(self, engine):
        fresh = unique_user("fb-fresh")
        pos_user = unique_user("fb-pos")
        # 正反馈用户：对 青屿 品牌商品给出正向反馈
        engine.record_feedback(FeedbackCreate.model_validate({"user_key": pos_user, "product_uid": "DEMO-P-004", "action": "like", "rating": 5}))
        _, res_fresh = _recommend(engine, PERSONA_P2, fresh)
        _, res_pos = _recommend(engine, PERSONA_P2, pos_user)
        assert res_fresh["trace"]["profile_effective"]["feedback_history_count"] == 0
        assert res_pos["trace"]["profile_effective"]["feedback_history_count"] == 1

        def affinity_of(res, uid):
            for rec in res["recommendations"]:
                if rec["product"]["product_uid"] == uid:
                    return next(d for d in rec["dimension_scores"] if d["key"] == "feedback_affinity")
            return None

        pos_dim = affinity_of(res_pos, "DEMO-P-004")
        if pos_dim is None:
            # 若多样性/排序未将 004 排进前三，直接从 trace 候选中核对
            cand = next(c for c in res_pos["trace"]["scoring"]["candidates"] if c["product_uid"] == "DEMO-P-004")
            pos_val = next(d for d in cand["dimension_scores"] if d["key"] == "feedback_affinity")
            assert pos_val["score"] > 0.5
        else:
            assert pos_dim["score"] > 0.5
            assert pos_dim["evidence"]["has_history"] is True
            assert pos_dim["evidence"]["brand_raw"] > 0
        # 对照：无历史用户该维度为中性 0.5
        if affinity_of(res_fresh, "DEMO-P-004") is not None:
            assert affinity_of(res_fresh, "DEMO-P-004")["score"] == 0.5
        else:
            cand = next(c for c in res_fresh["trace"]["scoring"]["candidates"] if c["product_uid"] == "DEMO-P-004")
            assert next(d for d in cand["dimension_scores"] if d["key"] == "feedback_affinity")["score"] == 0.5


def _recommend(engine, persona, user_key):
    request = RecommendationRequest.model_validate({"user_key": user_key, "profile": persona, "options": {"limit": 3}})
    return request, engine.recommend(request)
