"""索引管理：词法检索向量刷新、pg_trgm / tsvector / pgvector HNSW 索引重建与索引元数据版本号。"""
from __future__ import annotations

import json
from typing import Any

from sqlalchemy import text
from sqlalchemy.engine import Connection

from .db import RecoDatabase
from .utils import utcnow


class IndexManager:
    def __init__(self, db: RecoDatabase) -> None:
        self.db = db

    def get_meta(self, dataset_type: str) -> dict[str, Any] | None:
        with self.db.engine.connect() as conn:
            row = conn.execute(
                text("SELECT * FROM reco_index_meta WHERE dataset_type = :t"), {"t": dataset_type}
            ).mappings().first()
        if not row:
            return None
        return {
            "dataset_type": row["dataset_type"],
            "dataset_version_id": row["dataset_version_id"],
            "index_version": row["index_version"],
            "status": row["status"],
            "detail": dict(row["detail"] or {}),
            "updated_at": row["updated_at"].isoformat() if row["updated_at"] else None,
        }

    def _detail(self, conn: Connection, dataset_type: str, version_id: int) -> dict[str, Any]:
        detail: dict[str, Any] = {"built_at": utcnow().isoformat()}
        if dataset_type == "product":
            row = conn.execute(
                text(
                    "SELECT COUNT(*)::int AS total, COUNT(*) FILTER (WHERE review_status='approved' AND is_active)::int AS approved "
                    "FROM reco_products WHERE dataset_version_id = :v"
                ),
                {"v": version_id},
            ).mappings().one()
            emb = conn.execute(
                text(
                    "SELECT e.provider, e.model, e.semantic, e.is_demo_vector, COUNT(*)::int AS n "
                    "FROM reco_product_embeddings e JOIN reco_products p ON p.id = e.product_id "
                    "WHERE p.dataset_version_id = :v GROUP BY e.provider, e.model, e.semantic, e.is_demo_vector"
                ),
                {"v": version_id},
            ).mappings().first()
            detail.update(
                {
                    "products_total": row["total"],
                    "products_approved": row["approved"],
                    "embeddings": dict(emb) if emb else None,
                    "indexes": [
                        "ix_reco_products_search_fts",
                        "ix_reco_product_embeddings_hnsw",
                    ],
                }
            )
        else:
            row = conn.execute(
                text(
                    "SELECT (SELECT COUNT(*)::int FROM reco_kb_documents WHERE dataset_version_id = :v) AS docs, "
                    "(SELECT COUNT(*)::int FROM reco_kb_chunks WHERE dataset_version_id = :v AND review_status='approved' AND is_active) AS chunks"
                ),
                {"v": version_id},
            ).mappings().one()
            emb = conn.execute(
                text(
                    "SELECT e.provider, e.model, e.semantic, e.is_demo_vector, COUNT(*)::int AS n "
                    "FROM reco_kb_chunk_embeddings e JOIN reco_kb_chunks c ON c.id = e.chunk_id "
                    "WHERE c.dataset_version_id = :v GROUP BY e.provider, e.model, e.semantic, e.is_demo_vector"
                ),
                {"v": version_id},
            ).mappings().first()
            detail.update(
                {
                    "kb_documents": row["docs"],
                    "kb_chunks_approved": row["chunks"],
                    "embeddings": dict(emb) if emb else None,
                    "indexes": [
                        "ix_reco_kb_chunks_search_fts",
                        "ix_reco_kb_chunk_embeddings_hnsw",
                    ],
                }
            )
        return detail

    def rebuild(
        self,
        dataset_type: str,
        version_id: int,
        *,
        actor: str = "system",
        conn: Connection | None = None,
    ) -> dict[str, Any]:
        """刷新词法列 + REINDEX + 递增 index_version（用于缓存失效与可追溯）。"""
        if dataset_type not in ("product", "knowledge"):
            raise ValueError(f"未知 dataset_type：{dataset_type}")
        owns_conn = conn is None
        ctx = self.db.engine.begin() if owns_conn else None
        active_conn = ctx.__enter__() if ctx is not None else conn
        try:
            assert active_conn is not None
            if dataset_type == "product":
                active_conn.execute(
                    text(
                        "UPDATE reco_products SET search_vector = to_tsvector('simple', search_text) "
                        "WHERE dataset_version_id = :v"
                    ),
                    {"v": version_id},
                )
                for index_name in (
                    "ix_reco_products_search_fts",
                    "ix_reco_product_embeddings_hnsw",
                ):
                    active_conn.execute(text(f"REINDEX INDEX {index_name}"))
            else:
                active_conn.execute(
                    text(
                        "UPDATE reco_kb_chunks SET search_vector = to_tsvector('simple', search_text) "
                        "WHERE dataset_version_id = :v"
                    ),
                    {"v": version_id},
                )
                for index_name in (
                    "ix_reco_kb_chunks_search_fts",
                    "ix_reco_kb_chunk_embeddings_hnsw",
                ):
                    active_conn.execute(text(f"REINDEX INDEX {index_name}"))
            detail = self._detail(active_conn, dataset_type, version_id)
            detail["rebuilt_by"] = actor
            row = active_conn.execute(
                text(
                    "INSERT INTO reco_index_meta (dataset_type, dataset_version_id, index_version, status, detail, updated_at) "
                    "VALUES (:t, :v, 1, 'ready', CAST(:d AS jsonb), now()) "
                    "ON CONFLICT (dataset_type) DO UPDATE SET dataset_version_id = EXCLUDED.dataset_version_id, "
                    "index_version = reco_index_meta.index_version + 1, status = 'ready', "
                    "detail = EXCLUDED.detail, updated_at = now() "
                    "RETURNING index_version"
                ),
                {"t": dataset_type, "v": version_id, "d": json.dumps(detail, ensure_ascii=False)},
            ).mappings().one()
            result = {
                "dataset_type": dataset_type,
                "dataset_version_id": version_id,
                "index_version": int(row["index_version"]),
                "status": "ready",
                "detail": detail,
            }
            if ctx is not None:
                ctx.__exit__(None, None, None)
            return result
        except Exception as exc:
            if ctx is not None:
                ctx.__exit__(type(exc), exc, exc.__traceback__)
            raise
