"""混合召回：pgvector 向量召回 + PostgreSQL 词法召回，RRF 融合。

说明：
  * 向量召回通过 `ORDER BY embedding <=> query::vector LIMIT k` 走 pgvector 余弦距离（HNSW 索引）；
    当 Embedding 为 local_hash 时，向量只反映字面 n-gram 重合（semantic=false），meta 中明确标注；
  * 词法召回使用 PostgreSQL 内置 ILIKE 子串匹配 + to_tsvector('simple') GIN 索引，不依赖额外分词扩展；
  * 两路召回都限定在 `allowed_ids`（已通过硬规则过滤的商品）内，且只读取当前已发布版本中审核通过的数据；
  * Embedding 服务不可用或索引缺失时显式降级为纯词法召回（degraded=true），不伪造向量结果。
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from .config import RecoSettings
from .constants import (
    CARE_GOAL_LABELS,
    DANDRUFF_LABELS,
    HAIR_TYPE_LABELS,
    LOCAL_HASH_DEMO_NOTICE,
    SCALP_LABELS,
)
from .embeddings import build_embedder
from .errors import RecoError
from .repository import RecoRepository
from .schemas import UserProfile

RRF_K = 60
GOAL_EXPANSIONS: dict[str, list[str]] = {
    "oil_control": ["控油", "清爽", "油性头皮"],
    "anti_dandruff": ["去屑", "头屑", "头皮屑"],
    "hair_loss_care": ["掉发", "发根", "强韧", "头皮护理"],
    "hairline": ["发际线", "发缝", "发根"],
    "volume": ["蓬松", "丰盈", "扁塌", "发根"],
    "repair_damage": ["修护", "受损", "染烫", "毛躁"],
    "scalp_soothing": ["舒缓", "敏感", "瘙痒", "头皮"],
}
HAIR_TYPE_WORDS: dict[str, list[str]] = {
    "straight_fine": ["细软", "蓬松"],
    "straight_medium": ["中等发质", "柔顺"],
    "straight_coarse": ["粗硬", "柔顺"],
    "wavy": ["波浪", "卷发"],
    "curly": ["卷发", "毛躁"],
    "coily": ["小卷", "卷发"],
}
SCALP_WORDS: dict[str, list[str]] = {
    "very_oily": ["油性头皮", "控油", "清爽"],
    "oily": ["油性头皮", "控油", "清爽"],
    "normal": ["中性头皮"],
    "dry": ["干性头皮", "保湿"],
    "unsure": [],
}


@dataclass
class RecallCandidate:
    product_id: str
    vector_rank: int | None = None
    vector_score: float | None = None
    lexical_rank: int | None = None
    lexical_score: float | None = None
    keyword_hits: int = 0
    rrf_score: float = 0.0
    rrf_norm: float = 0.0
    sources: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "vector_rank": self.vector_rank,
            "vector_score": round(self.vector_score, 6) if self.vector_score is not None else None,
            "lexical_rank": self.lexical_rank,
            "lexical_score": self.lexical_score,
            "keyword_hits": self.keyword_hits,
            "rrf_score": round(self.rrf_score, 6),
            "rrf_norm": round(self.rrf_norm, 4),
            "sources": list(self.sources),
        }


def _split_note_terms(text: str, limit: int = 8) -> list[str]:
    import re

    parts = re.split(r"[,，、。；;.\s/]+", text or "")
    out: list[str] = []
    for part in parts:
        token = part.strip()
        if 2 <= len(token) <= 16 and token not in out:
            out.append(token)
        if len(out) >= limit:
            break
    return out


def build_profile_query(profile: UserProfile) -> dict[str, Any]:
    """把用户画像转换为检索查询（关键词按优先级排序，同时用于向量与词法召回）。"""
    keywords: list[str] = []

    def add(*words: str) -> None:
        for w in words:
            w = (w or "").strip()
            if w and w not in keywords:
                keywords.append(w)

    explicit_goals = [g for g in (profile.care_goals or []) if g in CARE_GOAL_LABELS]
    for goal in explicit_goals:
        add(CARE_GOAL_LABELS[goal])
        add(*GOAL_EXPANSIONS.get(goal, []))

    # 由画像信号派生的检索词（仅用于召回，不改变用户显式 goals）
    if (profile.scalp_oiliness or "") in SCALP_WORDS:
        add(*SCALP_WORDS[profile.scalp_oiliness])  # type: ignore[index]
    if profile.hair_type in HAIR_TYPE_WORDS:
        add(HAIR_TYPE_LABELS[profile.hair_type], *HAIR_TYPE_WORDS[profile.hair_type])  # type: ignore[index]
    if (profile.dandruff or "none") != "none":
        add(DANDRUFF_LABELS.get(profile.dandruff or "", "头屑"), "去屑", "头屑")
    if (profile.scalp_itching or "none") in ("occasional", "frequent"):
        add("瘙痒", "舒缓")
    if (profile.scalp_sensitivity or "none") in ("mild", "high"):
        add("敏感", "舒缓")
    if (profile.hair_loss or "none") in ("50_to_100", "over_100", "unsure"):
        add("掉发", "发根", "头皮精华")
    if any(t in ("dye", "perm", "bleach", "relaxer") for t in (profile.chemical_treatment or [])):
        add("染烫", "受损", "修护")
    if (profile.fragrance_preference or "") == "fragrance_free":
        add("无香精")
    for ing in profile.preferred_ingredients or []:
        add(ing)
    add(*_split_note_terms(profile.notes))
    add(*_split_note_terms(profile.diagnosis_notes))

    keywords = keywords[:28]
    query_text = " ".join(keywords)
    if profile.notes.strip():
        query_text = (query_text + " " + profile.notes.strip()).strip()
    return {"query_text": query_text or "头皮护理", "keywords": keywords}


class RecallService:
    def __init__(self, repo: RecoRepository, embedder: Any | None, settings: RecoSettings) -> None:
        self.repo = repo
        self.embedder = embedder or build_embedder(settings)
        self.settings = settings

    def recall_products(
        self,
        version_id: int,
        allowed_ids: list[str],
        profile: UserProfile,
        *,
        vector_k: int | None = None,
        lexical_k: int | None = None,
    ) -> tuple[dict[str, RecallCandidate], dict[str, Any]]:
        vector_k = vector_k or self.settings.recall_vector_k
        lexical_k = lexical_k or self.settings.recall_lexical_k
        query = build_profile_query(profile)
        info = self.embedder.info.to_dict()

        candidates: dict[str, RecallCandidate] = {}
        meta: dict[str, Any] = {
            "query": query,
            "vector": {
                "used": False,
                "status": "not_attempted",
                "provider": info["provider"],
                "model": info["model"],
                "semantic": info["semantic"],
                "is_demo_vector": info["is_demo_vector"],
                "notice": info["notice"],
                "requested_k": vector_k,
                "returned": 0,
            },
            "lexical": {
                "used": False,
                "status": "not_attempted",
                "method": "PostgreSQL ILIKE 子串匹配 + to_tsvector('simple') GIN",
                "requested_k": lexical_k,
                "returned": 0,
            },
            "fusion": {"method": "RRF", "k": RRF_K, "formula": "score = Σ_source 1/(60 + rank_source)", "normalization": "按本轮候选最高 RRF 分值归一到 [0,1]"},
            "recalled": 0,
            "allowed": len(allowed_ids),
            "not_recalled": [],
            "degraded": False,
            "degraded_reasons": [],
            "embedding": info,
        }
        if not allowed_ids:
            meta["not_recalled"] = []
            return candidates, meta

        # ---------------- 词法召回 ----------------
        lexical_rows = self.repo.lexical_search_products(
            version_id, keywords=query["keywords"], query_text=query["query_text"], limit=lexical_k, allowed_ids=allowed_ids
        )
        hit_target = max(1, min(6, len(query["keywords"])))
        for rank, row in enumerate(lexical_rows, start=1):
            c = candidates.setdefault(row["product_id"], RecallCandidate(product_id=row["product_id"]))
            c.lexical_rank = rank
            c.keyword_hits = int(row.get("keyword_hits") or 0)
            c.lexical_score = round(min(1.0, c.keyword_hits / hit_target), 4)
            c.sources.append("lexical")
        meta["lexical"].update({"used": True, "status": "ok", "returned": len(lexical_rows)})

        # ---------------- 向量召回 ----------------
        existing = self.repo.count_embeddings(version_id, info["provider"], info["model"])
        if existing <= 0:
            meta["vector"].update(
                {
                    "status": "index_missing_for_embedding_config",
                    "reason": (
                        f"当前版本没有 {info['provider']}/{info['model']} 的向量索引"
                        "（可能需要用当前 Embedding 配置重新导入/向量化数据集）"
                    ),
                }
            )
            meta["degraded"] = True
            meta["degraded_reasons"].append("VECTOR_INDEX_MISSING")
        else:
            try:
                vectors = self.embedder.embed([query["query_text"]])
                qvec = vectors[0]
                vector_rows = self.repo.vector_search_products(
                    version_id,
                    provider=info["provider"],
                    model=info["model"],
                    query_vector=qvec,
                    limit=vector_k,
                    allowed_ids=allowed_ids,
                )
                for rank, row in enumerate(vector_rows, start=1):
                    c = candidates.setdefault(row["product_id"], RecallCandidate(product_id=row["product_id"]))
                    c.vector_rank = rank
                    c.vector_score = round(float(row["similarity"]), 6)
                    c.sources.append("vector")
                meta["vector"].update(
                    {
                        "used": True,
                        "status": "ok",
                        "returned": len(vector_rows),
                        "top_similarity": round(float(vector_rows[0]["similarity"]), 6) if vector_rows else None,
                        "remark": (
                            "local_hash 向量为字符 n-gram 特征哈希：仅衡量字面重合，用于离线演示与单元测试"
                            if info["provider"] == "local_hash"
                            else "真实 Embedding 模型余弦相似度"
                        ),
                    }
                )
                if info["provider"] == "local_hash":
                    meta["degraded"] = True
                    meta["degraded_reasons"].append("LOCAL_HASH_DEMO_VECTOR_NON_SEMANTIC")
            except RecoError as exc:
                meta["vector"].update({"status": "failed", "reason": f"{exc.error_key}: {exc.message}"})
                meta["degraded"] = True
                meta["degraded_reasons"].append("VECTOR_RECALL_FAILED")
            except Exception as exc:  # pragma: no cover - 防御未知异常
                meta["vector"].update({"status": "failed", "reason": f"{exc.__class__.__name__}: {str(exc)[:160]}"})
                meta["degraded"] = True
                meta["degraded_reasons"].append("VECTOR_RECALL_FAILED")

        # ---------------- RRF 融合 ----------------
        max_rrf = 0.0
        for c in candidates.values():
            rrf = 0.0
            if c.vector_rank is not None:
                rrf += 1.0 / (RRF_K + c.vector_rank)
            if c.lexical_rank is not None:
                rrf += 1.0 / (RRF_K + c.lexical_rank)
            c.rrf_score = rrf
            max_rrf = max(max_rrf, rrf)
        for c in candidates.values():
            c.rrf_norm = round(c.rrf_score / max_rrf, 4) if max_rrf > 0 else 0.0
            c.sources = sorted(c.sources)

        allowed_set = set(allowed_ids)
        recalled_set = set(candidates)
        meta["recalled"] = len(candidates)
        meta["not_recalled"] = [pid for pid in allowed_ids if pid not in recalled_set and pid in allowed_set]
        meta["vector"]["notice"] = LOCAL_HASH_DEMO_NOTICE if info["provider"] == "local_hash" else None
        meta["grade"] = "演示/降级（非语义向量）" if meta["degraded"] else "生产（真实语义向量 + 词法混合）"
        return candidates, meta
