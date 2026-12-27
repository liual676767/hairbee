"""推荐域数据访问层：版本、商品、知识文档/分块、向量/词法检索、反馈历史。

所有查询都显式带 `dataset_version_id`、`review_status = 'approved'`、`is_active = TRUE` 约束，
保证推荐结果只可能来自已发布版本中审核通过的数据（绝不凭空生成商品）。
"""
from __future__ import annotations

import json
import os
from typing import Any

from sqlalchemy import text

from .db import RecoDatabase
from .utils import vector_literal


def _production() -> bool:
    return os.getenv("APP_ENV", "").lower() == "production"


def _json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False)


def _escape_like(term: str) -> str:
    return term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


class RecoRepository:
    def __init__(self, db: RecoDatabase) -> None:
        self.db = db

    # ------------------------------------------------------------------ versions
    def get_version(self, version_id: int) -> dict[str, Any] | None:
        with self.db.engine.connect() as conn:
            row = conn.execute(
                text("SELECT * FROM reco_dataset_versions WHERE id = :id"), {"id": version_id}
            ).mappings().first()
            return dict(row) if row else None

    def get_current_version(self, dataset_type: str) -> dict[str, Any] | None:
        with self.db.engine.connect() as conn:
            row = conn.execute(
                text(
                    "SELECT * FROM reco_dataset_versions WHERE dataset_type = :t AND is_current = TRUE "
                    "AND status = 'published' ORDER BY id DESC LIMIT 1"
                ),
                {"t": dataset_type},
            ).mappings().first()
            return dict(row) if row else None

    def get_version_by_tag(self, dataset_type: str, version_tag: str) -> dict[str, Any] | None:
        with self.db.engine.connect() as conn:
            row = conn.execute(
                text(
                    "SELECT * FROM reco_dataset_versions WHERE dataset_type = :t AND version_tag = :tag"
                ),
                {"t": dataset_type, "tag": version_tag},
            ).mappings().first()
            return dict(row) if row else None

    def list_versions(self, dataset_type: str | None = None) -> list[dict[str, Any]]:
        sql = "SELECT * FROM reco_dataset_versions"
        params: dict[str, Any] = {}
        if dataset_type:
            sql += " WHERE dataset_type = :t"
            params["t"] = dataset_type
        sql += " ORDER BY id DESC"
        with self.db.engine.connect() as conn:
            return [dict(r) for r in conn.execute(text(sql), params).mappings().all()]

    # ------------------------------------------------------------------ products
    def _ingredients_map(self, product_ids: list[str]) -> dict[str, list[dict[str, Any]]]:
        if not product_ids:
            return {}
        with self.db.engine.connect() as conn:
            rows = conn.execute(
                text(
                    "SELECT product_id::text AS product_id, position, inci_name, display_name, canonical_group, "
                    "functions, safety_flags, is_key_active, note "
                    "FROM reco_product_ingredients WHERE product_id::text = ANY(CAST(:ids AS text[])) "
                    "ORDER BY product_id, position"
                ),
                {"ids": product_ids},
            ).mappings().all()
        out: dict[str, list[dict[str, Any]]] = {}
        for r in rows:
            out.setdefault(r["product_id"], []).append(
                {
                    "position": r["position"],
                    "inci_name": r["inci_name"],
                    "display_name": r["display_name"],
                    "canonical_group": r["canonical_group"],
                    "functions": list(r["functions"] or []),
                    "safety_flags": list(r["safety_flags"] or []),
                    "is_key_active": bool(r["is_key_active"]),
                    "note": r["note"],
                }
            )
        return out

    def _row_to_product(self, row: Any, ingredients: list[dict[str, Any]]) -> dict[str, Any]:
        return {
            "id": str(row["id"]),
            "dataset_version_id": row["dataset_version_id"],
            "product_uid": row["product_uid"],
            "name": row["name"],
            "brand": row["brand"],
            "brand_code": row["brand_code"],
            "category": row["category"],
            "price_cents": row["price_cents"],
            "net_content_ml": row["net_content_ml"],
            "target_hair_types": list(row["target_hair_types"] or []),
            "target_scalp_types": list(row["target_scalp_types"] or []),
            "efficacy_tags": list(row["efficacy_tags"] or []),
            "free_from": list(row["free_from"] or []),
            "fragrance_level": row["fragrance_level"],
            "ph_value": float(row["ph_value"]) if row["ph_value"] is not None else None,
            "irritation_risk": row["irritation_risk"],
            "cautions_tags": list(row["cautions_tags"] or []),
            "claim_type": row["claim_type"],
            "claim_text": row["claim_text"],
            "registration_no": row["registration_no"],
            "registration_status": row["registration_status"],
            "age_min": row["age_min"],
            "usage": row["usage"],
            "cautions": row["cautions"],
            "description": row["description"],
            "is_demo": bool(row["is_demo"]),
            "data_source": row["data_source"],
            "demo_notice": row["demo_notice"],
            "purchase_url": row["purchase_url"],
            "review_status": row["review_status"],
            "is_active": bool(row["is_active"]),
            "content_hash": row["content_hash"],
            "search_text": row["search_text"],
            "ingredients": ingredients,
        }

    def load_products(self, version_id: int, *, approved_only: bool = True) -> list[dict[str, Any]]:
        sql = "SELECT * FROM reco_products WHERE dataset_version_id = :v"
        if approved_only:
            sql += " AND review_status = 'approved' AND is_active = TRUE"
        if _production():
            sql += " AND NOT is_demo AND review_status = 'approved' AND is_active"
        sql += " ORDER BY product_uid"
        with self.db.engine.connect() as conn:
            rows = [dict(r) for r in conn.execute(text(sql), {"v": version_id}).mappings().all()]
        ingredients = self._ingredients_map([str(r["id"]) for r in rows])
        return [self._row_to_product(r, ingredients.get(str(r["id"]), [])) for r in rows]

    def get_product(self, product_id: str, *, version_id: int | None = None) -> dict[str, Any] | None:
        sql = "SELECT * FROM reco_products WHERE id::text = :pid"
        if _production():
            sql += " AND NOT is_demo AND review_status = 'approved' AND is_active"
        params: dict[str, Any] = {"pid": product_id}
        if version_id is not None:
            sql += " AND dataset_version_id = :v"
            params["v"] = version_id
        with self.db.engine.connect() as conn:
            row = conn.execute(text(sql), params).mappings().first()
        if not row:
            return None
        row = dict(row)
        ingredients = self._ingredients_map([str(row["id"])]).get(str(row["id"]), [])
        return self._row_to_product(row, ingredients)

    def get_product_by_uid(self, product_uid: str, *, version_id: int | None = None) -> dict[str, Any] | None:
        if version_id is None:
            current = self.get_current_version("product")
            if not current:
                return None
            version_id = current["id"]
        with self.db.engine.connect() as conn:
            row = conn.execute(
                text("SELECT id::text AS id FROM reco_products WHERE dataset_version_id = :v AND product_uid = :uid"),
                {"v": version_id, "uid": product_uid},
            ).mappings().first()
        return self.get_product(row["id"], version_id=version_id) if row else None

    def product_counts(self, version_id: int) -> dict[str, int]:
        with self.db.engine.connect() as conn:
            rows = conn.execute(
                text(
                    "SELECT review_status, COUNT(*)::int AS n FROM reco_products WHERE dataset_version_id = :v "
                    "GROUP BY review_status"
                ),
                {"v": version_id},
            ).mappings().all()
        counts = {"total": 0}
        for r in rows:
            counts[r["review_status"]] = r["n"]
            counts["total"] += r["n"]
        return counts

    # ------------------------------------------------------------------ vector / lexical recall (products)
    def vector_search_products(
        self,
        version_id: int,
        *,
        provider: str,
        model: str,
        query_vector: list[float],
        limit: int,
        allowed_ids: list[str] | None = None,
    ) -> list[dict[str, Any]]:
        sql = """
            SELECT p.id::text AS product_id,
                   1 - (e.embedding <=> CAST(:qvec AS vector)) AS similarity
            FROM reco_product_embeddings e
            JOIN reco_products p ON p.id = e.product_id
            WHERE p.dataset_version_id = :v
              AND p.review_status = 'approved' AND p.is_active = TRUE
              AND e.provider = :provider AND e.model = :model
        """
        params: dict[str, Any] = {
            "v": version_id,
            "provider": provider,
            "model": model,
            "qvec": vector_literal(query_vector),
            "k": int(limit),
        }
        if _production():
            sql += " AND NOT p.is_demo"
        if allowed_ids is not None:
            if not allowed_ids:
                return []
            sql += " AND p.id::text = ANY(CAST(:allowed AS text[]))"
            params["allowed"] = list(allowed_ids)
        sql += " ORDER BY e.embedding <=> CAST(:qvec AS vector) LIMIT :k"
        with self.db.engine.connect() as conn:
            rows = conn.execute(text(sql), params).mappings().all()
        return [{"product_id": r["product_id"], "similarity": float(r["similarity"])} for r in rows]

    def lexical_search_products(
        self,
        version_id: int,
        *,
        keywords: list[str],
        query_text: str = "",
        limit: int,
        allowed_ids: list[str] | None = None,
    ) -> list[dict[str, Any]]:
        """关键词词法召回（PostgreSQL ILIKE 子串匹配 + 内置 simple 全文索引）。

        中文无需额外分词扩展：对每个关键词构造参数化 ILIKE 模式，按命中关键词数量在库内排序，
        返回值仅含候选 ID 与命中数，细粒度加权得分在 recall 层透明计算。
        """
        patterns = [f"%{_escape_like(k)}%" for k in keywords if k.strip()][:20]
        params: dict[str, Any] = {"v": version_id, "k": int(limit), "q": query_text[:300]}
        if patterns:
            match_expr = (
                "(p.search_text ILIKE ANY(CAST(:patterns AS text[])) "
                "OR p.search_vector @@ plainto_tsquery('simple', :q))"
            )
            hits_expr = (
                "(SELECT COUNT(*)::int FROM unnest(CAST(:patterns AS text[])) AS pat "
                "WHERE p.search_text ILIKE pat)"
            )
            params["patterns"] = patterns
        else:
            match_expr = "p.search_vector @@ plainto_tsquery('simple', :q)"
            hits_expr = "0"
        sql = f"""
            SELECT p.id::text AS product_id, {hits_expr} AS kw_hits
            FROM reco_products p
            WHERE p.dataset_version_id = :v
              AND p.review_status = 'approved' AND p.is_active = TRUE
              AND {match_expr}
        """
        if _production():
            sql += " AND NOT p.is_demo"
        if allowed_ids is not None:
            if not allowed_ids:
                return []
            sql += " AND p.id::text = ANY(CAST(:allowed AS text[]))"
            params["allowed"] = list(allowed_ids)
        sql += " ORDER BY kw_hits DESC, p.product_uid LIMIT :k"
        with self.db.engine.connect() as conn:
            rows = conn.execute(text(sql), params).mappings().all()
        return [{"product_id": r["product_id"], "keyword_hits": int(r["kw_hits"] or 0)} for r in rows]

    def count_embeddings(self, version_id: int, provider: str, model: str) -> int:
        with self.db.engine.connect() as conn:
            return int(
                conn.execute(
                    text(
                        "SELECT COUNT(*)::int FROM reco_product_embeddings e JOIN reco_products p ON p.id = e.product_id "
                        "WHERE p.dataset_version_id = :v AND e.provider = :p AND e.model = :m"
                    ),
                    {"v": version_id, "p": provider, "m": model},
                ).scalar_one()
            )

    # ------------------------------------------------------------------ knowledge
    def load_kb_documents(self, version_id: int, *, approved_only: bool = True) -> list[dict[str, Any]]:
        sql = "SELECT * FROM reco_kb_documents WHERE dataset_version_id = :v"
        if approved_only:
            sql += " AND review_status = 'approved' AND is_active = TRUE"
        sql += " ORDER BY kb_code, doc_uid"
        with self.db.engine.connect() as conn:
            return [dict(r) for r in conn.execute(text(sql), {"v": version_id}).mappings().all()]

    def load_kb_chunks(self, version_id: int, *, approved_only: bool = True) -> list[dict[str, Any]]:
        sql = "SELECT * FROM reco_kb_chunks WHERE dataset_version_id = :v"
        if approved_only:
            sql += " AND review_status = 'approved' AND is_active = TRUE"
        sql += " ORDER BY id"
        with self.db.engine.connect() as conn:
            return [dict(r) for r in conn.execute(text(sql), {"v": version_id}).mappings().all()]

    def kb_counts(self, version_id: int) -> dict[str, Any]:
        with self.db.engine.connect() as conn:
            docs = conn.execute(
                text(
                    "SELECT kb_code, COUNT(*)::int AS n FROM reco_kb_documents WHERE dataset_version_id = :v "
                    "GROUP BY kb_code ORDER BY kb_code"
                ),
                {"v": version_id},
            ).mappings().all()
            chunks = conn.execute(
                text("SELECT COUNT(*)::int FROM reco_kb_chunks WHERE dataset_version_id = :v"),
                {"v": version_id},
            ).scalar_one()
        return {"documents_by_kb": {r["kb_code"]: r["n"] for r in docs}, "documents_total": sum(r["n"] for r in docs), "chunks_total": int(chunks)}

    def vector_search_chunks(
        self,
        version_id: int,
        *,
        provider: str,
        model: str,
        query_vector: list[float],
        limit: int,
        kb_code: str | None = None,
    ) -> list[dict[str, Any]]:
        sql = """
            SELECT c.id AS chunk_id,
                   1 - (e.embedding <=> CAST(:qvec AS vector)) AS similarity
            FROM reco_kb_chunk_embeddings e
            JOIN reco_kb_chunks c ON c.id = e.chunk_id
            WHERE c.dataset_version_id = :v
              AND c.review_status = 'approved' AND c.is_active = TRUE
              AND e.provider = :provider AND e.model = :model
        """
        params: dict[str, Any] = {
            "v": version_id,
            "provider": provider,
            "model": model,
            "qvec": vector_literal(query_vector),
            "k": int(limit),
        }
        if kb_code:
            sql += " AND c.kb_code = :kb"
            params["kb"] = kb_code
        sql += " ORDER BY e.embedding <=> CAST(:qvec AS vector) LIMIT :k"
        with self.db.engine.connect() as conn:
            rows = conn.execute(text(sql), params).mappings().all()
        return [{"chunk_id": int(r["chunk_id"]), "similarity": float(r["similarity"])} for r in rows]

    def lexical_search_chunks(
        self,
        version_id: int,
        *,
        keywords: list[str],
        query_text: str = "",
        limit: int,
        kb_code: str | None = None,
    ) -> list[dict[str, Any]]:
        patterns = [f"%{_escape_like(k)}%" for k in keywords if k.strip()][:20]
        params: dict[str, Any] = {"v": version_id, "k": int(limit), "q": query_text[:300]}
        if patterns:
            match_expr = (
                "(c.search_text ILIKE ANY(CAST(:patterns AS text[])) "
                "OR c.search_vector @@ plainto_tsquery('simple', :q))"
            )
            hits_expr = (
                "(SELECT COUNT(*)::int FROM unnest(CAST(:patterns AS text[])) AS pat "
                "WHERE c.search_text ILIKE pat)"
            )
            params["patterns"] = patterns
        else:
            match_expr = "c.search_vector @@ plainto_tsquery('simple', :q)"
            hits_expr = "0"
        sql = f"""
            SELECT c.id AS chunk_id, {hits_expr} AS kw_hits
            FROM reco_kb_chunks c
            WHERE c.dataset_version_id = :v
              AND c.review_status = 'approved' AND c.is_active = TRUE
              AND {match_expr}
        """
        if kb_code:
            sql += " AND c.kb_code = :kb"
            params["kb"] = kb_code
        sql += " ORDER BY kw_hits DESC, c.id LIMIT :k"
        with self.db.engine.connect() as conn:
            rows = conn.execute(text(sql), params).mappings().all()
        return [{"chunk_id": int(r["chunk_id"]), "keyword_hits": int(r["kw_hits"] or 0)} for r in rows]

    # ------------------------------------------------------------------ feedback
    def user_feedback_history(self, user_key: str, limit: int = 200) -> list[dict[str, Any]]:
        with self.db.engine.connect() as conn:
            rows = conn.execute(
                text(
                    "SELECT f.id::text AS id, f.product_id::text AS product_id, f.product_uid, f.action, f.rating, "
                    "f.reason_tags, f.created_at, p.brand_code, p.category, p.efficacy_tags, p.dataset_version_id, "
                    "(SELECT array_agg(DISTINCT i.canonical_group) FROM reco_product_ingredients i "
                    " WHERE i.product_id = p.id AND i.canonical_group IS NOT NULL) AS ingredient_groups "
                    "FROM reco_feedback f JOIN reco_products p ON p.id = f.product_id "
                    "WHERE f.user_key = :u ORDER BY f.created_at DESC LIMIT :lim"
                ),
                {"u": user_key, "lim": limit},
            ).mappings().all()
        out: list[dict[str, Any]] = []
        for r in rows:
            out.append(
                {
                    "id": r["id"],
                    "product_id": r["product_id"],
                    "product_uid": r["product_uid"],
                    "action": r["action"],
                    "rating": r["rating"],
                    "reason_tags": list(r["reason_tags"] or []),
                    "created_at": r["created_at"].isoformat() if r["created_at"] else None,
                    "brand_code": r["brand_code"],
                    "category": r["category"],
                    "efficacy_tags": list(r["efficacy_tags"] or []),
                    "ingredient_groups": [g for g in (r["ingredient_groups"] or []) if g],
                }
            )
        return out

    def list_feedback(self, *, user_key: str | None = None, limit: int = 50) -> list[dict[str, Any]]:
        sql = (
            "SELECT f.id::text AS id, f.recommendation_id::text AS recommendation_id, f.user_key, "
            "f.product_id::text AS product_id, f.product_uid, p.name AS product_name, f.action, f.rating, "
            "f.reason_tags, f.comment, f.created_at "
            "FROM reco_feedback f JOIN reco_products p ON p.id = f.product_id"
        )
        params: dict[str, Any] = {"lim": limit}
        if user_key:
            sql += " WHERE f.user_key = :u"
            params["u"] = user_key
        sql += " ORDER BY f.created_at DESC LIMIT :lim"
        with self.db.engine.connect() as conn:
            rows = conn.execute(text(sql), params).mappings().all()
        return [
            {
                **{k: r[k] for k in ("id", "recommendation_id", "user_key", "product_id", "product_uid", "product_name", "action", "rating", "comment")},
                "reason_tags": list(r["reason_tags"] or []),
                "created_at": r["created_at"].isoformat() if r["created_at"] else None,
            }
            for r in rows
        ]
