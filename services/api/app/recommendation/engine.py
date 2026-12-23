"""推荐引擎编排：硬规则过滤 → 混合召回 → 多维加权排序 → 多样性控制 → 个性化解释 → 持久化/缓存。

数据来源约束（data_policy）：
  * 候选商品只来自 reco_products 当前已发布版本中 review_status='approved' AND is_active=TRUE 的记录；
  * 召回、评分、对比、解释全部基于上述数据库快照，绝不调用文本模型生成商品或功效；
  * 结果写出前执行不变量校验：任一推荐商品 ID 不在数据库快照中即抛出 RuntimeError 并拒绝返回。
"""
from __future__ import annotations

import json
import time
import uuid
from typing import Any

from sqlalchemy import text

from .cache import CacheBackend, build_cache
from .comparison import compare_products
from .config import RecoSettings, get_reco_settings
from .constants import (
    AGE_MIN_LABELS,
    CATEGORY_LABELS,
    DEMO_DATASET_BANNER,
    DIMENSIONS,
    ENGINE_VERSION,
    EFFICACY_LABELS,
    HAIR_TYPE_LABELS,
    SCALP_LABELS,
)
from .db import RecoDatabase
from .diversity import DiversityConfig, apply_diversity
from .embeddings import build_embedder
from .errors import RecoEngineNotReadyError, RecoNotFoundError, RecoValidationError
from .explainer import build_explanation
from .feedback import build_affinity, feedback_stats, record_feedback
from .filters import evaluate_filters
from .indexing import IndexManager
from .knowledge_search import KnowledgeSearchService
from .recall import RecallService
from .repository import RecoRepository
from .schemas import FeedbackCreate, RecommendationRequest, UserProfile
from .scoring import build_profile_context, normalize_weights, score_product
from .utils import sha256_json, utcnow


def _dumps(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, default=str)


class RecommendationEngine:
    def __init__(
        self,
        db: RecoDatabase,
        settings: RecoSettings | None = None,
        *,
        embedder: Any | None = None,
        cache: CacheBackend | None = None,
    ) -> None:
        self.db = db
        self.settings = settings or get_reco_settings()
        self.embedder = embedder or build_embedder(self.settings)
        self.repo = RecoRepository(db)
        self.indexer = IndexManager(db)
        self.cache: CacheBackend = cache if cache is not None else build_cache(self.settings)
        self.recall = RecallService(self.repo, self.embedder, self.settings)
        self.knowledge = KnowledgeSearchService(self.repo, self.settings, self.embedder)

    # ------------------------------------------------------------------ status
    def status(self) -> dict[str, Any]:
        product_version = self.repo.get_current_version("product")
        knowledge_version = self.repo.get_current_version("knowledge")
        product_meta = self.indexer.get_meta("product")
        knowledge_meta = self.indexer.get_meta("knowledge")

        def _dataset(version: dict[str, Any] | None, meta: dict[str, Any] | None, counts_fn: Any) -> dict[str, Any]:
            if not version:
                return {"published": False, "version": None, "counts": None, "index_meta": meta}
            return {
                "published": True,
                "version": {
                    "id": version["id"],
                    "version_tag": version["version_tag"],
                    "status": version["status"],
                    "published_at": version["published_at"].isoformat() if version.get("published_at") else None,
                    "embedding": {
                        "provider": version.get("embedding_provider"),
                        "model": version.get("embedding_model"),
                        "dimension": version.get("embedding_dim"),
                        "is_demo_vector": version.get("embedding_is_demo"),
                    },
                },
                "counts": counts_fn(version["id"]),
                "index_meta": meta,
            }

        return {
            "module": "recommendation",
            "phase": "phase-4",
            "engine_version": ENGINE_VERSION,
            "auth": {
                "mode": "standalone_admin_token",
                "header": "X-Admin-Token",
                "configured": bool(self.settings.admin_token),
                "note": "独立开发模式使用环境变量 RECO_ADMIN_TOKEN 保护管理端接口；合并后应替换为基础域统一 JWT/权限中间件",
            },
            "database": self.db.server_info(),
            "cache": {
                "enabled": self.settings.cache_enabled,
                "status": getattr(self.cache, "status", "unknown"),
                "available": bool(getattr(self.cache, "available", False)),
            },
            "embedding": self.embedder.info.to_dict(),
            "product_dataset": _dataset(product_version, product_meta, self.repo.product_counts),
            "knowledge_dataset": _dataset(knowledge_version, knowledge_meta, self.repo.kb_counts),
            "dimensions": [
                {
                    "key": k,
                    "label": v["label"],
                    "default_weight": v["weight"],
                    "description": v["description"],
                }
                for k, v in DIMENSIONS.items()
            ],
            "demo_data_notice": DEMO_DATASET_BANNER,
            "data_policy": {
                "recommendation_source": "reco_products（当前已发布版本 + 审核通过 + 上架）",
                "knowledge_source": "reco_kb_chunks / reco_kb_documents（当前已发布版本 + 审核通过）",
                "llm_generates_products": False,
                "demo_products_have_purchase_url": False,
            },
        }

    # ------------------------------------------------------------------ recommend
    def recommend(self, request: RecommendationRequest) -> dict[str, Any]:
        started = time.perf_counter()
        profile = request.profile
        options = request.options
        # Phase 7: when the caller does not pin explicit weights, use the
        # administrator-configured rule set. The rule version participates in
        # the cache key, so a newly saved configuration takes effect for new
        # recommendation tasks instead of serving a stale cached ranking.
        rules_source = "request_override" if options.weights is not None else "default"
        rules_version = "request-override" if options.weights is not None else "default"
        configured_weights: dict[str, Any] | None = None
        configured_diversity: dict[str, Any] | None = None
        if options.weights is None:
            try:
                with self.repo.db.engine.connect() as rule_conn:
                    rule_row = rule_conn.execute(
                        text("SELECT rule_version, weights, diversity FROM ops_reco_configs WHERE id = 1")
                    ).mappings().first()
                if rule_row and isinstance(rule_row["weights"], dict) and rule_row["weights"]:
                    configured_weights = dict(rule_row["weights"])
                    configured_diversity = dict(rule_row["diversity"] or {})
                    rules_version = str(rule_row["rule_version"] or "reco-rules-v1")
                    rules_source = "ops_reco_configs"
            except Exception:  # ops schema is optional for standalone phase-4 runs
                configured_weights = None
        weights, weights_meta = normalize_weights(options.weights if options.weights is not None else configured_weights)
        weights_meta = {**weights_meta, "rules_version": rules_version, "rules_source": rules_source}
        if configured_diversity:
            weights_meta["diversity_config"] = configured_diversity

        current = self.repo.get_current_version("product")
        if not current:
            raise RecoEngineNotReadyError(
                "商品数据库尚未发布任何版本，无法生成推荐；请先导入、审核并发布商品数据集",
                {"dataset_type": "product"},
            )
        index_meta = self.indexer.get_meta("product") or {}
        index_version = int(index_meta.get("index_version") or 0) if index_meta.get("dataset_version_id") == current["id"] else 0
        embedding_info = self.embedder.info.to_dict()

        request_payload = request.model_dump()
        request_payload.get("options", {}).pop("use_cache", None)
        cache_hash = sha256_json(
            {
                "request": request_payload,
                "dataset_version_id": current["id"],
                "index_version": index_version,
                "engine_version": ENGINE_VERSION,
                "embedding": embedding_info,
                "rules_version": rules_version,
                "rules_source": rules_source,
            }
        )
        if options.use_cache and getattr(self.cache, "available", False):
            cached = self.cache.get_json(f"rec:{cache_hash}")
            if isinstance(cached, dict) and cached.get("recommendations") is not None:
                result = json.loads(_dumps(cached))
                result.setdefault("meta", {})["cache"] = "hit"
                result["meta"]["latency_ms"] = int((time.perf_counter() - started) * 1000)
                return result

        products_all = self.repo.load_products(current["id"], approved_only=True)
        filter_outcome = evaluate_filters(products_all, profile, options, settings=self.settings)
        allowed = filter_outcome.allowed
        allowed_ids = filter_outcome.ids()
        product_by_id = {p["id"]: p for p in allowed}

        candidates, recall_meta = self.recall.recall_products(
            current["id"], allowed_ids, profile, vector_k=self.settings.recall_vector_k, lexical_k=self.settings.recall_lexical_k
        )
        if not allowed_ids:
            recall_meta["skipped_reason"] = "no_allowed_products_after_hard_filter"

        affinity = build_affinity(self.repo.user_feedback_history(request.user_key)) if allowed else {"has_history": False, "feedback_count": 0, "features": {}}
        ctx = build_profile_context(profile, options, weights, affinity=affinity, recall_meta=recall_meta)

        # 只对同时属于「通过硬性过滤」集合的召回候选评分（双重防御）
        valid_candidates = {pid: c for pid, c in candidates.items() if pid in product_by_id}
        recall_meta["dropped_candidates_not_in_allowed_set"] = len(candidates) - len(valid_candidates)
        scored: list[dict[str, Any]] = []
        for pid, cand in sorted(valid_candidates.items(), key=lambda kv: (-kv[1].rrf_norm, -kv[1].rrf_score, kv[0])):
            scored.append(score_product(product_by_id[pid], ctx, cand))
        scored.sort(key=lambda it: (-it["final_score"], it["product"]["price_cents"], it["product"]["product_uid"]))
        rank_before = {it["product"]["product_uid"]: i + 1 for i, it in enumerate(scored)}

        active_diversity = configured_diversity or {}
        div_config = DiversityConfig(
            max_per_brand=options.max_per_brand or active_diversity.get("max_per_brand") or self.settings.default_max_per_brand,
            max_per_category=options.max_per_category or active_diversity.get("max_per_category") or self.settings.default_max_per_category,
            similarity_threshold=options.similarity_threshold or active_diversity.get("similarity_threshold") or self.settings.diversity_similarity_threshold,
            relax_brand_by=self.settings.diversity_relax_brand_by,
        )
        selected, diversity_report = apply_diversity(scored, options.limit, div_config)
        recommendations = [
            build_explanation(
                item, ctx, rank=idx + 1, recall_meta=recall_meta, diversity_report=diversity_report, candidate=item["candidate"]
            )
            for idx, item in enumerate(selected)
        ]

        # ---------------- 数据来源不变量校验 ----------------
        db_ids = {p["id"] for p in products_all}
        allowed_id_set = set(allowed_ids)
        returned_ids = [r["product"]["id"] for r in recommendations]
        all_from_db = all(pid in db_ids for pid in returned_ids)
        all_allowed = all(pid in allowed_id_set for pid in returned_ids)
        all_candidates_valid = all(c.product_id in allowed_id_set for c in candidates.values())
        if not (all_from_db and all_allowed and all_candidates_valid):
            raise RuntimeError("RECO_INVARIANT_VIOLATION: 推荐结果包含商品数据库/过滤集合之外的记录，已拒绝返回")

        all_demo = bool(products_all) and all(p["is_demo"] for p in products_all)
        notices: list[str] = list(filter_outcome.notices)
        if not allowed:
            notices.append("没有符合全部硬性条件（预算/成分排除/特殊人群/合规）的商品，未生成推荐；可尝试放宽预算模式或成分排除范围。")
        elif not selected:
            notices.append("通过硬性过滤的商品未被混合召回命中，未生成推荐；请检查 Embedding 配置或查询关键词。")
        degraded_reasons = list(recall_meta.get("degraded_reasons") or [])

        trace: dict[str, Any] = {
            "request": {
                "limit": options.limit,
                "budget_mode": options.budget_mode,
                "max_per_brand": div_config.max_per_brand,
                "max_per_category": div_config.max_per_category,
                "similarity_threshold": div_config.similarity_threshold,
                "weights": weights,
                    "weights_meta": weights_meta,
                    "rules_version": rules_version,
                    "rules_source": rules_source,
            },
            "profile_effective": {
                "explicit_goals": ctx.explicit_goals,
                "derived_goals": ctx.derived_goals,
                "effective_goals": ctx.effective_goals,
                "effective_goal_labels": {g: EFFICACY_LABELS.get(g, g) for g in ctx.effective_goals},
                "hair_type": ctx.hair_type,
                "hair_type_label": HAIR_TYPE_LABELS.get(ctx.hair_type, ctx.hair_type or None),
                "scalp_oiliness": ctx.oiliness,
                "scalp_label": SCALP_LABELS.get(ctx.oiliness, ctx.oiliness),
                "dandruff": ctx.dandruff,
                "sensitivity": ctx.sensitivity,
                "fragrance_preference": ctx.fragrance_pref,
                "special_conditions": sorted(ctx.conditions),
                "warning_signs": sorted(ctx.warnings),
                "budget": filter_outcome.budget,
                "free_from_preferences": ctx.free_from_prefs,
                "preferred_ingredients": [t["raw"] for t in ctx.preferred_terms],
                "feedback_history_count": affinity.get("feedback_count", 0),
                "medical_referral": filter_outcome.medical_referral,
            },
            "hard_filter": filter_outcome.to_trace(),
            "recall": {
                "query": recall_meta.get("query"),
                "vector": recall_meta.get("vector"),
                "lexical": recall_meta.get("lexical"),
                "fusion": recall_meta.get("fusion"),
                "recalled": recall_meta.get("recalled", 0),
                "not_recalled": recall_meta.get("not_recalled", []),
                "degraded": bool(recall_meta.get("degraded")),
                "degraded_reasons": degraded_reasons,
                "grade": recall_meta.get("grade"),
                "embedding": recall_meta.get("embedding"),
                "skipped_reason": recall_meta.get("skipped_reason"),
                "dropped_candidates_not_in_allowed_set": recall_meta.get("dropped_candidates_not_in_allowed_set", 0),
            },
            "scoring": {
                "formula": "final_score = Σ_i weight_i × score_i（权重归一化到 1.0，得分范围 [0,1]）",
                "weights": weights,
                    "weights_meta": weights_meta,
                    "rules_version": rules_version,
                    "rules_source": rules_source,
                "candidates_scored": len(scored),
                "candidates": [
                    {
                        "product_id": it["product"]["id"],
                        "product_uid": it["product"]["product_uid"],
                        "name": it["product"]["name"],
                        "brand": it["product"]["brand"],
                        "price_yuan": round(it["product"]["price_cents"] / 100, 2),
                        "final_score": it["final_score"],
                        "rank_before_diversity": rank_before[it["product"]["product_uid"]],
                        "recall": it["candidate"].to_dict() if it["candidate"] else None,
                        "dimension_scores": [
                            {"key": d.key, "label": d.label, "weight": round(d.weight, 4), "score": d.score, "weighted_score": round(d.weighted_score, 4)}
                            for d in it["dimensions"]
                        ],
                    }
                    for it in scored
                ],
            },
            "diversity": diversity_report,
            "notices": notices,
        }

        recommendation_id = str(uuid.uuid4())
        created_at = utcnow()
        dataset_info = {
            "product_version_id": current["id"],
            "version_tag": current["version_tag"],
            "published_at": current["published_at"].isoformat() if current.get("published_at") else None,
            "index_version": index_version,
            "is_demo_dataset": all_demo,
            "demo_banner": DEMO_DATASET_BANNER if all_demo else None,
        }
        data_policy = {
            "all_results_from_product_db": True,
            "source_table": "reco_products",
            "dataset_version_id": current["id"],
            "approved_only": True,
            "candidate_pool_size": len(products_all),
            "allowed_after_hard_filter": len(allowed),
            "returned_count": len(recommendations),
            "returned_ids_verified_in_db": True,
            "llm_generated_products": False,
            "explanation_source": "deterministic_template_from_db_fields_and_scores",
        }
        response: dict[str, Any] = {
            "recommendation_id": recommendation_id,
            "user_key": request.user_key,
            "engine_version": ENGINE_VERSION,
            "created_at": created_at.isoformat(),
            "dataset": dataset_info,
            "data_policy": data_policy,
            "profile_summary": {
                "age_range": profile.age_range,
                "age_range_label": AGE_MIN_LABELS.get(profile.age_range or "", profile.age_range),
                "hair_type_label": HAIR_TYPE_LABELS.get(profile.hair_type or "", profile.hair_type),
                "scalp_label": SCALP_LABELS.get(profile.scalp_oiliness or "", profile.scalp_oiliness),
                "goals": [EFFICACY_LABELS.get(g, g) for g in ctx.effective_goals],
                "budget": {"min_yuan": profile.budget_min, "max_yuan": profile.budget_max, "mode": options.budget_mode},
                "excluded_ingredients": list(profile.excluded_ingredients or []),
                "category_labels": [CATEGORY_LABELS.get(c, c) for c in []],
            },
            "recommendations": recommendations,
            "trace": trace if options.include_trace else {"omitted": True},
            "meta": {
                "latency_ms": int((time.perf_counter() - started) * 1000),
                "cache": "miss",
                "embedding": embedding_info,
                "vector_mode": (recall_meta.get("vector") or {}).get("status"),
                "degraded": bool(recall_meta.get("degraded")),
                "degraded_reasons": degraded_reasons,
                "recall_grade": recall_meta.get("grade"),
                "weights_normalized": True,
            },
        }

        with self.db.engine.begin() as conn:
            conn.execute(
                text(
                    "INSERT INTO reco_recommendations (id, user_key, dataset_version_id, index_version, engine_version, request_hash, request_json, response_json, created_at) "
                    "VALUES (CAST(:id AS uuid), :user_key, :version_id, :index_version, :engine_version, :request_hash, CAST(:request_json AS jsonb), CAST(:response_json AS jsonb), :created_at)"
                ),
                {
                    "id": recommendation_id,
                    "user_key": request.user_key[:80],
                    "version_id": current["id"],
                    "index_version": index_version,
                    "engine_version": ENGINE_VERSION,
                    "request_hash": cache_hash,
                    "request_json": _dumps(request.model_dump()),
                    "response_json": _dumps(response),
                    "created_at": created_at,
                },
            )
        if options.use_cache and getattr(self.cache, "available", False):
            self.cache.set_json(f"rec:{cache_hash}", response, ttl_seconds=self.settings.cache_ttl_seconds)
        return response

    # ------------------------------------------------------------------ queries
    def get_recommendation(self, recommendation_id: str) -> dict[str, Any]:
        try:
            uuid.UUID(str(recommendation_id))
        except (ValueError, TypeError, AttributeError):
            raise RecoNotFoundError(f"推荐记录不存在：{recommendation_id}", "RECO_RECOMMENDATION_NOT_FOUND") from None
        with self.db.engine.connect() as conn:
            row = conn.execute(
                text("SELECT * FROM reco_recommendations WHERE id::text = :rid"), {"rid": str(recommendation_id)}
            ).mappings().first()
        if not row:
            raise RecoNotFoundError(f"推荐记录不存在：{recommendation_id}", "RECO_RECOMMENDATION_NOT_FOUND")
        return {
            "recommendation_id": str(row["id"]),
            "user_key": row["user_key"],
            "dataset_version_id": row["dataset_version_id"],
            "index_version": row["index_version"],
            "engine_version": row["engine_version"],
            "created_at": row["created_at"].isoformat() if row["created_at"] else None,
            "response": row["response_json"],
        }

    def list_recommendations(self, user_key: str | None = None, limit: int = 20) -> list[dict[str, Any]]:
        sql = "SELECT id::text AS id, user_key, dataset_version_id, index_version, engine_version, created_at, response_json FROM reco_recommendations"
        params: dict[str, Any] = {"lim": max(1, min(limit, 100))}
        if user_key:
            sql += " WHERE user_key = :u"
            params["u"] = user_key
        sql += " ORDER BY created_at DESC LIMIT :lim"
        with self.db.engine.connect() as conn:
            rows = conn.execute(text(sql), params).mappings().all()
        out: list[dict[str, Any]] = []
        for r in rows:
            recs = (r["response_json"] or {}).get("recommendations", [])
            out.append(
                {
                    "recommendation_id": r["id"],
                    "user_key": r["user_key"],
                    "dataset_version_id": r["dataset_version_id"],
                    "index_version": r["index_version"],
                    "created_at": r["created_at"].isoformat() if r["created_at"] else None,
                    "top_products": [{"product_uid": x["product"]["product_uid"], "name": x["product"]["name"], "final_score": x["final_score"]} for x in recs],
                }
            )
        return out

    # ------------------------------------------------------------------ compare / feedback / knowledge
    def compare(self, product_tokens: list[str], *, profile: UserProfile | None = None, user_key: str = "anonymous") -> dict[str, Any]:
        return compare_products(self.repo, product_tokens=product_tokens, profile=profile, user_key=user_key)

    def record_feedback(self, payload: FeedbackCreate) -> dict[str, Any]:
        return record_feedback(self.db, self.repo, payload)

    def feedback_stats(self, user_key: str | None = None) -> dict[str, Any]:
        return feedback_stats(self.db, user_key)

    def list_feedback(self, user_key: str | None = None, limit: int = 50) -> list[dict[str, Any]]:
        return self.repo.list_feedback(user_key=user_key, limit=limit)

    def knowledge_search(self, query: str, *, kb_code: str | None = None, top_k: int | None = None) -> dict[str, Any]:
        return self.knowledge.search(query, kb_code=kb_code, top_k=top_k)

    def knowledge_bases(self) -> dict[str, Any]:
        return self.knowledge.bases()
