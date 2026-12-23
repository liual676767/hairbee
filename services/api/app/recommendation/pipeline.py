"""数据管道：导入 → 清洗 → 分块 → 向量化 → 自动审核（待人工确认）→ 版本发布 / 回滚 → 索引更新。

特点：
  * 版本不可变：每次导入生成独立 reco_dataset_versions 快照；同一 version_tag + 相同内容幂等重放；
  * 发布是原子操作：归档旧当前版本、切换新版本、重建索引、递增 index_version 在同一事务内完成；
  * 回滚不删除任何数据：把历史已发布版本重新置为当前版本并重建索引；
  * 所有失败/统计写入 reco_pipeline_runs，向量化明确记录 provider/model/semantic/is_demo_vector。
"""
from __future__ import annotations

import csv
import json
import logging
from pathlib import Path
from typing import Any

from sqlalchemy import text
from sqlalchemy.engine import Connection

from .cleaning import (
    build_chunk_search_text,
    has_errors,
    sanitize_kb_document,
    sanitize_product,
)
from .config import RecoSettings, get_reco_settings
from .constants import (
    CATEGORY_LABELS,
    DEMO_PRODUCT_NOTICE,
    EFFICACY_LABELS,
    FREE_FROM_LABELS,
    FRAGRANCE_LEVEL_LABELS,
    HAIR_TYPE_LABELS,
    KB_LABELS,
    SCALP_LABELS,
)
from .db import RecoDatabase
from .embeddings import EmbeddingProvider, build_embedder
from .errors import (
    RecoConflictError,
    RecoNotFoundError,
    RecoValidationError,
)
from .indexing import IndexManager
from .repository import RecoRepository
from .review import (
    apply_suggestions,
    auto_check_kb_document,
    auto_check_product,
    decide,
    list_review_records,
    publish_gate,
    review_summary,
)
from .utils import chunk_text, sha256_json, sha256_text, utcnow

logger = logging.getLogger("hairbee.recommendation.pipeline")

EMBED_BATCH_SIZE = 16
CHUNK_MAX_CHARS = 180
CHUNK_OVERLAP = 40


def read_records(path: Path) -> list[Any]:
    p = Path(path)
    if not p.exists():
        raise RecoValidationError(f"数据文件不存在：{p}", "RECO_SOURCE_NOT_FOUND", {"path": str(p)})
    suffix = p.suffix.lower()
    try:
        if suffix == ".jsonl":
            rows: list[Any] = []
            for lineno, line in enumerate(p.read_text(encoding="utf-8").splitlines(), start=1):
                if not line.strip():
                    continue
                try:
                    rows.append(json.loads(line))
                except json.JSONDecodeError as exc:
                    rows.append({"_parse_error": f"第 {lineno} 行 JSON 解析失败：{exc.msg}"})
            return rows
        if suffix == ".json":
            data = json.loads(p.read_text(encoding="utf-8"))
            if isinstance(data, dict) and isinstance(data.get("items"), list):
                return data["items"]
            if isinstance(data, list):
                return data
            raise RecoValidationError(f"JSON 文件必须是数组或包含 items 数组：{p.name}", "RECO_SOURCE_INVALID")
        if suffix == ".csv":
            with p.open("r", encoding="utf-8-sig", newline="") as fh:
                return [dict(row) for row in csv.DictReader(fh)]
    except json.JSONDecodeError as exc:
        raise RecoValidationError(f"数据文件 JSON 解析失败：{p.name}（{exc.msg}）", "RECO_SOURCE_INVALID") from exc
    raise RecoValidationError(f"不支持的数据源格式：{p.suffix}（支持 .jsonl/.json/.csv）", "RECO_SOURCE_INVALID")


def resolve_sources(sources: list[str | Path] | str | Path) -> list[Path]:
    if isinstance(sources, (str, Path)):
        sources = [sources]
    out: list[Path] = []
    for item in sources:
        p = Path(item)
        if p.is_dir():
            out.extend(
                sorted(
                    f
                    for f in p.iterdir()
                    if f.suffix.lower() in (".jsonl", ".json", ".csv") and "manifest" not in f.name.lower()
                )
            )
        else:
            out.append(p)
    if not out:
        raise RecoValidationError("未找到任何数据源文件", "RECO_SOURCE_EMPTY")
    return out


def product_doc_text(product: dict[str, Any]) -> str:
    key_ings = [i for i in product["ingredients"] if i["is_key_active"]]
    key_text = "、".join(
        f"{i['display_name']}（{'/'.join(i['functions'])}）" if i["functions"] else i["display_name"] for i in key_ings
    )
    parts = [
        f"{product['name']}。",
        f"品牌：{product['brand']}。品类：{CATEGORY_LABELS.get(product['category'], product['category'])}。",
        "适合头皮：" + "、".join(SCALP_LABELS.get(t, t) for t in product["target_scalp_types"]) + "。",
        "适合发质：" + "、".join(HAIR_TYPE_LABELS.get(t, t) for t in product["target_hair_types"]) + "。",
        "功效：" + "、".join(EFFICACY_LABELS.get(t, t) for t in product["efficacy_tags"]) + "。",
        ("不含：" + "、".join(FREE_FROM_LABELS.get(t, t) for t in product["free_from"]) + "。") if product["free_from"] else "",
        f"香精等级：{FRAGRANCE_LEVEL_LABELS.get(product['fragrance_level'], product['fragrance_level'])}。",
        (f"核心成分：{key_text}。" if key_text else ""),
        f"功效说明：{product['claim_text']}。" if product.get("claim_text") else "",
        product["description"],
        f"使用方法：{product['usage']}" if product.get("usage") else "",
        f"注意事项：{product['cautions']}" if product.get("cautions") else "",
    ]
    return "".join(p for p in parts if p)


def chunk_doc_text(doc: dict[str, Any], chunk_content: str, section_path: str) -> str:
    return (
        f"{KB_LABELS.get(doc['kb_code'], doc['kb_code'])}。{doc['title']}。"
        f"{section_path}。{'、'.join(doc.get('tags') or [])}。{chunk_content}"
    )


def _json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, default=str)


class PipelineService:
    def __init__(
        self,
        db: RecoDatabase,
        settings: RecoSettings | None = None,
        embedder: EmbeddingProvider | None = None,
    ) -> None:
        self.db = db
        self.settings = settings or get_reco_settings()
        self.embedder = embedder or build_embedder(self.settings)
        self.repo = RecoRepository(db)
        self.indexer = IndexManager(db)

    # ------------------------------------------------------------------ run log
    def _run_start(self, dataset_type: str, operation: str, actor: str, version_id: int | None = None) -> int:
        with self.db.engine.begin() as conn:
            return int(
                conn.execute(
                    text(
                        "INSERT INTO reco_pipeline_runs (dataset_type, dataset_version_id, operation, status, actor) "
                        "VALUES (:t, :v, :op, 'running', :a) RETURNING id"
                    ),
                    {"t": dataset_type, "v": version_id, "op": operation, "a": actor[:80]},
                ).scalar_one()
            )

    def _run_finish(self, run_id: int, status: str, stats: dict[str, Any] | None = None, error: str | None = None) -> None:
        with self.db.engine.begin() as conn:
            conn.execute(
                text(
                    "UPDATE reco_pipeline_runs SET status = :s, stats = CAST(:st AS jsonb), error_message = :e, finished_at = :t "
                    "WHERE id = :id"
                ),
                {"s": status, "st": _json(stats or {}), "e": (error or "")[:1000] or None, "t": utcnow(), "id": run_id},
            )

    def list_runs(self, dataset_type: str | None = None, limit: int = 20) -> list[dict[str, Any]]:
        sql = "SELECT * FROM reco_pipeline_runs"
        params: dict[str, Any] = {"lim": limit}
        if dataset_type:
            sql += " WHERE dataset_type = :t"
            params["t"] = dataset_type
        sql += " ORDER BY id DESC LIMIT :lim"
        with self.db.engine.connect() as conn:
            rows = conn.execute(text(sql), params).mappings().all()
        return [
            {
                "id": int(r["id"]),
                "dataset_type": r["dataset_type"],
                "dataset_version_id": r["dataset_version_id"],
                "operation": r["operation"],
                "status": r["status"],
                "actor": r["actor"],
                "stats": dict(r["stats"] or {}),
                "error_message": r["error_message"],
                "started_at": r["started_at"].isoformat() if r["started_at"] else None,
                "finished_at": r["finished_at"].isoformat() if r["finished_at"] else None,
            }
            for r in rows
        ]

    # ------------------------------------------------------------------ helpers
    def _summary(self, version: dict[str, Any]) -> dict[str, Any]:
        return {
            "id": version["id"],
            "dataset_type": version["dataset_type"],
            "version_tag": version["version_tag"],
            "status": version["status"],
            "is_current": bool(version["is_current"]),
            "checksum": version["checksum"],
            "stats": dict(version["stats"] or {}),
            "embedding": {
                "provider": version.get("embedding_provider"),
                "model": version.get("embedding_model"),
                "dimension": version.get("embedding_dim"),
                "is_demo_vector": version.get("embedding_is_demo"),
            },
            "created_by": version.get("created_by"),
            "reviewed_by": version.get("reviewed_by"),
            "published_by": version.get("published_by"),
            "published_at": version["published_at"].isoformat() if version.get("published_at") else None,
            "notes": version.get("notes", ""),
            "created_at": version["created_at"].isoformat() if version.get("created_at") else None,
        }

    def _embed(self, texts: list[str]) -> list[list[float]]:
        vectors: list[list[float]] = []
        for start in range(0, len(texts), EMBED_BATCH_SIZE):
            batch = texts[start : start + EMBED_BATCH_SIZE]
            vectors.extend(self.embedder.embed(batch))
        return vectors

    def _embedding_info(self) -> dict[str, Any]:
        return self.embedder.info.to_dict()

    # ------------------------------------------------------------------ products import
    def import_products(
        self,
        sources: list[str | Path] | str | Path,
        version_tag: str,
        *,
        actor: str = "system",
        notes: str = "",
    ) -> dict[str, Any]:
        if not version_tag or not version_tag.strip():
            raise RecoValidationError("version_tag 不能为空", "RECO_VERSION_TAG_REQUIRED")
        paths = resolve_sources(sources)
        run_id = self._run_start("product", "import", actor)
        try:
            records: list[Any] = []
            for path in paths:
                records.extend(read_records(path))
            cleaned: list[dict[str, Any]] = []
            rejected: list[dict[str, Any]] = []
            seen_uids: set[str] = set()
            for idx, raw in enumerate(records):
                if isinstance(raw, dict) and raw.get("_parse_error"):
                    rejected.append({"index": idx, "product_uid": None, "stage": "parse", "issues": [{"code": "JSON_PARSE_ERROR", "severity": "error", "field": "$", "message": raw["_parse_error"]}]})
                    continue
                product, issues = sanitize_product(raw)
                if product is None or has_errors(issues):
                    rejected.append(
                        {
                            "index": idx,
                            "product_uid": (raw.get("product_uid") if isinstance(raw, dict) else None),
                            "stage": "cleaning",
                            "issues": issues,
                        }
                    )
                    continue
                if product["product_uid"] in seen_uids:
                    rejected.append(
                        {
                            "index": idx,
                            "product_uid": product["product_uid"],
                            "stage": "dedupe",
                            "issues": [{"code": "DUPLICATE_PRODUCT_UID", "severity": "error", "field": "product_uid", "message": "同一批次内 product_uid 重复"}],
                        }
                    )
                    continue
                seen_uids.add(product["product_uid"])
                cleaned.append(product)

            file_manifest = [
                {"name": p.name, "sha256": sha256_text(p.read_text(encoding="utf-8"))} for p in paths
            ]
            checksum = sha256_json(
                {
                    "dataset_type": "product",
                    "records_total": len(records),
                    "cleaned_hashes": [c["content_hash"] for c in cleaned],
                }
            )
            existing = self.repo.get_version_by_tag("product", version_tag)
            if existing:
                if existing["checksum"] == checksum:
                    result = {
                        "idempotent_replay": True,
                        "version": self._summary(existing),
                        "message": "相同 version_tag 且内容校验和一致，未重复导入",
                    }
                    self._run_finish(run_id, "skipped_idempotent", {"version_id": existing["id"]})
                    return result
                raise RecoConflictError(
                    f"版本 {version_tag} 已存在且内容不同；请使用新的 version_tag（历史版本不可变）",
                    "RECO_VERSION_TAG_CONFLICT",
                    {"existing_checksum": existing["checksum"], "new_checksum": checksum},
                )
            if not cleaned:
                raise RecoValidationError(
                    "没有任何记录通过清洗，无法创建版本",
                    "RECO_NO_CLEAN_RECORDS",
                    {"records_total": len(records), "rejected": rejected[:20]},
                )

            stats: dict[str, Any] = {
                "cleaning": {
                    "records_total": len(records),
                    "clean": len(cleaned),
                    "rejected_count": len(rejected),
                    "rejected": rejected[:50],
                },
                "review": {},
                "embeddings": {},
            }
            manifest = {"files": file_manifest, "records_total": len(records), "clean": len(cleaned)}
            with self.db.engine.begin() as conn:
                version_id = int(
                    conn.execute(
                        text(
                            "INSERT INTO reco_dataset_versions (dataset_type, version_tag, status, source_paths, manifest, stats, checksum, created_by, notes) "
                            "VALUES ('product', :tag, 'draft', CAST(:sp AS jsonb), CAST(:mf AS jsonb), CAST(:st AS jsonb), :cs, :cb, :notes) RETURNING id"
                        ),
                        {
                            "tag": version_tag.strip(),
                            "sp": _json([str(p) for p in paths]),
                            "mf": _json(manifest),
                            "st": _json(stats),
                            "cs": checksum,
                            "cb": actor[:80],
                            "notes": notes[:1000],
                        },
                    ).scalar_one()
                )
                for product in cleaned:
                    pid = conn.execute(
                        text(
                            """
                            INSERT INTO reco_products (
                                dataset_version_id, product_uid, name, brand, brand_code, category, price_cents,
                                net_content_ml, target_hair_types, target_scalp_types, efficacy_tags, free_from,
                                fragrance_level, ph_value, irritation_risk, cautions_tags, claim_type, claim_text,
                                registration_no, registration_status, age_min, usage, cautions, description,
                                is_demo, data_source, demo_notice, purchase_url, review_status, is_active,
                                content_hash, search_text, raw
                            ) VALUES (
                                :v, :product_uid, :name, :brand, :brand_code, :category, :price_cents,
                                :net_content_ml, CAST(:target_hair_types AS jsonb), CAST(:target_scalp_types AS jsonb),
                                CAST(:efficacy_tags AS jsonb), CAST(:free_from AS jsonb), :fragrance_level, :ph_value,
                                :irritation_risk, CAST(:cautions_tags AS jsonb), :claim_type, :claim_text,
                                :registration_no, :registration_status, :age_min, :usage, :cautions, :description,
                                :is_demo, :data_source, :demo_notice, NULL, 'pending', TRUE, :content_hash, :search_text, '{}'::jsonb
                            ) RETURNING id::text
                            """
                        ),
                        {
                            "v": version_id,
                            "product_uid": product["product_uid"],
                            "name": product["name"],
                            "brand": product["brand"],
                            "brand_code": product["brand_code"],
                            "category": product["category"],
                            "price_cents": product["price_cents"],
                            "net_content_ml": product["net_content_ml"],
                            "target_hair_types": _json(product["target_hair_types"]),
                            "target_scalp_types": _json(product["target_scalp_types"]),
                            "efficacy_tags": _json(product["efficacy_tags"]),
                            "free_from": _json(product["free_from"]),
                            "fragrance_level": product["fragrance_level"],
                            "ph_value": product["ph_value"],
                            "irritation_risk": product["irritation_risk"],
                            "cautions_tags": _json(product["cautions_tags"]),
                            "claim_type": product["claim_type"],
                            "claim_text": product["claim_text"],
                            "registration_no": product["registration_no"],
                            "registration_status": product["registration_status"],
                            "age_min": product["age_min"],
                            "usage": product["usage"],
                            "cautions": product["cautions"],
                            "description": product["description"],
                            "is_demo": product["is_demo"],
                            "data_source": product["data_source"],
                            "demo_notice": product["demo_notice"],
                            "content_hash": product["content_hash"],
                            "search_text": product["search_text"],
                        },
                    ).scalar_one()
                    ing_rows = [
                        {
                            "pid": pid,
                            "pos": idx + 1,
                            "inci": ing["inci_name"],
                            "display": ing["display_name"],
                            "grp": ing["canonical_group"],
                            "func": _json(ing["functions"]),
                            "flags": _json(ing["safety_flags"]),
                            "key": ing["is_key_active"],
                            "note": ing["note"],
                        }
                        for idx, ing in enumerate(product["ingredients"])
                    ]
                    conn.execute(
                        text(
                            "INSERT INTO reco_product_ingredients (product_id, position, inci_name, display_name, canonical_group, functions, safety_flags, is_key_active, note) "
                            "VALUES (:pid, :pos, :inci, :display, :grp, CAST(:func AS jsonb), CAST(:flags AS jsonb), :key, :note)"
                        ),
                        ing_rows,
                    )
                    check = auto_check_product(product)
                    conn.execute(
                        text(
                            "INSERT INTO reco_review_records (dataset_version_id, target_type, target_ref, target_uid, target_label, decision, suggested_decision, auto_checks, issues) "
                            "VALUES (:v, 'product', :ref, :uid, :label, 'pending', :sug, CAST(:checks AS jsonb), CAST(:issues AS jsonb))"
                        ),
                        {
                            "v": version_id,
                            "ref": pid,
                            "uid": product["product_uid"],
                            "label": f"{product['brand']} · {product['name']}"[:240],
                            "sug": check["suggested_decision"],
                            "checks": _json(check["checks"]),
                            "issues": _json(check["issues"]),
                        },
                    )

            # 向量化（网络 I/O 放在事务外）
            texts = [product_doc_text(p) for p in cleaned]
            vectors = self._embed(texts)
            if len(vectors) != len(cleaned):
                raise RecoValidationError("Embedding 返回数量与商品数量不一致", "RECO_EMBEDDING_COUNT_MISMATCH")
            info = self._embedding_info()
            with self.db.engine.begin() as conn:
                rows = conn.execute(
                    text(
                        "SELECT id::text AS id, product_uid, content_hash FROM reco_products WHERE dataset_version_id = :v"
                    ),
                    {"v": version_id},
                ).mappings().all()
                id_by_uid = {r["product_uid"]: (r["id"], r["content_hash"]) for r in rows}
                embed_rows = [
                    {
                        "pid": id_by_uid[p["product_uid"]][0],
                        "provider": info["provider"],
                        "model": info["model"],
                        "dim": info["dimension"],
                        "demo": info["is_demo_vector"],
                        "semantic": info["semantic"],
                        "hash": id_by_uid[p["product_uid"]][1],
                        "vec": "[" + ",".join(f"{v:.7g}" for v in vec) + "]",
                    }
                    for p, vec in zip(cleaned, vectors)
                ]
                conn.execute(
                    text(
                        "INSERT INTO reco_product_embeddings (product_id, provider, model, dimension, is_demo_vector, semantic, content_hash, embedding) "
                        "VALUES (:pid, :provider, :model, :dim, :demo, :semantic, :hash, CAST(:vec AS vector))"
                    ),
                    embed_rows,
                )
                stats["embeddings"] = {**info, "vectorized": len(embed_rows), "skipped_unchanged": 0}
                conn.execute(
                    text(
                        "UPDATE reco_dataset_versions SET status = 'in_review', embedding_provider = :p, embedding_model = :m, "
                        "embedding_dim = :d, embedding_is_demo = :demo, stats = CAST(:st AS jsonb), updated_at = now() WHERE id = :id"
                    ),
                    {
                        "p": info["provider"],
                        "m": info["model"],
                        "d": info["dimension"],
                        "demo": info["is_demo_vector"],
                        "st": _json(stats),
                        "id": version_id,
                    },
                )
            stats["review"] = review_summary(self.db, version_id)
            with self.db.engine.begin() as conn:
                conn.execute(
                    text("UPDATE reco_dataset_versions SET stats = CAST(:st AS jsonb), updated_at = now() WHERE id = :id"),
                    {"st": _json(stats), "id": version_id},
                )
            self._run_finish(run_id, "succeeded", {"version_id": version_id, "clean": len(cleaned), "review": stats["review"]})
            version = self.repo.get_version(version_id)
            assert version is not None
            return {"idempotent_replay": False, "version": self._summary(version), "review_summary": stats["review"]}
        except Exception as exc:
            self._run_finish(run_id, "failed", {}, f"{exc.__class__.__name__}: {str(exc)[:500]}")
            raise

    # ------------------------------------------------------------------ knowledge import
    def import_knowledge(
        self,
        sources: list[str | Path] | str | Path,
        version_tag: str,
        *,
        actor: str = "system",
        notes: str = "",
    ) -> dict[str, Any]:
        if not version_tag or not version_tag.strip():
            raise RecoValidationError("version_tag 不能为空", "RECO_VERSION_TAG_REQUIRED")
        paths = resolve_sources(sources)
        run_id = self._run_start("knowledge", "import", actor)
        try:
            records: list[Any] = []
            for path in paths:
                records.extend(read_records(path))
            cleaned: list[dict[str, Any]] = []
            rejected: list[dict[str, Any]] = []
            seen_uids: set[str] = set()
            for idx, raw in enumerate(records):
                if isinstance(raw, dict) and raw.get("_parse_error"):
                    rejected.append({"index": idx, "doc_uid": None, "stage": "parse", "issues": [{"code": "JSON_PARSE_ERROR", "severity": "error", "field": "$", "message": raw["_parse_error"]}]})
                    continue
                doc, issues = sanitize_kb_document(raw)
                if doc is None or has_errors(issues):
                    rejected.append({"index": idx, "doc_uid": (raw.get("doc_uid") if isinstance(raw, dict) else None), "stage": "cleaning", "issues": issues})
                    continue
                if doc["doc_uid"] in seen_uids:
                    rejected.append({"index": idx, "doc_uid": doc["doc_uid"], "stage": "dedupe", "issues": [{"code": "DUPLICATE_DOC_UID", "severity": "error", "field": "doc_uid", "message": "同一批次内 doc_uid 重复"}]})
                    continue
                seen_uids.add(doc["doc_uid"])
                cleaned.append(doc)

            file_manifest = [{"name": p.name, "sha256": sha256_text(p.read_text(encoding="utf-8"))} for p in paths]
            checksum = sha256_json(
                {"dataset_type": "knowledge", "records_total": len(records), "cleaned_hashes": [c["content_hash"] for c in cleaned]}
            )
            existing = self.repo.get_version_by_tag("knowledge", version_tag)
            if existing:
                if existing["checksum"] == checksum:
                    self._run_finish(run_id, "skipped_idempotent", {"version_id": existing["id"]})
                    return {"idempotent_replay": True, "version": self._summary(existing), "message": "相同 version_tag 且内容校验和一致，未重复导入"}
                raise RecoConflictError(
                    f"知识库版本 {version_tag} 已存在且内容不同；请使用新的 version_tag",
                    "RECO_VERSION_TAG_CONFLICT",
                    {"existing_checksum": existing["checksum"], "new_checksum": checksum},
                )
            if not cleaned:
                raise RecoValidationError("没有任何知识文档通过清洗，无法创建版本", "RECO_NO_CLEAN_RECORDS", {"records_total": len(records)})

            stats: dict[str, Any] = {
                "cleaning": {"records_total": len(records), "clean": len(cleaned), "rejected_count": len(rejected), "rejected": rejected[:50]},
                "chunking": {"max_chars": CHUNK_MAX_CHARS, "overlap": CHUNK_OVERLAP, "chunks_total": 0, "by_kb": {}},
                "review": {},
                "embeddings": {},
            }
            manifest = {"files": file_manifest, "records_total": len(records), "clean": len(cleaned)}
            chunk_embed_rows: list[dict[str, Any]] = []
            with self.db.engine.begin() as conn:
                version_id = int(
                    conn.execute(
                        text(
                            "INSERT INTO reco_dataset_versions (dataset_type, version_tag, status, source_paths, manifest, stats, checksum, created_by, notes) "
                            "VALUES ('knowledge', :tag, 'draft', CAST(:sp AS jsonb), CAST(:mf AS jsonb), CAST(:st AS jsonb), :cs, :cb, :notes) RETURNING id"
                        ),
                        {
                            "tag": version_tag.strip(),
                            "sp": _json([str(p) for p in paths]),
                            "mf": _json(manifest),
                            "st": _json(stats),
                            "cs": checksum,
                            "cb": actor[:80],
                            "notes": notes[:1000],
                        },
                    ).scalar_one()
                )
            for doc in cleaned:
                chunks = chunk_text(doc["content"], max_chars=CHUNK_MAX_CHARS, overlap=CHUNK_OVERLAP)
                section_path = f"{doc['title']} > {doc['section']}" if doc["section"] else doc["title"]
                chunk_payloads = [
                    {
                        "index": c.index,
                        "content": c.content,
                        "char_count": c.char_count,
                        "hash": sha256_text(c.content),
                        "search_text": build_chunk_search_text(KB_LABELS[doc["kb_code"]], doc["title"], section_path, doc["tags"], c.content),
                        "embed_text": chunk_doc_text(doc, c.content, section_path),
                    }
                    for c in chunks
                ]
                check = auto_check_kb_document(doc, chunk_payloads)
                with self.db.engine.begin() as conn:
                    doc_id = int(
                        conn.execute(
                            text(
                                """
                                INSERT INTO reco_kb_documents (
                                    dataset_version_id, doc_uid, kb_code, title, section, tags, content, source_type,
                                    source_citation, content_origin, verification_note, is_demo, review_status, is_active,
                                    content_hash, metadata, raw
                                ) VALUES (
                                    :v, :uid, :kb, :title, :section, CAST(:tags AS jsonb), :content, :stype,
                                    :citation, :origin, :vnote, :demo, 'pending', TRUE, :hash, CAST(:meta AS jsonb), '{}'::jsonb
                                ) RETURNING id
                                """
                            ),
                            {
                                "v": version_id,
                                "uid": doc["doc_uid"],
                                "kb": doc["kb_code"],
                                "title": doc["title"],
                                "section": doc["section"],
                                "tags": _json(doc["tags"]),
                                "content": doc["content"],
                                "stype": doc["source_type"],
                                "citation": doc["source_citation"],
                                "origin": doc["content_origin"],
                                "vnote": doc["verification_note"],
                                "demo": doc["is_demo"],
                                "hash": doc["content_hash"],
                                "meta": _json(doc["metadata"]),
                            },
                        ).scalar_one()
                    )
                    chunk_rows = [
                        {
                            "doc_id": doc_id,
                            "v": version_id,
                            "kb": doc["kb_code"],
                            "uid": doc["doc_uid"],
                            "idx": cp["index"],
                            "sp": section_path[:240],
                            "content": cp["content"],
                            "chars": cp["char_count"],
                            "hash": cp["hash"],
                            "search_text": cp["search_text"],
                        }
                        for cp in chunk_payloads
                    ]
                    chunk_ids = [
                        int(
                            conn.execute(
                                text(
                                    "INSERT INTO reco_kb_chunks (document_id, dataset_version_id, kb_code, doc_uid, chunk_index, section_path, content, char_count, content_hash, review_status, is_active, search_text) "
                                    "VALUES (:doc_id, :v, :kb, :uid, :idx, :sp, :content, :chars, :hash, 'pending', TRUE, :search_text) RETURNING id"
                                ),
                                row,
                            ).scalar_one()
                        )
                        for row in chunk_rows
                    ]
                    conn.execute(
                        text(
                            "INSERT INTO reco_review_records (dataset_version_id, target_type, target_ref, target_uid, target_label, decision, suggested_decision, auto_checks, issues) "
                            "VALUES (:v, 'kb_document', :ref, :uid, :label, 'pending', :sug, CAST(:checks AS jsonb), CAST(:issues AS jsonb))"
                        ),
                        {
                            "v": version_id,
                            "ref": str(doc_id),
                            "uid": doc["doc_uid"],
                            "label": f"[{KB_LABELS[doc['kb_code']]}] {doc['title']}"[:240],
                            "sug": check["suggested_decision"],
                            "checks": _json(check["checks"]),
                            "issues": _json(check["issues"]),
                        },
                    )
                for cp, chunk_id in zip(chunk_payloads, chunk_ids):
                    chunk_embed_rows.append({**cp, "chunk_id": int(chunk_id), "kb": doc["kb_code"], "doc_id": doc_id})
                stats["chunking"]["chunks_total"] += len(chunk_payloads)
                stats["chunking"]["by_kb"][doc["kb_code"]] = stats["chunking"]["by_kb"].get(doc["kb_code"], 0) + len(chunk_payloads)

            # 分块向量化（事务外）
            vectors = self._embed([r["embed_text"] for r in chunk_embed_rows])
            if len(vectors) != len(chunk_embed_rows):
                raise RecoValidationError("Embedding 返回数量与分块数量不一致", "RECO_EMBEDDING_COUNT_MISMATCH")
            info = self._embedding_info()
            embed_params = [
                {
                    "cid": r["chunk_id"],
                    "provider": info["provider"],
                    "model": info["model"],
                    "dim": info["dimension"],
                    "demo": info["is_demo_vector"],
                    "semantic": info["semantic"],
                    "hash": r["hash"],
                    "vec": "[" + ",".join(f"{v:.7g}" for v in vec) + "]",
                }
                for r, vec in zip(chunk_embed_rows, vectors)
            ]
            with self.db.engine.begin() as conn:
                if embed_params:
                    conn.execute(
                        text(
                            "INSERT INTO reco_kb_chunk_embeddings (chunk_id, provider, model, dimension, is_demo_vector, semantic, content_hash, embedding) "
                            "VALUES (:cid, :provider, :model, :dim, :demo, :semantic, :hash, CAST(:vec AS vector))"
                        ),
                        embed_params,
                    )
                stats["embeddings"] = {**info, "vectorized": len(embed_params), "skipped_unchanged": 0}
                conn.execute(
                    text(
                        "UPDATE reco_dataset_versions SET status = 'in_review', embedding_provider = :p, embedding_model = :m, "
                        "embedding_dim = :d, embedding_is_demo = :demo, stats = CAST(:st AS jsonb), updated_at = now() WHERE id = :id"
                    ),
                    {
                        "p": info["provider"],
                        "m": info["model"],
                        "d": info["dimension"],
                        "demo": info["is_demo_vector"],
                        "st": _json(stats),
                        "id": version_id,
                    },
                )
            stats["review"] = review_summary(self.db, version_id)
            with self.db.engine.begin() as conn:
                conn.execute(
                    text("UPDATE reco_dataset_versions SET stats = CAST(:st AS jsonb), updated_at = now() WHERE id = :id"),
                    {"st": _json(stats), "id": version_id},
                )
            self._run_finish(run_id, "succeeded", {"version_id": version_id, "clean": len(cleaned), "chunks": stats["chunking"]["chunks_total"]})
            version = self.repo.get_version(version_id)
            assert version is not None
            return {"idempotent_replay": False, "version": self._summary(version), "review_summary": stats["review"]}
        except Exception as exc:
            self._run_finish(run_id, "failed", {}, f"{exc.__class__.__name__}: {str(exc)[:500]}")
            raise

    # ------------------------------------------------------------------ review & publish
    def review_queue(self, version_id: int, decision: str | None = None) -> dict[str, Any]:
        version = self.repo.get_version(version_id)
        if not version:
            raise RecoNotFoundError(f"数据集版本不存在：{version_id}", "RECO_DATASET_NOT_FOUND")
        return {
            "version": self._summary(version),
            "summary": review_summary(self.db, version_id),
            "records": list_review_records(self.db, version_id, decision),
        }

    def decide(self, record_id: int, decision: str, reviewer: str, note: str = "") -> dict[str, Any]:
        return decide(self.db, record_id, decision, reviewer, note)

    def apply_suggestions(self, version_id: int, reviewer: str, note: str = "按自动审核建议批量确认") -> dict[str, Any]:
        version = self.repo.get_version(version_id)
        if not version:
            raise RecoNotFoundError(f"数据集版本不存在：{version_id}", "RECO_DATASET_NOT_FOUND")
        return apply_suggestions(self.db, version_id, reviewer, note)

    def publish(self, version_id: int, *, actor: str = "system") -> dict[str, Any]:
        pre = self.repo.get_version(version_id)
        run_id = self._run_start(pre["dataset_type"] if pre else "unknown", "publish", actor)
        try:
            with self.db.engine.begin() as conn:
                version = conn.execute(
                    text("SELECT * FROM reco_dataset_versions WHERE id = :id FOR UPDATE"), {"id": version_id}
                ).mappings().first()
                if not version:
                    raise RecoNotFoundError(f"数据集版本不存在：{version_id}", "RECO_DATASET_NOT_FOUND")
                version = dict(version)
                dataset_type = version["dataset_type"]
                if version["status"] == "published" and version["is_current"]:
                    self._run_finish(run_id, "skipped_already_published", {"version_id": version_id})
                    return {"already_published": True, "version": self._summary(version)}
                if version["status"] not in ("draft", "in_review"):
                    raise RecoConflictError(
                        f"版本 {version['version_tag']} 状态为 {version['status']}，不可发布", "RECO_VERSION_STATE_INVALID"
                    )
                gate = publish_gate(conn, version_id)
                conn.execute(
                    text(
                        "UPDATE reco_dataset_versions SET is_current = FALSE, "
                        "status = CASE WHEN status = 'published' THEN 'archived' ELSE status END, updated_at = now() "
                        "WHERE dataset_type = :t AND is_current = TRUE AND id <> :id"
                    ),
                    {"t": dataset_type, "id": version_id},
                )
                conn.execute(
                    text(
                        "UPDATE reco_dataset_versions SET status = 'published', is_current = TRUE, published_by = :a, "
                        "published_at = :t, updated_at = now() WHERE id = :id"
                    ),
                    {"a": actor[:80], "t": utcnow(), "id": version_id},
                )
                index_meta = self.indexer.rebuild(dataset_type, version_id, actor=actor, conn=conn)
                stats = dict(version["stats"] or {})
                stats["review"] = {**stats.get("review", {}), "final_by_decision": gate["by_decision"]}
                stats["index"] = {"index_version": index_meta["index_version"], "status": "ready", "detail": index_meta["detail"]}
                conn.execute(
                    text("UPDATE reco_dataset_versions SET stats = CAST(:st AS jsonb), updated_at = now() WHERE id = :id"),
                    {"st": _json(stats), "id": version_id},
                )
            updated = self.repo.get_version(version_id)
            assert updated is not None
            self._run_finish(run_id, "succeeded", {"version_id": version_id, "index_version": index_meta["index_version"]})
            return {
                "already_published": False,
                "version": self._summary(updated),
                "index": {"index_version": index_meta["index_version"], "status": "ready", "detail": index_meta["detail"]},
                "review_gate": gate,
            }
        except Exception as exc:
            self._run_finish(run_id, "failed", {}, f"{exc.__class__.__name__}: {str(exc)[:500]}")
            raise

    def rollback(self, dataset_type: str, target_version_id: int, *, actor: str = "system") -> dict[str, Any]:
        run_id = self._run_start(dataset_type, "rollback", actor)
        try:
            with self.db.engine.begin() as conn:
                target = conn.execute(
                    text("SELECT * FROM reco_dataset_versions WHERE id = :id FOR UPDATE"), {"id": target_version_id}
                ).mappings().first()
                if not target:
                    raise RecoNotFoundError(f"数据集版本不存在：{target_version_id}", "RECO_DATASET_NOT_FOUND")
                target = dict(target)
                if target["dataset_type"] != dataset_type:
                    raise RecoValidationError(
                        f"版本 {target_version_id} 属于 {target['dataset_type']}，不能用于 {dataset_type} 回滚",
                        "RECO_ROLLBACK_TYPE_MISMATCH",
                    )
                if target["status"] not in ("published", "archived"):
                    raise RecoConflictError(
                        f"只能回滚到曾经发布过的版本（当前状态：{target['status']}）", "RECO_ROLLBACK_TARGET_INVALID"
                    )
                if target["is_current"] and target["status"] == "published":
                    self._run_finish(run_id, "skipped_already_current", {"version_id": target_version_id})
                    return {"already_current": True, "version": self._summary(target)}
                conn.execute(
                    text(
                        "UPDATE reco_dataset_versions SET is_current = FALSE, "
                        "status = CASE WHEN status = 'published' THEN 'archived' ELSE status END, updated_at = now() "
                        "WHERE dataset_type = :t AND is_current = TRUE AND id <> :id"
                    ),
                    {"t": dataset_type, "id": target_version_id},
                )
                conn.execute(
                    text("UPDATE reco_dataset_versions SET status = 'published', is_current = TRUE, updated_at = now() WHERE id = :id"),
                    {"id": target_version_id},
                )
                index_meta = self.indexer.rebuild(dataset_type, target_version_id, actor=actor, conn=conn)
            updated = self.repo.get_version(target_version_id)
            assert updated is not None
            self._run_finish(run_id, "succeeded", {"version_id": target_version_id, "index_version": index_meta["index_version"]})
            return {"already_current": False, "version": self._summary(updated), "index": {"index_version": index_meta["index_version"], "status": "ready"}}
        except Exception as exc:
            self._run_finish(run_id, "failed", {}, f"{exc.__class__.__name__}: {str(exc)[:500]}")
            raise

    # ------------------------------------------------------------------ detail
    def version_detail(self, version_id: int) -> dict[str, Any]:
        version = self.repo.get_version(version_id)
        if not version:
            raise RecoNotFoundError(f"数据集版本不存在：{version_id}", "RECO_DATASET_NOT_FOUND")
        dataset_type = version["dataset_type"]
        counts = self.repo.product_counts(version_id) if dataset_type == "product" else self.repo.kb_counts(version_id)
        return {
            "version": self._summary(version),
            "review_summary": review_summary(self.db, version_id),
            "counts": counts,
            "index_meta": self.indexer.get_meta(dataset_type),
        }

    def list_versions(self, dataset_type: str | None = None) -> list[dict[str, Any]]:
        return [self._summary(v) for v in self.repo.list_versions(dataset_type)]
