"""个性化推荐解释：把维度得分、画像匹配点与商品库事实组合为可读的中文依据。

所有解释文本都由「数据库字段 + 用户画像 + 评分证据」按模板确定性生成，不调用文本大模型、
不引入商品库之外的信息；每条推荐都附带 demo 声明（若商品为演示数据）。
"""
from __future__ import annotations

from typing import Any

from .constants import (
    CATEGORY_LABELS,
    CAUTION_LABELS,
    CLAIM_TYPE_LABELS,
    DEMO_DATASET_BANNER,
    EFFICACY_LABELS,
    FREE_FROM_LABELS,
    FRAGRANCE_LEVEL_LABELS,
    HAIR_TYPE_LABELS,
    IRRITATION_LABELS,
    REGISTRATION_STATUS_LABELS,
    SCALP_LABELS,
)
from .recall import RecallCandidate
from .scoring import DimensionScore, ProfileContext


def public_ingredient(ing: dict[str, Any]) -> dict[str, Any]:
    return {
        "position": ing.get("position"),
        "inci_name": ing["inci_name"],
        "display_name": ing["display_name"],
        "canonical_group": ing.get("canonical_group"),
        "functions": list(ing.get("functions") or []),
        "is_key_active": bool(ing.get("is_key_active")),
        "note": ing.get("note", ""),
    }


def public_product(product: dict[str, Any], *, include_ingredients: bool = True) -> dict[str, Any]:
    price_cents = int(product.get("price_cents") or 0)
    ml = product.get("net_content_ml")
    per_100 = round(price_cents / 100 / (ml / 100), 2) if ml else None
    data: dict[str, Any] = {
        "id": product["id"],
        "product_uid": product["product_uid"],
        "name": product["name"],
        "brand": product["brand"],
        "brand_code": product["brand_code"],
        "category": product["category"],
        "category_label": CATEGORY_LABELS.get(product["category"], product["category"]),
        "price_cents": price_cents,
        "price_yuan": round(price_cents / 100, 2),
        "net_content_ml": ml,
        "price_per_100ml_yuan": per_100,
        "target_hair_types": list(product.get("target_hair_types") or []),
        "target_hair_type_labels": [HAIR_TYPE_LABELS.get(t, t) for t in product.get("target_hair_types") or []],
        "target_scalp_types": list(product.get("target_scalp_types") or []),
        "target_scalp_type_labels": [SCALP_LABELS.get(t, t) for t in product.get("target_scalp_types") or []],
        "efficacy_tags": list(product.get("efficacy_tags") or []),
        "efficacy_labels": [EFFICACY_LABELS.get(t, t) for t in product.get("efficacy_tags") or []],
        "free_from": list(product.get("free_from") or []),
        "free_from_labels": [FREE_FROM_LABELS.get(t, t) for t in product.get("free_from") or []],
        "fragrance_level": product.get("fragrance_level"),
        "fragrance_level_label": FRAGRANCE_LEVEL_LABELS.get(product.get("fragrance_level", "none"), ""),
        "irritation_risk": product.get("irritation_risk"),
        "irritation_risk_label": IRRITATION_LABELS.get(product.get("irritation_risk", ""), ""),
        "ph_value": product.get("ph_value"),
        "cautions_tags": list(product.get("cautions_tags") or []),
        "cautions_tag_labels": [CAUTION_LABELS.get(t, t) for t in product.get("cautions_tags") or []],
        "claim_type": product.get("claim_type"),
        "claim_type_label": CLAIM_TYPE_LABELS.get(product.get("claim_type", "ordinary"), ""),
        "claim_text": product.get("claim_text", ""),
        "registration_no": product.get("registration_no"),
        "registration_status": product.get("registration_status"),
        "registration_status_label": REGISTRATION_STATUS_LABELS.get(product.get("registration_status", ""), ""),
        "age_min": product.get("age_min"),
        "usage": product.get("usage", ""),
        "cautions": product.get("cautions", ""),
        "description": product.get("description", ""),
        "is_demo": bool(product.get("is_demo")),
        "data_source": product.get("data_source", ""),
        "demo_notice": product.get("demo_notice", ""),
        "purchase_url": None,
        "purchase_policy": "本阶段商品库不提供购买链接；演示商品字段 purchase_url 恒为 NULL（禁止生成未验证真实链接）",
        "review_status": product.get("review_status", ""),
        "key_ingredients": [
            {"inci_name": i["inci_name"], "display_name": i["display_name"], "functions": list(i.get("functions") or [])}
            for i in product.get("ingredients", [])
            if i.get("is_key_active")
        ],
        "ingredient_count": len(product.get("ingredients") or []),
    }
    if include_ingredients:
        data["ingredients"] = [public_ingredient(i) for i in product.get("ingredients") or []]
    return data


def _matched_factors(product: dict[str, Any], ctx: ProfileContext) -> list[dict[str, str]]:
    factors: list[dict[str, str]] = []
    if ctx.hair_type and ctx.hair_type in (product.get("target_hair_types") or []):
        factors.append(
            {
                "factor": "发质",
                "profile_value": HAIR_TYPE_LABELS.get(ctx.hair_type, ctx.hair_type),
                "product_value": "适用发质包含 " + HAIR_TYPE_LABELS.get(ctx.hair_type, ctx.hair_type),
                "message": f"你的发质「{HAIR_TYPE_LABELS.get(ctx.hair_type, ctx.hair_type)}」在商品适用发质范围内",
            }
        )
    if ctx.oiliness and ctx.oiliness in (product.get("target_scalp_types") or []):
        factors.append(
            {
                "factor": "头皮类型",
                "profile_value": SCALP_LABELS.get(ctx.oiliness, ctx.oiliness),
                "product_value": "适用头皮包含 " + SCALP_LABELS.get(ctx.oiliness, ctx.oiliness),
                "message": f"你的头皮「{SCALP_LABELS.get(ctx.oiliness, ctx.oiliness)}」在商品适用头皮范围内",
            }
        )
    prod_eff = set(product.get("efficacy_tags") or [])
    matched_goals = [g for g in ctx.effective_goals if g in prod_eff]
    if matched_goals:
        factors.append(
            {
                "factor": "护理目标",
                "profile_value": "、".join(EFFICACY_LABELS.get(g, g) for g in ctx.explicit_goals) or "（由画像派生）",
                "product_value": "功效标签：" + "、".join(EFFICACY_LABELS.get(t, t) for t in product.get("efficacy_tags") or []),
                "message": "命中护理目标：" + "、".join(EFFICACY_LABELS.get(g, g) for g in matched_goals),
            }
        )
    price = int(product.get("price_cents") or 0)
    if ctx.budget_max_cents is not None and price <= ctx.budget_max_cents:
        factors.append(
            {
                "factor": "预算",
                "profile_value": f"≤ ¥{ctx.budget_max_cents / 100:.2f}",
                "product_value": f"¥{price / 100:.2f}",
                "message": f"价格 ¥{price / 100:.2f} 在预算 ¥{ctx.budget_max_cents / 100:.2f} 以内",
            }
        )
    flags = set(product.get("free_from") or [])
    satisfied = [f for f in ctx.free_from_prefs if f in flags]
    if satisfied:
        factors.append(
            {
                "factor": "无添加偏好",
                "profile_value": "、".join(f"无{FREE_FROM_LABELS.get(f, f)}" for f in ctx.free_from_prefs),
                "product_value": "无" + "、无".join(FREE_FROM_LABELS.get(f, f) for f in satisfied),
                "message": "满足无添加偏好：" + "、".join(f"无{FREE_FROM_LABELS.get(f, f)}" for f in satisfied),
            }
        )
    key_names = [i["display_name"] for i in product.get("ingredients", []) if i.get("is_key_active")]
    if key_names:
        factors.append(
            {
                "factor": "核心成分",
                "profile_value": "、".join(ctx.effective_goals.keys()) or "—",
                "product_value": "、".join(key_names[:4]),
                "message": "核心成分：" + "、".join(key_names[:4]),
            }
        )
    return factors


def build_explanation(
    item: dict[str, Any],
    ctx: ProfileContext,
    *,
    rank: int,
    recall_meta: dict[str, Any],
    diversity_report: dict[str, Any] | None = None,
    candidate: RecallCandidate | None = None,
) -> dict[str, Any]:
    product: dict[str, Any] = item["product"]
    dims: list[DimensionScore] = item["dimensions"]
    by_key = {d.key: d for d in dims}
    final_score = float(item["final_score"])

    why: list[str] = []
    eff = by_key["efficacy_match"]
    if ctx.effective_goals:
        why.append("【功效匹配】" + "；".join(eff.reasons[:2]))
    else:
        why.append("【功效匹配】" + eff.reasons[0])
    scalp, hair = by_key["scalp_fit"], by_key["hair_type_fit"]
    why.append("【头皮与发质】" + scalp.reasons[0] + ("；" + hair.reasons[0] if hair.reasons else ""))
    ing = by_key["ingredient_pref"]
    if ing.reasons:
        why.append("【成分偏好】" + ing.reasons[0])
    safety, price = by_key["safety_fit"], by_key["price_fit"]
    why.append("【安全与预算】" + "；".join(safety.reasons[:2]) + "；" + (price.reasons[0] if price.reasons else ""))
    sem = by_key["semantic_relevance"]
    if sem.reasons:
        why.append("【混合检索】" + "；".join(sem.reasons[:2]))
    fb = by_key["feedback_affinity"]
    if ctx.affinity.get("has_history"):
        why.append("【历史反馈】" + fb.reasons[0])

    top_dims = sorted(dims, key=lambda d: -d.weighted_score)[:4]
    formula = " + ".join(f"{d.label} {d.score:.4f}×{d.weight:.4f}" for d in top_dims)
    why.append(
        f"【综合排序】加权得分 {final_score:.4f}（{formula} 等 9 个维度求和），多样性重排后位列第 {rank} 名"
    )

    cautions: list[str] = []
    for tag in product.get("cautions_tags") or []:
        cautions.append(CAUTION_LABELS.get(tag, tag))
    if product.get("cautions"):
        cautions.append(product["cautions"])
    if product.get("is_demo"):
        cautions.append(product.get("demo_notice") or DEMO_DATASET_BANNER)

    recall_info: dict[str, Any] = {}
    if candidate is not None:
        recall_info = {
            **candidate.to_dict(),
            "vector_meta": recall_meta.get("vector", {}),
            "lexical_meta": recall_meta.get("lexical", {}),
        }

    return {
        "rank": rank,
        "product": public_product(product),
        "final_score": final_score,
        "dimension_scores": [d.to_dict() for d in dims],
        "top_dimensions": [
            {"key": d.key, "label": d.label, "weight": round(d.weight, 4), "score": d.score, "weighted_score": round(d.weighted_score, 4)} for d in top_dims
        ],
        "matched_factors": _matched_factors(product, ctx),
        "why_recommended": why,
        "cautions": cautions,
        "recall": recall_info,
        "demo_notice": product.get("demo_notice") if product.get("is_demo") else None,
    }
