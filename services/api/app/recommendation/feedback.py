"""用户反馈记录与反馈亲和度计算。

反馈只影响 `feedback_affinity` 维度（默认权重 0.03），且完全由数据库中已记录的反馈派生，
不使用任何外部或模型生成信号；无历史反馈时取中性值 0.5。
"""
from __future__ import annotations

import math
from typing import Any

from sqlalchemy import text

from .constants import ACTION_LABELS, FEEDBACK_NEGATIVE, FEEDBACK_POSITIVE
from .db import RecoDatabase
from .errors import RecoNotFoundError, RecoValidationError
from .repository import RecoRepository
from .schemas import FeedbackCreate
from .utils import utcnow

VALID_ACTIONS = tuple(ACTION_LABELS.keys())


def action_weight(action: str, rating: int | None = None) -> float:
    base = FEEDBACK_POSITIVE.get(action, FEEDBACK_NEGATIVE.get(action, 0.0))
    if base == 0.0:
        return 0.0
    if rating is not None:
        # 5 星好评放大正向权重；1 星差评放大负向权重
        delta = rating - 3 if base > 0 else 3 - rating
        factor = max(0.4, min(1.6, 1.0 + delta * 0.15))
        return base * factor
    return base


def build_affinity(history: list[dict[str, Any]]) -> dict[str, Any]:
    features: dict[str, float] = {}
    used = 0
    for item in history:
        w = action_weight(item["action"], item.get("rating"))
        if w == 0.0:
            continue
        used += 1
        if item.get("brand_code"):
            key = f"brand:{item['brand_code']}"
            features[key] = features.get(key, 0.0) + w
        if item.get("category"):
            key = f"category:{item['category']}"
            features[key] = features.get(key, 0.0) + 0.5 * w
        for tag in item.get("efficacy_tags") or []:
            key = f"efficacy:{tag}"
            features[key] = features.get(key, 0.0) + 0.6 * w
        for group in item.get("ingredient_groups") or []:
            key = f"ingredient:{group}"
            features[key] = features.get(key, 0.0) + 0.4 * w
    return {"has_history": used > 0, "feedback_count": used, "features": {k: round(v, 4) for k, v in features.items()}}


def _sigmoid(raw: float) -> float:
    return 0.5 + 0.5 * math.tanh(raw / 2.0)


def score_product_affinity(product: dict[str, Any], affinity: dict[str, Any]) -> tuple[float, list[str], dict[str, Any]]:
    if not affinity.get("has_history"):
        return 0.5, ["暂无该用户的历史反馈，历史反馈维度取中性值 0.5"], {"has_history": False, "feedback_count": 0}
    features: dict[str, float] = affinity.get("features", {})
    brand_raw = features.get(f"brand:{product['brand_code']}", 0.0)
    category_raw = features.get(f"category:{product['category']}", 0.0)
    efficacy_raws = [(tag, features.get(f"efficacy:{tag}", 0.0)) for tag in (product.get("efficacy_tags") or [])]
    group_keys = sorted({ing["canonical_group"] for ing in product.get("ingredients", []) if ing.get("canonical_group")})
    ingredient_raws = [(g, features.get(f"ingredient:{g}", 0.0)) for g in group_keys]

    brand_s = _sigmoid(brand_raw)
    category_s = _sigmoid(category_raw)
    efficacy_raw = sum(v for _, v in efficacy_raws) / len(efficacy_raws) if efficacy_raws else 0.0
    ingredient_raw = sum(v for _, v in ingredient_raws) / len(ingredient_raws) if ingredient_raws else 0.0
    score = 0.4 * brand_s + 0.15 * category_s + 0.3 * _sigmoid(efficacy_raw) + 0.15 * _sigmoid(ingredient_raw)
    score = round(max(0.0, min(1.0, score)), 4)

    reasons: list[str] = []
    if brand_raw:
        direction = "正向" if brand_raw > 0 else "负向"
        reasons.append(f"你此前对品牌「{product['brand']}」的商品给出过{direction}反馈（品牌反馈分 {brand_raw:+.2f}）")
    if category_raw:
        direction = "正向" if category_raw > 0 else "负向"
        reasons.append(f"你此前对同类品类「{product['category']}」给出过{direction}反馈")
    for tag, raw in efficacy_raws:
        if raw and len(reasons) < 4:
            direction = "正向" if raw > 0 else "负向"
            reasons.append(f"你此前对功效「{tag}」相关商品给出过{direction}反馈")
            break
    for group, raw in ingredient_raws:
        if raw and len(reasons) < 4:
            direction = "正向" if raw > 0 else "负向"
            reasons.append(f"你此前对含「{group}」成分的商品给出过{direction}反馈")
            break
    if not reasons:
        reasons.append("你此前的反馈与本商品无直接关联特征，历史反馈维度取中间值")
    evidence = {
        "has_history": True,
        "feedback_count": affinity.get("feedback_count", 0),
        "brand_raw": round(brand_raw, 4),
        "category_raw": round(category_raw, 4),
        "efficacy_raw_mean": round(efficacy_raw, 4),
        "ingredient_raw_mean": round(ingredient_raw, 4),
    }
    return score, reasons, evidence


def record_feedback(db: RecoDatabase, repo: RecoRepository, payload: FeedbackCreate) -> dict[str, Any]:
    product: dict[str, Any] | None = None
    if payload.product_id:
        product = repo.get_product(payload.product_id)
    elif payload.product_uid:
        product = repo.get_product_by_uid(payload.product_uid)
    if not product:
        raise RecoNotFoundError(
            f"反馈对应的商品不存在：{payload.product_id or payload.product_uid}", "RECO_PRODUCT_NOT_FOUND"
        )
    user_key = payload.user_key
    recommendation_id: str | None = None
    in_recommendation: bool | None = None
    if payload.recommendation_id:
        with db.engine.connect() as conn:
            rec = conn.execute(
                text("SELECT id::text AS id, user_key, response_json FROM reco_recommendations WHERE id::text = :rid"),
                {"rid": payload.recommendation_id},
            ).mappings().first()
        if not rec:
            raise RecoNotFoundError(f"推荐记录不存在：{payload.recommendation_id}", "RECO_RECOMMENDATION_NOT_FOUND")
        recommendation_id = rec["id"]
        if user_key in ("", "anonymous"):
            user_key = rec["user_key"]
        try:
            rec_products = [r["product"]["product_uid"] for r in (rec["response_json"] or {}).get("recommendations", [])]
        except Exception:
            rec_products = []
        in_recommendation = product["product_uid"] in rec_products
    if payload.comment and len(payload.comment) > 500:
        raise RecoValidationError("comment 不能超过 500 字", "RECO_FEEDBACK_INVALID")
    with db.engine.begin() as conn:
        row = conn.execute(
            text(
                "INSERT INTO reco_feedback (recommendation_id, user_key, product_id, product_uid, action, rating, reason_tags, comment, created_at) "
                "VALUES (CAST(:rid AS uuid), :user_key, CAST(:pid AS uuid), :puid, :action, :rating, CAST(:tags AS jsonb), :comment, :now) "
                "RETURNING id::text AS id, created_at"
            ),
            {
                "rid": recommendation_id,
                "user_key": user_key[:80],
                "pid": product["id"],
                "puid": product["product_uid"],
                "action": payload.action,
                "rating": payload.rating,
                "tags": __import__("json").dumps(list(payload.reason_tags or []), ensure_ascii=False),
                "comment": (payload.comment or "").strip(),
                "now": utcnow(),
            },
        ).mappings().one()
    return {
        "id": row["id"],
        "recommendation_id": recommendation_id,
        "user_key": user_key,
        "product_id": product["id"],
        "product_uid": product["product_uid"],
        "product_name": product["name"],
        "action": payload.action,
        "action_label": ACTION_LABELS.get(payload.action, payload.action),
        "rating": payload.rating,
        "reason_tags": list(payload.reason_tags or []),
        "comment": (payload.comment or "").strip(),
        "in_recommendation": in_recommendation,
        "created_at": row["created_at"].isoformat() if row["created_at"] else None,
    }


def feedback_stats(db: RecoDatabase, user_key: str | None = None) -> dict[str, Any]:
    sql = "SELECT action, COUNT(*)::int AS n FROM reco_feedback"
    params: dict[str, Any] = {}
    if user_key:
        sql += " WHERE user_key = :u"
        params["u"] = user_key
    sql += " GROUP BY action ORDER BY action"
    with db.engine.connect() as conn:
        rows = conn.execute(text(sql), params).mappings().all()
    by_action = {r["action"]: r["n"] for r in rows}
    return {"user_key": user_key, "by_action": by_action, "total": sum(by_action.values())}
