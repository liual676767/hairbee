"""商品多样性控制：品牌上限 + 品类上限 + 成分相似度抑制（MMR 思想的贪心实现）。

在加权排序之后执行，只做“重排与跳过”，不改变任何商品的维度得分；
所有跳过/放宽动作写入 diversity trace，保证结果可审计。
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from .utils import jaccard


@dataclass(frozen=True)
class DiversityConfig:
    max_per_brand: int = 1
    max_per_category: int = 2
    similarity_threshold: float = 0.85
    relax_brand_by: int = 1

    def to_dict(self) -> dict[str, Any]:
        return {
            "max_per_brand": self.max_per_brand,
            "max_per_category": self.max_per_category,
            "similarity_threshold": self.similarity_threshold,
            "relax_brand_by": self.relax_brand_by,
            "similarity_metric": "成分集合 Jaccard（INCI 小写名 + 规范成分组）",
        }


def ingredient_signature(product: dict[str, Any]) -> set[str]:
    sig: set[str] = set()
    for ing in product.get("ingredients") or []:
        sig.add("inci:" + ing["inci_name"].lower())
        if ing.get("canonical_group"):
            sig.add("group:" + ing["canonical_group"])
    return sig


def _max_similarity(sig: set[str], selected_sigs: list[set[str]]) -> tuple[float, int | None]:
    best, best_idx = 0.0, None
    for idx, other in enumerate(selected_sigs):
        sim = jaccard(sig, other)
        if sim > best:
            best, best_idx = sim, idx
    return best, best_idx


def apply_diversity(
    ranked: list[dict[str, Any]], limit: int, config: DiversityConfig
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """ranked: score_product 结果列表（已按 final_score 降序）。返回 (selected, report)。"""
    target = min(limit, len(ranked))
    selected: list[dict[str, Any]] = []
    selected_sigs: list[set[str]] = []
    brand_count: dict[str, int] = {}
    category_count: dict[str, int] = {}
    selected_ids: set[str] = set()
    first_skip: dict[str, dict[str, Any]] = {}
    relaxed: list[dict[str, Any]] = []

    def try_add(item: dict[str, Any], *, allow_brand: int, allow_category: bool, allow_similar: bool) -> bool:
        product = item["product"]
        uid = product["product_uid"]
        if uid in selected_ids:
            return False
        brand = product["brand_code"]
        category = product["category"]
        if brand_count.get(brand, 0) >= allow_brand:
            first_skip.setdefault(uid, {"reason": "BRAND_CAP", "detail": f"品牌 {product['brand']} 已达上限（最多 {config.max_per_brand} 款）"})
            return False
        if allow_category and category_count.get(category, 0) >= config.max_per_category:
            first_skip.setdefault(uid, {"reason": "CATEGORY_CAP", "detail": f"品类 {category} 已达上限（最多 {config.max_per_category} 款）"})
            return False
        sig = ingredient_signature(product)
        sim, sim_idx = _max_similarity(sig, selected_sigs)
        if not allow_similar and selected_sigs and sim > config.similarity_threshold:
            first_skip.setdefault(
                uid,
                {
                    "reason": "SIMILAR",
                    "detail": f"与已选商品成分相似度 {sim:.2f} 超过阈值 {config.similarity_threshold:.2f}",
                },
            )
            return False
        selected.append(item)
        selected_sigs.append(sig)
        selected_ids.add(uid)
        brand_count[brand] = brand_count.get(brand, 0) + 1
        category_count[category] = category_count.get(category, 0) + 1
        return True

    # Pass 1：全部约束生效
    for item in ranked:
        if len(selected) >= target:
            break
        try_add(item, allow_brand=config.max_per_brand, allow_category=True, allow_similar=False)

    # Pass 2：数量不足时先放宽品牌上限（+relax_brand_by）与品类上限，仍保持成分相似度约束
    if len(selected) < target:
        for item in ranked:
            if len(selected) >= target:
                break
            uid = item["product"]["product_uid"]
            if uid in selected_ids:
                continue
            before = len(selected)
            if try_add(item, allow_brand=config.max_per_brand + config.relax_brand_by, allow_category=False, allow_similar=False):
                relaxed.append(
                    {
                        "product_uid": uid,
                        "brand": item["product"]["brand"],
                        "reason": "BRAND_OR_CATEGORY_CAP_RELAXED",
                        "detail": f"候选不足，品牌上限放宽至 {config.max_per_brand + config.relax_brand_by}、忽略品类上限（成分相似度约束仍生效）",
                    }
                )
            elif len(selected) == before and uid not in first_skip:
                first_skip[uid] = {"reason": "SIMILAR", "detail": "与已选商品成分相似度超过阈值"}

    # Pass 3：仍不足时放宽相似度约束（记录在案）
    if len(selected) < target:
        for item in ranked:
            if len(selected) >= target:
                break
            uid = item["product"]["product_uid"]
            if uid in selected_ids:
                continue
            if try_add(item, allow_brand=config.max_per_brand + config.relax_brand_by, allow_category=False, allow_similar=True):
                relaxed.append(
                    {
                        "product_uid": uid,
                        "brand": item["product"]["brand"],
                        "reason": "SIMILARITY_CAP_RELAXED",
                        "detail": "候选不足，放宽成分相似度约束以补足推荐数量",
                    }
                )

    for idx, item in enumerate(selected):
        item["rank_after_diversity"] = idx + 1
    rank_before = {item["product"]["product_uid"]: i + 1 for i, item in enumerate(ranked)}

    skipped: list[dict[str, Any]] = []
    for item in ranked:
        product = item["product"]
        uid = product["product_uid"]
        if uid in selected_ids:
            continue
        info = first_skip.get(uid, {"reason": "NOT_SELECTED", "detail": "排序靠后，未进入最终推荐名额"})
        skipped.append(
            {
                "product_uid": uid,
                "name": product["name"],
                "brand": product["brand"],
                "category": product["category"],
                "final_score": item["final_score"],
                "rank_before_diversity": rank_before[uid],
                "reason": info["reason"],
                "detail": info["detail"],
            }
        )
    report = {
        "config": config.to_dict(),
        "target": target,
        "selected": [
            {
                "product_uid": item["product"]["product_uid"],
                "brand": item["product"]["brand"],
                "category": item["product"]["category"],
                "final_score": item["final_score"],
                "rank_before_diversity": rank_before[item["product"]["product_uid"]],
                "rank_after_diversity": item.get("rank_after_diversity"),
            }
            for item in selected
        ],
        "skipped": skipped,
        "relaxed": relaxed,
        "brands_selected": sorted({item["product"]["brand"] for item in selected}),
        "categories_selected": {c: n for c, n in sorted(category_count.items())},
    }
    return selected, report
