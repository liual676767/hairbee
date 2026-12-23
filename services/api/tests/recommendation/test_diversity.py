"""多样性控制单元测试：品牌上限、品类上限、成分相似度抑制、候选不足时的放宽与审计。"""
from __future__ import annotations

from conftest import PERSONA_P3, unique_user

from app.recommendation.diversity import DiversityConfig, apply_diversity, ingredient_signature
from app.recommendation.schemas import RecommendationRequest


def _item(uid: str, brand: str, category: str, score: float, ingredients: list[tuple[str, str | None]]):
    product = {
        "id": uid,
        "product_uid": uid,
        "name": f"{brand}-{uid}",
        "brand": f"{brand}品牌",
        "brand_code": brand.lower(),
        "category": category,
        "ingredients": [{"inci_name": n, "canonical_group": g, "display_name": n} for n, g in ingredients],
    }
    return {"product": product, "final_score": score}


BASIC_A = [("水", None), ("椰油酰谷氨酸钠", "amino_acid_surfactant"), ("泛醇", "panthenol")]
BASIC_B = [("水", None), ("月桂酰肌氨酸钠", "amino_acid_surfactant"), ("水解角蛋白", "hydrolyzed_protein")]
BASIC_C = [("水", None), ("茶提取物", "tea_extract"), ("锌PCA", "zinc_pca")]


class TestDiversityController:
    def test_brand_and_category_caps(self):
        ranked = [
            _item("A1", "A", "shampoo", 0.95, BASIC_A),
            _item("A2", "A", "conditioner", 0.93, BASIC_C),
            _item("B1", "B", "shampoo", 0.92, BASIC_B),
            _item("B2", "B", "conditioner", 0.90, BASIC_A[:2] + [("烟酰胺", "niacinamide")]),
            _item("C1", "C", "scalp_serum", 0.88, BASIC_C),
            _item("D1", "D", "hair_mask", 0.85, BASIC_B),
        ]
        cfg = DiversityConfig(max_per_brand=1, max_per_category=2, similarity_threshold=0.85)
        selected, report = apply_diversity(ranked, 3, cfg)
        uids = [it["product"]["product_uid"] for it in selected]
        assert uids == ["A1", "B1", "C1"]
        assert [it["rank_after_diversity"] for it in selected] == [1, 2, 3]
        skipped = {s["product_uid"]: s["reason"] for s in report["skipped"]}
        assert skipped["A2"] == "BRAND_CAP" and skipped["B2"] == "BRAND_CAP"
        assert skipped["D1"] == "NOT_SELECTED"
        assert report["brands_selected"] == ["A品牌", "B品牌", "C品牌"]
        assert report["categories_selected"] == {"scalp_serum": 1, "shampoo": 2}
        assert report["relaxed"] == []
        assert report["config"]["max_per_brand"] == 1 and report["config"]["similarity_metric"].startswith("成分集合 Jaccard")

    def test_category_cap_triggers_skip(self):
        ranked = [
            _item("A1", "A", "shampoo", 0.95, BASIC_A),
            _item("B1", "B", "shampoo", 0.94, BASIC_B),
            _item("C1", "C", "shampoo", 0.93, BASIC_C),
            _item("D1", "D", "conditioner", 0.80, BASIC_A[:2]),
        ]
        selected, report = apply_diversity(ranked, 3, DiversityConfig(max_per_brand=1, max_per_category=2))
        assert [it["product"]["product_uid"] for it in selected] == ["A1", "B1", "D1"]
        assert {s["product_uid"]: s["reason"] for s in report["skipped"]}["C1"] == "CATEGORY_CAP"

    def test_similarity_suppression(self):
        same = [("水", None), ("椰油酰谷氨酸钠", "amino_acid_surfactant"), ("泛醇", "panthenol"), ("水解小麦蛋白", "hydrolyzed_protein")]
        ranked = [
            _item("A1", "A", "shampoo", 0.95, same),
            _item("B1", "B", "shampoo", 0.94, same),  # 与 A1 成分完全相同
            _item("C1", "C", "shampoo", 0.90, BASIC_C),
        ]
        selected, report = apply_diversity(ranked, 2, DiversityConfig(max_per_brand=1, max_per_category=3, similarity_threshold=0.85))
        assert [it["product"]["product_uid"] for it in selected] == ["A1", "C1"]
        assert {s["product_uid"]: s["reason"] for s in report["skipped"]}["B1"] == "SIMILAR"
        # 成分集合 Jaccard 计算
        assert ingredient_signature(ranked[0]["product"]) == {"inci:水", "inci:椰油酰谷氨酸钠", "group:amino_acid_surfactant", "inci:泛醇", "group:panthenol", "inci:水解小麦蛋白", "group:hydrolyzed_protein"}

    def test_relax_brand_cap_when_candidates_scarce(self):
        ranked = [
            _item("A1", "A", "shampoo", 0.95, BASIC_A),
            _item("A2", "A", "scalp_serum", 0.90, BASIC_B),
            _item("A3", "A", "hair_mask", 0.85, BASIC_C),
        ]
        selected, report = apply_diversity(ranked, 3, DiversityConfig(max_per_brand=1, max_per_category=2, relax_brand_by=1))
        # 第 2 轮把品牌上限放宽到 2：A2 入选；A3 仍超出品牌上限（第 3 轮不放宽品牌），保持跳过并如实记录
        assert [it["product"]["product_uid"] for it in selected] == ["A1", "A2"]
        relaxed = [r for r in report["relaxed"]]
        assert any(r["product_uid"] == "A2" and r["reason"] == "BRAND_OR_CATEGORY_CAP_RELAXED" for r in relaxed)
        assert {s["product_uid"]: s["reason"] for s in report["skipped"]}["A3"] == "BRAND_CAP"

    def test_limit_exceeds_candidates(self):
        ranked = [_item("A1", "A", "shampoo", 0.9, BASIC_A), _item("A2", "A", "shampoo", 0.8, BASIC_B)]
        selected, report = apply_diversity(ranked, 5, DiversityConfig(max_per_brand=1, max_per_category=2, relax_brand_by=1))
        assert len(selected) == 2 and report["target"] == 2

    def test_empty_input(self):
        selected, report = apply_diversity([], 3, DiversityConfig())
        assert selected == [] and report["target"] == 0 and report["selected"] == []


class TestDiversityIntegration:
    def test_engine_enforces_one_product_per_brand(self, engine):
        req = RecommendationRequest.model_validate({"user_key": unique_user("div"), "profile": PERSONA_P3, "options": {"limit": 4}})
        res = engine.recommend(req)
        recs = res["recommendations"]
        assert len(recs) >= 2
        brands = [r["product"]["brand_code"] for r in recs]
        assert len(brands) == len(set(brands)), brands
        div = res["trace"]["diversity"]
        assert div["config"]["max_per_brand"] == 1
        assert all(s["reason"] in {"BRAND_CAP", "CATEGORY_CAP", "SIMILAR", "NOT_SELECTED"} for s in div["skipped"])
        assert [s["rank_after_diversity"] for s in div["selected"]] == list(range(1, len(recs) + 1))
