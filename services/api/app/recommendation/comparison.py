"""商品对比：2–4 款商品库内商品的属性对照、成分差异、画像维度得分与结论。"""
from __future__ import annotations

import uuid
from typing import Any

from .constants import (
    CATEGORY_LABELS,
    DEMO_DATASET_BANNER,
    EFFICACY_LABELS,
    FREE_FROM_LABELS,
    FRAGRANCE_LEVEL_LABELS,
    IRRITATION_LABELS,
)
from .errors import RecoEngineNotReadyError, RecoNotFoundError, RecoValidationError
from .explainer import public_product
from .filters import evaluate_filters
from .repository import RecoRepository
from .schemas import RecommendationOptions, UserProfile
from .scoring import build_profile_context, normalize_weights, score_product
from .utils import jaccard

COMPARE_DIMENSIONS = (
    "efficacy_match",
    "scalp_fit",
    "hair_type_fit",
    "safety_fit",
    "ingredient_pref",
    "price_fit",
    "evidence_quality",
)


def _looks_like_uuid(value: str) -> bool:
    try:
        uuid.UUID(str(value))
        return True
    except (ValueError, AttributeError, TypeError):
        return False


def _resolve_products(repo: RecoRepository, version_id: int, tokens: list[str]) -> list[dict[str, Any]]:
    products: list[dict[str, Any]] = []
    missing: list[str] = []
    seen: set[str] = set()
    for token in tokens:
        token = str(token).strip()
        product = None
        if _looks_like_uuid(token):
            product = repo.get_product(token, version_id=version_id)
        if product is None:
            product = repo.get_product_by_uid(token, version_id=version_id)
        if product is None or product.get("review_status") != "approved" or not product.get("is_active"):
            missing.append(token)
            continue
        if product["id"] in seen:
            continue
        seen.add(product["id"])
        products.append(product)
    if missing:
        raise RecoNotFoundError(
            f"以下商品不在当前商品库版本中：{', '.join(missing)}（只能对比商品数据库中已发布且已审核的商品）",
            "RECO_PRODUCT_NOT_FOUND",
            {"missing": missing},
        )
    return products


def compare_products(
    repo: RecoRepository,
    *,
    product_tokens: list[str],
    profile: UserProfile | None = None,
    user_key: str = "anonymous",
) -> dict[str, Any]:
    current = repo.get_current_version("product")
    if not current:
        raise RecoEngineNotReadyError("商品数据库尚未发布任何版本，无法对比", {"dataset_type": "product"})
    products = _resolve_products(repo, current["id"], product_tokens)
    if len(products) < 2:
        raise RecoValidationError("商品对比至少需要 2 个不同的商品", "RECO_COMPARE_INVALID_ARGS", {"resolved": len(products)})

    profile_scores: dict[str, dict[str, Any]] = {}
    hard_warnings: dict[str, list[dict[str, Any]]] = {}
    if profile is not None:
        weights, _ = normalize_weights(None)
        options = RecommendationOptions()
        ctx = build_profile_context(profile, options, weights, affinity=None, recall_meta={})
        available_weight = sum(weights[k] for k in COMPARE_DIMENSIONS)
        for product in products:
            scored = score_product(product, ctx, candidate=None)
            dims = [d for d in scored["dimensions"] if d.key in COMPARE_DIMENSIONS]
            weighted_sum = sum(d.score * d.weight for d in dims) / available_weight if available_weight else 0.0
            profile_scores[product["id"]] = {
                "profile_score": round(weighted_sum, 4),
                "weight_note": f"未包含 semantic_relevance 与 feedback_affinity 维度；其余 7 维权重按 {available_weight:.2f} 归一",
                "dimensions": [
                    {"key": d.key, "label": d.label, "score": d.score, "weight_normalized": round(d.weight / available_weight, 4), "weighted_score": round(d.score * d.weight / available_weight, 4), "reasons": d.reasons}
                    for d in dims
                ],
            }
            outcome = evaluate_filters([product], profile, options)
            hard_warnings[product["id"]] = [
                {"product_uid": e["product_uid"], "reasons": e["reasons"]} for e in outcome.exclusions
            ]
    else:
        for product in products:
            hard_warnings[product["id"]] = []

    def _price_per_100(product: dict[str, Any]) -> float | None:
        views = public_product(product, include_ingredients=False)
        return views["price_per_100ml_yuan"]

    views: list[dict[str, Any]] = []
    for product in products:
        view = public_product(product)
        view["profile_score"] = profile_scores.get(product["id"], {}).get("profile_score")
        view["profile_dimension_scores"] = profile_scores.get(product["id"], {}).get("dimensions", [])
        view["profile_weight_note"] = profile_scores.get(product["id"], {}).get("weight_note")
        view["hard_rule_warnings"] = hard_warnings.get(product["id"], [])
        views.append(view)

    # ---- 差异计算 ----
    efficacy_sets = {p["id"]: set(p.get("efficacy_tags") or []) for p in products}
    free_from_sets = {p["id"]: set(p.get("free_from") or []) for p in products}
    ing_sets = {p["id"]: {i["inci_name"].lower() for i in p.get("ingredients") or []} for p in products}
    shared_efficacy = set.intersection(*efficacy_sets.values()) if efficacy_sets else set()
    shared_free_from = set.intersection(*free_from_sets.values()) if free_from_sets else set()
    shared_ingredients = set.intersection(*ing_sets.values()) if ing_sets else set()

    rows: list[dict[str, Any]] = []
    for p in products:
        price_cents = int(p["price_cents"])
        rows.append(
            {
                "product_uid": p["product_uid"],
                "name": p["name"],
                "brand": p["brand"],
                "category": p["category"],
                "category_label": CATEGORY_LABELS.get(p["category"], p["category"]),
                "price_yuan": round(price_cents / 100, 2),
                "net_content_ml": p.get("net_content_ml"),
                "price_per_100ml_yuan": _price_per_100(p),
                "fragrance_level": p.get("fragrance_level"),
                "fragrance_label": FRAGRANCE_LEVEL_LABELS.get(p.get("fragrance_level", ""), ""),
                "irritation_risk": p.get("irritation_risk"),
                "irritation_label": IRRITATION_LABELS.get(p.get("irritation_risk", ""), ""),
                "efficacy_labels": [EFFICACY_LABELS.get(t, t) for t in p.get("efficacy_tags") or []],
                "unique_efficacy_labels": [EFFICACY_LABELS.get(t, t) for t in sorted(efficacy_sets[p["id"]] - shared_efficacy)],
                "free_from_labels": [FREE_FROM_LABELS.get(t, t) for t in p.get("free_from") or []],
                "unique_free_from_labels": [FREE_FROM_LABELS.get(t, t) for t in sorted(free_from_sets[p["id"]] - shared_free_from)],
                "key_ingredients": [i["display_name"] for i in p.get("ingredients") or [] if i.get("is_key_active")],
                "unique_ingredients": sorted(ing_sets[p["id"]] - shared_ingredients)[:12],
                "profile_score": profile_scores.get(p["id"], {}).get("profile_score"),
            }
        )

    pairwise_jaccard: list[dict[str, Any]] = []
    for i in range(len(products)):
        for j in range(i + 1, len(products)):
            a, b = products[i], products[j]
            pairwise_jaccard.append(
                {
                    "pair": [a["product_uid"], b["product_uid"]],
                    "ingredient_jaccard": round(jaccard(ing_sets[a["id"]], ing_sets[b["id"]]), 4),
                }
            )

    def _pick(fn: Any, *, reverse: bool = True) -> list[str]:
        scored = [(fn(p), p) for p in products]
        scored = [(s, p) for s, p in scored if s is not None]
        if not scored:
            return []
        best = max(s for s, _ in scored) if reverse else min(s for s, _ in scored)
        return [p["product_uid"] for s, p in scored if s == best]

    verdict: dict[str, Any] = {
        "cheapest": _pick(lambda p: -float(p["price_cents"])),
        "lowest_price_per_100ml": _pick(lambda p: (-_price_per_100(p) if _price_per_100(p) is not None else None)),
        "most_gentle": _pick(
            lambda p: {"low": 2, "medium": 1, "high": 0}.get(p.get("irritation_risk", "medium"), 1) * 2
            + {"none": 2, "low": 1, "medium": 1, "high": 0}.get(p.get("fragrance_level", "none"), 1)
        ),
        "most_efficacy_tags": _pick(lambda p: len(p.get("efficacy_tags") or [])),
        "dimension_winners": {},
    }
    if profile is not None:
        scored = [(profile_scores[p["id"]]["profile_score"], p) for p in products]
        best = max(s for s, _ in scored)
        verdict["best_profile_match"] = [p["product_uid"] for s, p in scored if s == best]
        verdict["overall_winner"] = verdict["best_profile_match"][0] if len(verdict["best_profile_match"]) == 1 else None
        verdict["overall_note"] = "按用户画像的 7 个可比维度加权得分最高者胜出；若并列请结合属性差异判断"
        for dim_key in COMPARE_DIMENSIONS:
            dim_rows = []
            label = ""
            for product in products:
                dims = {d["key"]: d for d in profile_scores[product["id"]]["dimensions"]}
                if dim_key in dims:
                    dim_rows.append((dims[dim_key]["score"], product["product_uid"]))
                    label = dims[dim_key]["label"]
            if dim_rows:
                best_dim = max(s for s, _ in dim_rows)
                verdict["dimension_winners"][dim_key] = {"label": label, "winners": [uid for s, uid in dim_rows if s == best_dim], "scores": {uid: s for s, uid in dim_rows}}
    else:
        verdict["overall_winner"] = None
        verdict["overall_note"] = "未提供用户画像，仅输出属性差异与性价比/温和度结论；传入 profile 可获得按画像加权的对比结论"

    return {
        "compared": len(products),
        "user_key": user_key,
        "dataset": {
            "product_version_id": current["id"],
            "version_tag": current["version_tag"],
            "is_demo_dataset": bool(current.get("manifest", {}).get("source_is_demo", True)),
        },
        "products": views,
        "diff": {
            "rows": rows,
            "shared_efficacy": [EFFICACY_LABELS.get(t, t) for t in sorted(shared_efficacy)],
            "shared_free_from": [FREE_FROM_LABELS.get(t, t) for t in sorted(shared_free_from)],
            "shared_ingredient_count": len(shared_ingredients),
            "shared_ingredients": sorted(shared_ingredients),
            "pairwise_ingredient_jaccard": pairwise_jaccard,
        },
        "verdict": verdict,
        "demo_notice": DEMO_DATASET_BANNER,
        "data_policy": {
            "all_products_from_product_db": True,
            "source": f"reco_products (dataset_version_id={current['id']}, review_status='approved')",
            "unknown_ids_rejected": True,
        },
    }
