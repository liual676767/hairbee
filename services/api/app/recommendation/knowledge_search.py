"""四大专业知识库混合检索（pgvector 向量 + PostgreSQL 词法 + RRF 融合）。

仅检索当前已发布知识库版本中审核通过的文档/分块；Embedding 不可用或索引缺失时显式降级为词法检索。
"""
from __future__ import annotations

import json
import re
from contextlib import contextmanager
from typing import Any, Iterator

from sqlalchemy import text
from sqlalchemy.exc import OperationalError, ProgrammingError, SQLAlchemyError

from .config import RecoSettings, get_reco_settings
from .constants import (
    CARE_GOAL_LABELS,
    EFFICACY_LABELS,
    FREE_FROM_LABELS,
    HAIR_TYPE_LABELS,
    INGREDIENT_GROUPS,
    KB_CODES,
    KB_LABELS,
    LOCAL_HASH_DEMO_NOTICE,
    SCALP_LABELS,
)
from .embeddings import build_embedder
from .errors import RecoEngineNotReadyError, RecoError, RecoValidationError
from .recall import RRF_K
from .repository import RecoRepository

EXTRA_QUERY_TERMS = (
    "头屑", "去屑", "控油", "蓬松", "舒缓", "敏感", "修护", "染烫", "受损", "掉发", "脱发", "孕期", "哺乳期",
    "防腐剂", "硅油", "香精", "酒精", "水杨酸", "咖啡因", "烟酰胺", "神经酰胺", "泛醇", "氨基酸", "硫酸盐",
    "防脱", "特证", "备案", "注册", "禁用词", "广告法", "功效宣称", "洗头", "护发素", "发膜", "头皮精华",
    "瘙痒", "油性头皮", "干性头皮", "细软", "毛躁", "分叉", "儿童", "过敏", "不良反应", "购买链接",
)


def extract_keywords(query: str, limit: int = 14) -> list[str]:
    q = (query or "").strip()
    if not q:
        return []
    keywords: list[str] = []

    def add(word: str) -> None:
        word = (word or "").strip()
        if word and word not in keywords:
            keywords.append(word)

    vocab: list[str] = []
    vocab.extend(CARE_GOAL_LABELS.values())
    vocab.extend(EFFICACY_LABELS.values())
    vocab.extend(HAIR_TYPE_LABELS.values())
    vocab.extend(SCALP_LABELS.values())
    vocab.extend(FREE_FROM_LABELS.values())
    for group in INGREDIENT_GROUPS.values():
        vocab.append(str(group["label"]))
        vocab.extend(str(s) for s in group["synonyms"])  # type: ignore[union-attr]
        vocab.extend(str(m) for m in group["members"])  # type: ignore[union-attr]
    vocab.extend(EXTRA_QUERY_TERMS)
    # 长词优先，避免“精油”抢先于“植物精油”
    for term in sorted(set(vocab), key=lambda t: (-len(t), t)):
        if len(term) >= 2 and term.lower() in q.lower():
            add(term)
    for token in re.split(r"[\s,，。、；;？?！!]+", q):
        token = token.strip()
        if 2 <= len(token) <= 12:
            add(token)
        if len(keywords) >= limit:
            break
    if not keywords:
        keywords = [q[:40]]
    return keywords[:limit]


class KnowledgeSearchService:
    def __init__(self, repo: RecoRepository, settings: RecoSettings, embedder: Any | None = None) -> None:
        self.repo = repo
        self.settings = settings
        self.embedder = embedder or build_embedder(settings)

    def _current_version(self) -> dict[str, Any]:
        current = self.repo.get_current_version("knowledge")
        if not current:
            raise RecoEngineNotReadyError(
                "知识库尚未发布任何版本，请先执行知识库导入、审核与发布",
                {"dataset_type": "knowledge"},
            )
        return current

    def bases(self) -> dict[str, Any]:
        current = self.repo.get_current_version("knowledge")
        if not current:
            return {"published": False, "bases": [{"kb_code": c, "label": KB_LABELS[c], "documents": 0, "chunks": 0} for c in KB_CODES]}
        docs = self.repo.load_kb_documents(current["id"], approved_only=True)
        chunks = self.repo.load_kb_chunks(current["id"], approved_only=True)
        bases = []
        for code in KB_CODES:
            bases.append(
                {
                    "kb_code": code,
                    "label": KB_LABELS[code],
                    "documents": sum(1 for d in docs if d["kb_code"] == code),
                    "chunks": sum(1 for c in chunks if c["kb_code"] == code),
                }
            )
        return {
            "published": True,
            "dataset": {
                "version_id": current["id"],
                "version_tag": current["version_tag"],
                "published_at": current["published_at"].isoformat() if current.get("published_at") else None,
            },
            "bases": bases,
            "embedding": self.embedder.info.to_dict(),
        }

    def search(self, query: str, *, kb_code: str | None = None, top_k: int | None = None) -> dict[str, Any]:
        query = (query or "").strip()
        if len(query) < 2:
            raise RecoValidationError("检索词至少 2 个字符", "RECO_KB_QUERY_INVALID")
        if kb_code is not None and kb_code not in KB_CODES:
            raise RecoValidationError(f"kb_code 必须为 {list(KB_CODES)} 之一或留空", "RECO_KB_CODE_INVALID")
        top_k = max(1, min(int(top_k or self.settings.default_limit * 2), 20))
        current = self._current_version()
        version_id = current["id"]
        keywords = extract_keywords(query)
        info = self.embedder.info.to_dict()
        candidate_k = max(top_k * 3, 12)

        # 词法召回
        lexical_rows = self.repo.lexical_search_chunks(
            version_id, keywords=keywords, query_text=query, limit=candidate_k, kb_code=kb_code
        )
        lexical_rank = {row["chunk_id"]: (idx + 1, int(row["keyword_hits"])) for idx, row in enumerate(lexical_rows)}

        # 向量召回
        vector_rank: dict[int, tuple[int, float]] = {}
        vector_meta: dict[str, Any] = {
            "used": False,
            "status": "not_attempted",
            "provider": info["provider"],
            "model": info["model"],
            "semantic": info["semantic"],
            "is_demo_vector": info["is_demo_vector"],
            "notice": info["notice"] if info["provider"] == "local_hash" else None,
        }
        degraded = False
        degraded_reasons: list[str] = []
        embedding_count = self._chunk_embedding_count(version_id, info["provider"], info["model"])
        if embedding_count <= 0:
            vector_meta.update({"status": "index_missing_for_embedding_config", "reason": "当前知识库版本没有当前 Embedding 配置的向量索引"})
            degraded = True
            degraded_reasons.append("VECTOR_INDEX_MISSING")
        else:
            try:
                qvec = self.embedder.embed([query])[0]
                vrows = self.repo.vector_search_chunks(
                    version_id, provider=info["provider"], model=info["model"], query_vector=qvec, limit=candidate_k, kb_code=kb_code
                )
                for idx, row in enumerate(vrows):
                    vector_rank[int(row["chunk_id"])] = (idx + 1, float(row["similarity"]))
                vector_meta.update({"used": True, "status": "ok", "returned": len(vrows)})
                if info["provider"] == "local_hash":
                    degraded = True
                    degraded_reasons.append("LOCAL_HASH_DEMO_VECTOR_NON_SEMANTIC")
            except RecoError as exc:
                vector_meta.update({"status": "failed", "reason": f"{exc.error_key}: {exc.message}"})
                degraded = True
                degraded_reasons.append("VECTOR_RECALL_FAILED")

        chunk_ids = sorted(set(lexical_rank) | set(vector_rank))
        rrf: dict[int, float] = {}
        for cid in chunk_ids:
            score = 0.0
            if cid in vector_rank:
                score += 1.0 / (RRF_K + vector_rank[cid][0])
            if cid in lexical_rank:
                score += 1.0 / (RRF_K + lexical_rank[cid][0])
            rrf[cid] = score
        max_rrf = max(rrf.values()) if rrf else 0.0

        chunks = {c["id"]: c for c in self.repo.load_kb_chunks(version_id, approved_only=True)}
        docs = {d["id"]: d for d in self.repo.load_kb_documents(version_id, approved_only=True)}
        ranked = sorted(chunk_ids, key=lambda cid: (-rrf[cid], -vector_rank.get(cid, (10**6, 0))[1], cid))[:top_k]
        results: list[dict[str, Any]] = []
        for cid in ranked:
            chunk = chunks.get(cid)
            if not chunk:
                continue
            doc = docs.get(chunk["document_id"], {})
            results.append(
                {
                    "chunk_id": cid,
                    "doc_uid": chunk["doc_uid"],
                    "kb_code": chunk["kb_code"],
                    "kb_label": KB_LABELS.get(chunk["kb_code"], chunk["kb_code"]),
                    "title": doc.get("title", ""),
                    "section_path": chunk.get("section_path", ""),
                    "content": chunk["content"],
                    "tags": list(doc.get("tags") or []),
                    "source_citation": doc.get("source_citation", ""),
                    "verification_note": doc.get("verification_note", ""),
                    "is_demo": bool(doc.get("is_demo", False)),
                    "rrf_score": round(rrf[cid], 6),
                    "rrf_norm": round(rrf[cid] / max_rrf, 4) if max_rrf > 0 else 0.0,
                    "vector_rank": vector_rank.get(cid, (None, None))[0],
                    "vector_similarity": round(vector_rank[cid][1], 6) if cid in vector_rank else None,
                    "lexical_rank": lexical_rank.get(cid, (None, 0))[0],
                    "keyword_hits": lexical_rank.get(cid, (None, 0))[1],
                    "sources": sorted((["vector"] if cid in vector_rank else []) + (["lexical"] if cid in lexical_rank else [])),
                }
            )

        if not results:
            mode = "no_match"
        elif degraded:
            mode = "lexical_only_degraded" if not vector_rank else "hybrid_degraded"
        else:
            mode = "hybrid"
        return {
            "query": query,
            "kb_code": kb_code,
            "keywords": keywords,
            "top_k": top_k,
            "results": results,
            "retrieval": {
                "mode": mode,
                "degraded": degraded,
                "degraded_reasons": degraded_reasons,
                "notice": LOCAL_HASH_DEMO_NOTICE if info["provider"] == "local_hash" else None,
                "vector": vector_meta,
                "lexical": {
                    "used": True,
                    "method": "PostgreSQL ILIKE 子串匹配 + to_tsvector('simple') GIN",
                    "returned": len(lexical_rows),
                    "candidate_k": candidate_k,
                },
                "fusion": {"method": "RRF", "k": RRF_K, "formula": "score = Σ_source 1/(60 + rank_source)"},
                "embedding": info,
            },
            "dataset": {
                "version_id": version_id,
                "version_tag": current["version_tag"],
                "is_current": True,
            },
            "notice": "知识库条目为项目组整理的通用科普，引用公开法规/共识名称但未逐条附原文链接，不替代医生诊断或法规原文。",
        }

    def _chunk_embedding_count(self, version_id: int, provider: str, model: str) -> int:
        from sqlalchemy import text

        with self.repo.db.engine.connect() as conn:
            return int(
                conn.execute(
                    text(
                        "SELECT COUNT(*)::int FROM reco_kb_chunk_embeddings e JOIN reco_kb_chunks c ON c.id = e.chunk_id "
                        "WHERE c.dataset_version_id = :v AND c.review_status = 'approved' AND e.provider = :p AND e.model = :m"
                    ),
                    {"v": version_id, "p": provider, "m": model},
                ).scalar_one()
            )


# =============================================================================
# 第三阶段分析链路（RAG）接入 reco_kb_* 的统一检索入口（本轮新增，向后兼容）
#
# 冻结契约（docs/round2/INTERFACE_FREEZE.md §2.3、AGENT_D_BRIEF）：
#   * 只读 reco_* 表，不改表结构，不改 `/api/v1/knowledge/*` 契约；
#   * 既有 KnowledgeSearchService 的签名与行为一律不动，这里只新增独立函数；
#   * 只检索「当前已发布知识库版本」中审核通过且启用的文档/分块（published 语义），
#     draft / pending / rejected 一律不返回；
#   * Embedding 未配置真实模型时用 local_hash 词面向量 + ILIKE/全文词法混合，并在返回的
#     retrieval 元信息中明确标注 semantic=false / is_demo_vector=true，不冒充语义检索；
#   * 数据库缺表/连不上时返回 available=false，由调用方（app/ai/knowledge.py）回落内嵌知识库。
# =============================================================================

RAG_RRF_K = 60
RAG_CANDIDATE_MIN = 12


def _kb_tags(value: Any) -> list[str]:
    """reco_kb_documents.tags 是 JSONB，驱动可能返回 list 或 JSON 文本，统一为字符串列表。"""
    if isinstance(value, str):
        try:
            value = json.loads(value)
        except (TypeError, ValueError):
            return [value] if value.strip() else []
    if isinstance(value, (list, tuple)):
        return [str(v) for v in value if str(v).strip()]
    return []


def _like_escape(term: str) -> str:
    return term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def _ngrams(value: str) -> set[str]:
    chars = re.sub(r"[^\u4e00-\u9fffA-Za-z0-9]", "", (value or "").lower())
    if len(chars) < 2:
        return {chars} if chars else set()
    grams = {chars[i : i + 2] for i in range(len(chars) - 1)}
    if len(chars) >= 3:
        grams |= {chars[i : i + 3] for i in range(len(chars) - 2)}
    return grams


def _vector_literal(vector: list[float]) -> str:
    return "[" + ",".join(f"{float(v):.7g}" for v in vector) + "]"


def resolve_published_knowledge_version(conn: Any) -> dict[str, Any] | None:
    """当前已发布（is_current + status=published）的 knowledge 数据集版本；缺失返回 None。"""
    row = conn.execute(
        text(
            "SELECT id, version_tag, embedding_provider, embedding_model, embedding_dim, published_at "
            "FROM reco_dataset_versions "
            "WHERE dataset_type = 'knowledge' AND is_current = TRUE AND status = 'published'"
        )
    ).mappings().first()
    return dict(row) if row else None


def _lexical_chunk_candidates(
    conn: Any, version_id: int, keywords: list[str], query_text: str, limit: int
) -> list[dict[str, Any]]:
    """词法候选：ILIKE（正文/标题/标签）+ to_tsvector('simple')，仅已发布版本中审核通过分块。

    候选排序必须是「关键词命中数优先」而不是主键顺序——否则分块数超过 candidate_k 时，
    只有排在前面的老文档会进入候选集，后来导入/审核的资料永远召回不到（实测坑）。
    """
    patterns = [f"%{_like_escape(k)}%" for k in keywords if k.strip()][:20]
    params: dict[str, Any] = {"v": int(version_id), "k": int(limit), "q": (query_text or "")[:300]}
    where = (
        "WHERE c.dataset_version_id = :v AND d.dataset_version_id = :v "
        "AND c.review_status = 'approved' AND c.is_active = TRUE "
        "AND d.review_status = 'approved' AND d.is_active = TRUE"
    )
    fts = (
        "(c.search_vector @@ plainto_tsquery('simple', :q) "
        "OR to_tsvector('simple', coalesce(d.title, '') || ' ' || coalesce(CAST(d.tags AS text), '')) "
        "   @@ plainto_tsquery('simple', :q))"
    )
    if patterns:
        params["patterns"] = patterns
        hits_expr = (
            "(SELECT COUNT(*)::int FROM unnest(CAST(:patterns AS text[])) AS pat WHERE ("
            "coalesce(c.content, '') ILIKE pat OR coalesce(d.title, '') ILIKE pat "
            "OR coalesce(CAST(d.tags AS text), '') ILIKE pat))"
        )
        match = (
            "(c.content ILIKE ANY(CAST(:patterns AS text[])) "
            "OR d.title ILIKE ANY(CAST(:patterns AS text[])) "
            "OR CAST(d.tags AS text) ILIKE ANY(CAST(:patterns AS text[])) "
            "OR " + fts + ")"
        )
    else:
        hits_expr = "0"
        match = fts
    rows = conn.execute(
        text(
            "SELECT c.id AS chunk_id, c.document_id, c.doc_uid, c.kb_code, c.section_path, c.content, "
            "       d.title AS title, d.tags AS tags, d.source_citation, d.verification_note, d.is_demo, "
            f"       {hits_expr} AS kw_hits "
            "FROM reco_kb_chunks c JOIN reco_kb_documents d ON d.id = c.document_id "
            f"{where} AND {match} ORDER BY kw_hits DESC, c.id LIMIT :k"
        ),
        params,
    ).mappings().all()
    return [dict(r) for r in rows]


def _lexical_score(row: dict[str, Any], keywords: list[str], query_grams: set[str]) -> float:
    """词法相关度：标签命中 3 分（与内嵌知识库口径一致）、标题 4 分、正文 2 分 + 字符 n-gram 覆盖率。"""
    title = str(row.get("title") or "")
    tags = _kb_tags(row.get("tags"))
    body = f"{title} {' '.join(tags)} {row.get('content') or ''}"
    lowered_body = body.lower()
    lowered_title = title.lower()
    lowered_tags = [t.lower() for t in tags]
    score = 0.0
    for keyword in keywords:
        k = str(keyword).strip().lower()
        if len(k) < 2:
            continue
        if any(k in tag for tag in lowered_tags):
            score += 3.0
        if k in lowered_title:
            score += 4.0
        elif k in lowered_body:
            score += 2.0
    title_grams = _ngrams(title)
    body_grams = _ngrams(body)
    score += 4.0 * (len(query_grams & title_grams) / max(1, len(title_grams)))
    score += 2.0 * (len(query_grams & body_grams) / max(1, len(body_grams)))
    return score


def _vector_chunk_candidates(
    conn: Any, version_id: int, query_vector: list[float], provider: str, model: str, limit: int
) -> list[dict[str, Any]]:
    rows = conn.execute(
        text(
            "SELECT c.id AS chunk_id, 1 - (e.embedding <=> CAST(:qvec AS vector)) AS similarity "
            "FROM reco_kb_chunk_embeddings e "
            "JOIN reco_kb_chunks c ON c.id = e.chunk_id "
            "JOIN reco_kb_documents d ON d.id = c.document_id "
            "WHERE c.dataset_version_id = :v AND d.dataset_version_id = :v "
            "AND c.review_status = 'approved' AND c.is_active = TRUE "
            "AND d.review_status = 'approved' AND d.is_active = TRUE "
            "AND e.provider = :p AND e.model = :m "
            "ORDER BY e.embedding <=> CAST(:qvec AS vector) LIMIT :k"
        ),
        {"v": int(version_id), "p": provider, "m": model, "qvec": _vector_literal(query_vector), "k": int(limit)},
    ).mappings().all()
    return [{"chunk_id": int(r["chunk_id"]), "similarity": float(r["similarity"])} for r in rows]


def _fetch_chunk_rows(conn: Any, chunk_ids: list[int]) -> dict[int, dict[str, Any]]:
    if not chunk_ids:
        return {}
    rows = conn.execute(
        text(
            "SELECT c.id AS chunk_id, c.document_id, c.doc_uid, c.kb_code, c.section_path, c.content, "
            "       d.title AS title, d.tags AS tags, d.source_citation, d.verification_note, d.is_demo "
            "FROM reco_kb_chunks c JOIN reco_kb_documents d ON d.id = c.document_id "
            "WHERE c.id = ANY(CAST(:ids AS bigint[]))"
        ),
        {"ids": [int(c) for c in chunk_ids]},
    ).mappings().all()
    return {int(r["chunk_id"]): dict(r) for r in rows}


def _resolve_rag_embedder(settings: RecoSettings) -> tuple[Any, bool]:
    """返回 (embedder, forced_local_hash)。真实 Embedding 未配置时显式退回 local_hash 并标记 demo。"""
    provider = (settings.embedding_provider or "").strip().lower()
    if provider == "openai_compatible" and (settings.embedding_api_key or "").strip():
        return build_embedder(settings), False
    return build_embedder(settings.model_copy(update={"embedding_provider": "local_hash"})), True


@contextmanager
def _rag_connection(
    *, engine: Any | None, session_factory: Any | None, settings: RecoSettings | None = None
) -> Iterator[Any]:
    """优先用调用方 engine，其次 session_factory（取其连接），都没有则按 settings.database_url 临时连接。

    只读使用、用完即关；不提交任何事务，也不缓存连接。
    """
    if engine is not None:
        with engine.connect() as conn:
            yield conn
        return
    if session_factory is not None:
        session = session_factory()
        try:
            yield session.connection()
        finally:
            session.close()
        return
    if settings is None:
        raise RecoValidationError("search_published_knowledge 需要 engine / session_factory / settings 之一", "RECO_DB_CONN_MISSING")
    from sqlalchemy import create_engine

    temp_engine = create_engine(
        settings.database_url,
        pool_pre_ping=True,
        connect_args={"connect_timeout": 5, "options": "-c statement_timeout=5000"},
        future=True,
    )
    try:
        with temp_engine.connect() as conn:
            yield conn
    finally:
        temp_engine.dispose()


def search_published_knowledge(
    *,
    query: str,
    limit: int = 4,
    settings: RecoSettings | None = None,
    engine: Any | None = None,
    session_factory: Any | None = None,
) -> dict[str, Any]:
    """分析链路统一检索：只读 reco_kb_* 已发布数据，词法 + 向量 RRF 融合。

    返回结构（数据库缺表/连不上时 available=False，由调用方降级到内嵌知识库）：
      {
        "available": bool,
        "version": {"version_id", "version_tag"} | None,
        "mode": "hybrid" | "hybrid_degraded" | "lexical_only_degraded" | "no_match"
                | "no_published_knowledge" | "reco_kb_unavailable" | "query_too_short",
        "degraded": bool,
        "degraded_reasons": [...],
        "results": [{chunk_id, document_id, doc_uid, kb_code, kb_label, title, section_path, content,
                     tags, source_citation, verification_note, is_demo, score, vector_similarity,
                     keyword_hits, lexical_rank, sources, evidence{...}}],
        "retrieval": {"vector", "lexical", "fusion", "embedding"},
      }
    """
    settings = settings or get_reco_settings()
    query = (query or "").strip()
    base: dict[str, Any] = {
        "available": False,
        "version": None,
        "mode": "no_published_knowledge",
        "degraded": False,
        "degraded_reasons": [],
        "results": [],
        "retrieval": {
            "vector": {"used": False, "status": "not_attempted"},
            "lexical": {"used": False, "returned": 0},
            "fusion": {"method": "RRF", "k": RRF_K},
        },
    }
    if len(query) < 2:
        base["mode"] = "query_too_short"
        return base

    try:
        embedder, forced_local_hash = _resolve_rag_embedder(settings)
        info = embedder.info.to_dict()
        with _rag_connection(engine=engine, session_factory=session_factory, settings=settings) as conn:
            version = resolve_published_knowledge_version(conn)
            if not version:
                base["mode"] = "no_published_knowledge"
                return base
            version_id = int(version["id"])
            base["available"] = True
            base["version"] = {"version_id": version_id, "version_tag": version["version_tag"]}
            base["retrieval"]["embedding"] = info

            keywords = extract_keywords(query)
            query_grams = _ngrams(query)
            candidate_k = max(int(limit) * 4, RAG_CANDIDATE_MIN)
            degraded_reasons: list[str] = []
            if forced_local_hash:
                degraded_reasons.append("EMBEDDING_NOT_CONFIGURED_LOCAL_HASH_DEMO")

            lexical_rows = _lexical_chunk_candidates(conn, version_id, keywords, query, candidate_k)
            scored = sorted(
                ((_lexical_score(r, keywords, query_grams), r) for r in lexical_rows),
                key=lambda item: (-item[0], int(item[1]["chunk_id"])),
            )
            scored = [item for item in scored if item[0] > 0][:candidate_k]
            lexical_rank = {
                int(row["chunk_id"]): (idx + 1, round(score, 6)) for idx, (score, row) in enumerate(scored)
            }
            base["retrieval"]["lexical"] = {
                "used": True,
                "method": "PostgreSQL ILIKE（正文/标题/标签）+ to_tsvector('simple')",
                "returned": len(lexical_rank),
                "candidate_k": candidate_k,
            }

            vector_rank: dict[int, tuple[int, float]] = {}
            indexed = int(
                conn.execute(
                    text(
                        "SELECT COUNT(*)::int FROM reco_kb_chunk_embeddings e "
                        "JOIN reco_kb_chunks c ON c.id = e.chunk_id "
                        "WHERE c.dataset_version_id = :v AND c.review_status = 'approved' AND c.is_active = TRUE "
                        "  AND e.provider = :p AND e.model = :m"
                    ),
                    {"v": version_id, "p": info["provider"], "m": info["model"]},
                ).scalar_one()
            )
            if indexed <= 0:
                base["retrieval"]["vector"] = {
                    "used": False,
                    "status": "index_missing_for_embedding_config",
                    "provider": info["provider"],
                    "model": info["model"],
                }
                degraded_reasons.append("VECTOR_INDEX_MISSING")
            else:
                try:
                    qvec = embedder.embed([query])[0]
                    vrows = _vector_chunk_candidates(
                        conn, version_id, qvec, info["provider"], info["model"], candidate_k
                    )
                    vector_rank = {int(r["chunk_id"]): (idx + 1, r["similarity"]) for idx, r in enumerate(vrows)}
                    base["retrieval"]["vector"] = {
                        "used": True,
                        "status": "ok",
                        "provider": info["provider"],
                        "model": info["model"],
                        "semantic": info["semantic"],
                        "is_demo_vector": info["is_demo_vector"],
                        "returned": len(vector_rank),
                    }
                    if info["provider"] == "local_hash":
                        degraded_reasons.append("LOCAL_HASH_DEMO_VECTOR_NON_SEMANTIC")
                except (RecoError, ValueError, SQLAlchemyError) as exc:
                    key = getattr(exc, "error_key", None) or exc.__class__.__name__
                    base["retrieval"]["vector"] = {
                        "used": False,
                        "status": "failed",
                        "reason": f"{key}: {exc}"[:300],
                    }
                    degraded_reasons.append("VECTOR_RECALL_FAILED")

            chunk_ids = sorted(set(lexical_rank) | set(vector_rank))
            if not chunk_ids:
                base["mode"] = "no_match"
                base["degraded"] = bool(degraded_reasons)
                base["degraded_reasons"] = degraded_reasons
                return base

            rrf: dict[int, float] = {}
            for cid in chunk_ids:
                score = 0.0
                if cid in vector_rank:
                    score += 1.0 / (RRF_K + vector_rank[cid][0])
                if cid in lexical_rank:
                    score += 1.0 / (RRF_K + lexical_rank[cid][0])
                rrf[cid] = score
            max_rrf = max(rrf.values()) or 0.0
            ranked = sorted(
                chunk_ids, key=lambda cid: (-rrf[cid], -vector_rank.get(cid, (10**6, 0.0))[1], cid)
            )
            rows_by_chunk = _fetch_chunk_rows(conn, ranked)

            seen_docs: set[str] = set()
            results: list[dict[str, Any]] = []
            for cid in ranked:
                row = rows_by_chunk.get(cid)
                if row is None:
                    continue
                doc_uid = str(row.get("doc_uid") or f"reco-kb-{cid}")
                if doc_uid in seen_docs:  # 同一文档只取最贴合的一个分块，避免占满引用名额
                    continue
                seen_docs.add(doc_uid)
                kb_code = str(row.get("kb_code") or "")
                title = str(row.get("title") or doc_uid)
                results.append(
                    {
                        "chunk_id": cid,
                        "document_id": int(row["document_id"]),
                        "doc_uid": doc_uid,
                        "kb_code": kb_code,
                        "kb_label": KB_LABELS.get(kb_code, kb_code),
                        "title": title,
                        "section_path": str(row.get("section_path") or ""),
                        "content": str(row.get("content") or ""),
                        "tags": _kb_tags(row.get("tags")),
                        "source_citation": str(row.get("source_citation") or ""),
                        "verification_note": str(row.get("verification_note") or ""),
                        "is_demo": bool(row.get("is_demo")),
                        "score": round(rrf[cid] / max_rrf, 6) if max_rrf > 0 else 0.0,
                        "vector_similarity": round(vector_rank[cid][1], 6) if cid in vector_rank else None,
                        "keyword_hits": lexical_rank.get(cid, (None, 0.0))[1],
                        "lexical_rank": lexical_rank.get(cid, (None, 0.0))[0],
                        "sources": sorted(
                            (["vector"] if cid in vector_rank else []) + (["lexical"] if cid in lexical_rank else [])
                        ),
                        "evidence": {
                            "document_id": int(row["document_id"]),
                            "doc_id": doc_uid,
                            "title": title,
                            "kbase": kb_code,
                            "kbase_label": KB_LABELS.get(kb_code, kb_code),
                            "section_path": str(row.get("section_path") or ""),
                            "source_citation": str(row.get("source_citation") or ""),
                            "version_id": version_id,
                            "version_tag": version["version_tag"],
                        },
                    }
                )
                if len(results) >= int(limit):
                    break

            if not results:
                mode = "no_match"
            elif vector_rank:
                mode = "hybrid" if not degraded_reasons else "hybrid_degraded"
            else:
                mode = "lexical_only_degraded"
            base.update(
                {
                    "mode": mode,
                    "degraded": bool(degraded_reasons),
                    "degraded_reasons": degraded_reasons,
                    "results": results,
                }
            )
            return base
    except (SQLAlchemyError, ProgrammingError, OperationalError) as exc:  # 缺表/连不上 → 调用方降级
        base["mode"] = "reco_kb_unavailable"
        base["reason"] = f"{exc.__class__.__name__}: {str(exc)[:200]}"
        return base
