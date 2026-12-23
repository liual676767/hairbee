"""四大专业知识库混合检索（pgvector 向量 + PostgreSQL 词法 + RRF 融合）。

仅检索当前已发布知识库版本中审核通过的文档/分块；Embedding 不可用或索引缺失时显式降级为词法检索。
"""
from __future__ import annotations

import re
from typing import Any

from .config import RecoSettings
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
