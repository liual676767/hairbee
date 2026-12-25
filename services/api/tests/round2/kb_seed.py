"""tests/round2 知识库种子数据构造器（仅测试用，按 reco 迁移的真实 schema 写入）。

所有文本都是为验证检索链路而编写的测试种子，不是专家知识，也不进入生产数据；
测试数据的标题/正文里带明确标记，避免被误当作真实知识引用。
"""
from __future__ import annotations

import hashlib
import json
from typing import Any

from sqlalchemy import text

KB_LABEL_CARE = "洗护方法与功效证据知识库"
LOCAL_HASH_PROVIDER = "local_hash"
LOCAL_HASH_MODEL = "hash-ngram-1024-v1"
SEED_NOTICE = "（round2 测试种子，非真实专家知识）"


def sha256_text(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def vector_literal(vector: list[float]) -> str:
    return "[" + ",".join(f"{float(v):.7g}" for v in vector) + "]"


def seed_knowledge_version(
    engine: Any,
    *,
    version_tag: str,
    status: str = "published",
    is_current: bool = True,
    use_local_hash: bool = True,
) -> int:
    """写入一个 knowledge 数据集版本；status=draft 用于验证「未发布不命中」。"""
    with engine.begin() as conn:
        return int(
            conn.execute(
                text(
                    "INSERT INTO reco_dataset_versions (dataset_type, version_tag, status, is_current, checksum, "
                    "embedding_provider, embedding_model, embedding_dim, embedding_is_demo) "
                    "VALUES ('knowledge', :tag, :status, :current, :checksum, :p, :m, 1024, TRUE) RETURNING id"
                ),
                {
                    "tag": version_tag,
                    "status": status,
                    "current": is_current,
                    "checksum": sha256_text(version_tag),
                    "p": LOCAL_HASH_PROVIDER if use_local_hash else "openai_compatible",
                    "m": LOCAL_HASH_MODEL if use_local_hash else "text-embedding-v3",
                },
            ).scalar_one()
        )


def seed_kb_document(
    engine: Any,
    *,
    version_id: int,
    doc_uid: str,
    title: str,
    content: str,
    tags: list[str] | None = None,
    kb_code: str = "care_routine",
    review_status: str = "approved",
    doc_active: bool = True,
    chunk_review_status: str | None = None,
    chunk_active: bool = True,
    with_embedding: bool = True,
    section: str = "测试章节",
    extra_chunks: int = 0,
) -> dict[str, int]:
    """种一篇知识文档 + 一个分块（可选 local_hash 向量），返回 {document_id, chunk_id}。

    extra_chunks>0 时在同一文档下追加额外分块（用于验证「同文档只占一个引用名额」）。
    """
    from app.recommendation.embeddings import LocalHashEmbedder

    tags = list(tags or [])
    chunk_review_status = chunk_review_status or review_status
    with engine.begin() as conn:
        doc_id = int(
            conn.execute(
                text(
                    "INSERT INTO reco_kb_documents (dataset_version_id, doc_uid, kb_code, title, section, tags, content, "
                    "source_type, source_citation, content_origin, verification_note, is_demo, review_status, is_active, "
                    "content_hash) VALUES (:v, :uid, :kb, :title, :section, CAST(:tags AS jsonb), :content, "
                    "'curated_general_knowledge', :citation, 'project_curated', :note, FALSE, :review, :active, :hash) "
                    "RETURNING id"
                ),
                {
                    "v": version_id,
                    "uid": doc_uid,
                    "kb": kb_code,
                    "title": title,
                    "section": section,
                    "tags": json.dumps(tags, ensure_ascii=False),
                    "content": content,
                    "citation": "round2 测试种子引用占位",
                    "note": "自动化测试种子数据，不构成专家知识",
                    "review": review_status,
                    "active": doc_active,
                    "hash": sha256_text(doc_uid + title + content),
                },
            ).scalar_one()
        )
        search_text = f"{KB_LABEL_CARE} {title} {section} {' '.join(tags)} {content}"
        chunk_id = int(
            conn.execute(
                text(
                    "INSERT INTO reco_kb_chunks (document_id, dataset_version_id, kb_code, doc_uid, chunk_index, "
                    "section_path, content, char_count, content_hash, review_status, is_active, search_text, search_vector) "
                    "VALUES (:doc, :v, :kb, :uid, 0, :sp, :content, :chars, :hash, :review, :active, :search_text, "
                    "to_tsvector('simple', :fts)) RETURNING id"
                ),
                {
                    "doc": doc_id,
                    "v": version_id,
                    "kb": kb_code,
                    "uid": doc_uid,
                    "sp": f"{title} > {section}",
                    "content": content,
                    "chars": len(content),
                    "hash": sha256_text(content),
                    "review": chunk_review_status,
                    "active": chunk_active,
                    "search_text": search_text,
                    "fts": f"{title} {' '.join(tags)} {content}",
                },
            ).scalar_one()
        )
        if with_embedding:
            vec = LocalHashEmbedder(1024).embed([search_text])[0]
            conn.execute(
                text(
                    "INSERT INTO reco_kb_chunk_embeddings (chunk_id, provider, model, dimension, is_demo_vector, "
                    "semantic, content_hash, embedding) VALUES (:cid, :p, :m, 1024, TRUE, FALSE, :hash, "
                    "CAST(:vec AS vector))"
                ),
                {
                    "cid": chunk_id,
                    "p": LOCAL_HASH_PROVIDER,
                    "m": LOCAL_HASH_MODEL,
                    "hash": sha256_text(search_text),
                    "vec": vector_literal(vec),
                },
            )
        for extra in range(1, int(extra_chunks) + 1):
            extra_content = f"{content}（同一文档的附加分块 {extra}）"
            extra_search = f"{KB_LABEL_CARE} {title} {section} {' '.join(tags)} {extra_content}"
            extra_chunk_id = int(
                conn.execute(
                    text(
                        "INSERT INTO reco_kb_chunks (document_id, dataset_version_id, kb_code, doc_uid, chunk_index, "
                        "section_path, content, char_count, content_hash, review_status, is_active, search_text, search_vector) "
                        "VALUES (:doc, :v, :kb, :uid, :idx, :sp, :content, :chars, :hash, :review, :active, :search_text, "
                        "to_tsvector('simple', :fts)) RETURNING id"
                    ),
                    {
                        "doc": doc_id,
                        "v": version_id,
                        "kb": kb_code,
                        "uid": doc_uid,
                        "idx": extra,
                        "sp": f"{title} > {section} > 分块 {extra}",
                        "content": extra_content,
                        "chars": len(extra_content),
                        "hash": sha256_text(extra_content),
                        "review": chunk_review_status,
                        "active": chunk_active,
                        "search_text": extra_search,
                        "fts": f"{title} {' '.join(tags)} {extra_content}",
                    },
                ).scalar_one()
            )
            if with_embedding:
                extra_vec = LocalHashEmbedder(1024).embed([extra_search])[0]
                conn.execute(
                    text(
                        "INSERT INTO reco_kb_chunk_embeddings (chunk_id, provider, model, dimension, is_demo_vector, "
                        "semantic, content_hash, embedding) VALUES (:cid, :p, :m, 1024, TRUE, FALSE, :hash, "
                        "CAST(:vec AS vector))"
                    ),
                    {
                        "cid": extra_chunk_id,
                        "p": LOCAL_HASH_PROVIDER,
                        "m": LOCAL_HASH_MODEL,
                        "hash": sha256_text(extra_search),
                        "vec": vector_literal(extra_vec),
                    },
                )
    return {"document_id": doc_id, "chunk_id": chunk_id}


def seed_embedded_chunk(engine: Any, doc: dict[str, Any]) -> None:
    """写入第三阶段 knowledge_chunks（内嵌 KNOWLEDGE_DOCS 的降级存储），不带向量。"""
    with engine.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO knowledge_chunks (id, title, tags, content, embedding, embedding_model, updated_at) "
                "VALUES (:id, :title, CAST(:tags AS jsonb), :content, NULL, NULL, now())"
            ),
            {
                "id": doc["id"],
                "title": doc["title"],
                "tags": json.dumps(list(doc["tags"]), ensure_ascii=False),
                "content": doc["content"],
            },
        )
