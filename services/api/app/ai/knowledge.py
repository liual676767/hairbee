"""发小蜜护理知识库与检索（PostgreSQL + pgvector）。

检索优先级（本轮知识库统一，见 docs/round2/D_REPORT.md）：

1. **权威库优先**：`reco_kb_chunks JOIN reco_kb_documents`（仅当前已发布知识库版本 + 已审核 + 启用），
   Embedding 可用时走向量余弦、否则走本地哈希向量 + 词法混合（复用
   `app.recommendation.knowledge_search.search_published_knowledge`），结果带 `evidence`
   （reco_kb_documents 的 id / doc_uid / title / kb_code）与版本信息。
2. **内嵌降级**：权威库不可用（缺表 / 无已发布版本 / 无命中 / 查询异常）时，回落到第三阶段内嵌
   `KNOWLEDGE_DOCS`（`knowledge_chunks` 表）：Embedding 已配置走向量检索，否则显式降级为本地关键词
   检索（mode=lexical_fallback），不伪造语义向量结果。
"""
from __future__ import annotations

import asyncio
import json
import logging
import math
import re
import time
from copy import deepcopy
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import select, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import sessionmaker

from ..models import KnowledgeChunk
from .errors import AIError
from .gateway import AIGateway, CallContext

logger = logging.getLogger("hairbee.ai.knowledge")

KNOWLEDGE_DOCS: list[dict[str, Any]] = [
    {
        "id": "cleanse-frequency",
        "title": "清洁频率与水温",
        "tags": ["清洁", "频率", "水温", "出油", "洗头", "油性", "干性"],
        "content": "洗头频率应按出油速度调整：出油快可一天一次或隔天一次，偏干可 2–3 天一次。水温以接近体温（约 37–38℃）为宜，过热会加重头皮干燥与敏感；洗发水先在手心加水揉开再上头，用指腹而非指甲按摩头皮。",
    },
    {
        "id": "oily-scalp",
        "title": "油性头皮与扁塌管理",
        "tags": ["油性", "出油", "控油", "扁塌", "发根", "清爽", "洗发水"],
        "content": "油性头皮重点是温和清洁而非过度去脂：选择清洁力适中、易冲洗的洗发水，重点清洁头皮，护发素只涂发中到发尾。白天尽量避免手频繁摸头发；刘海和发根区域冲洗要彻底。若伴随明显头屑、红痒或持续加重，应做专业评估。",
    },
    {
        "id": "dandruff-care",
        "title": "头屑与头皮瘙痒护理",
        "tags": ["头屑", "头皮屑", "瘙痒", "痒", "去屑", "油脂", "微生物"],
        "content": "轻度头屑可尝试含吡罗克酮乙醇胺盐、吡硫鎓锌、水杨酸等去屑成分的洗发水，按产品说明让泡沫在头皮停留数分钟再冲净，每周使用 2–3 次，与温和洗发水交替。避免抓挠和用过热的水。若头屑反复、出现厚痂、红斑、渗液或疼痛，需皮肤科面诊。",
    },
    {
        "id": "sensitive-scalp",
        "title": "敏感头皮与成分避让",
        "tags": ["敏感", "泛红", "刺痒", "香精", "刺激", "屏障", "舒缓"],
        "content": "敏感头皮优先选择无香精或低香精、配方精简的洗发产品，避开高浓度酒精、强刺激性表面活性剂和频繁去角质。新品先在耳后小范围试用，观察 24–48 小时。洗头时水温不要过高，减少指甲抓挠与高温吹头皮；持续红、痒、刺痛应就医。",
    },
    {
        "id": "hair-wash-method",
        "title": "温和洗护手法",
        "tags": ["洗头", "手法", "冲洗", "护发素", "残留", "清洁"],
        "content": "洗发前先用温水充分浸湿头发，洗发水在手心乳化后分区涂在头皮，用指腹画圈按摩约 1 分钟，再彻底冲洗至少 30 秒。护发素或发膜只涂耳下至发尾，避开头皮，停留后冲净。洗后先用毛巾按压吸水，不要用力搓揉湿发。",
    },
    {
        "id": "conditioner-repair",
        "title": "染烫受损发丝护理",
        "tags": ["染烫", "受损", "毛躁", "分叉", "护发素", "发膜", "蛋白", "修护"],
        "content": "染烫后发丝更易毛躁分叉，应把护理重点放在发中到发尾：每次洗后使用护发素，每周 1–2 次发膜，优先选含水解蛋白、泛醇、神经酰胺或植物油脂的配方。减少重复漂染与高温造型；湿发时不要梳理打结处，先用宽齿梳从发尾分段梳开。",
    },
    {
        "id": "fine-hair-volume",
        "title": "细软发质的蓬松护理",
        "tags": ["细软", "扁塌", "蓬松", "发根", "发量", "轻量"],
        "content": "细软发质应避开厚重油脂和大量硅油堆叠在发根，选择质地轻薄的护发产品，只涂发尾。吹发时低头或分区逆向吹干发根至八成干，再冷风定型；洗发水优先选标注丰盈、轻盈的系列。规律清洁比频繁干发喷雾更重要。",
    },
    {
        "id": "hair-loss-daily",
        "title": "掉发与发缝变宽的日常管理",
        "tags": ["掉发", "脱发", "发缝", "发际线", "稀疏", "发量", "落发", "发根"],
        "content": "每天自然掉发约 50–100 根属常见范围，但持续明显增多、发缝变宽或发际线后移需要重视。日常避免长期紧扎马尾、频繁高温拉直和用力拉扯；保证蛋白质与总能量摄入，规律作息，减少吸烟与过量饮酒。若为斑片状脱落、突发大量掉发或伴头皮炎症，请尽快就医，不要自行使用处方药。",
    },
    {
        "id": "heat-styling",
        "title": "吹风与热造型保护",
        "tags": ["吹风", "高温", "卷发棒", "热损伤", "毛躁", "造型"],
        "content": "吹风机保持出风口距头发约 15 厘米，使用中温档，先吹干发根再吹发尾，避免同一位置长时间受热。使用卷发棒、直发夹前可涂抹隔热产品，温度尽量不超过 180℃。减少每天高温造型的频率，给发丝留出恢复时间。",
    },
    {
        "id": "sleep-stress",
        "title": "睡眠、压力与头发状态",
        "tags": ["睡眠", "熬夜", "压力", "焦虑", "作息", "休止期", "掉发"],
        "content": "长期睡眠不足与高压状态会通过激素与炎症通路影响头皮出油和毛囊周期，可能让掉发看起来增多。建议固定入睡与起床时间，成人尽量保证 7–8 小时睡眠；安排可持续的减压活动，如快走、拉伸或呼吸练习。若压力事件后 2–3 个月出现明显弥漫性掉发，建议就医评估。",
    },
    {
        "id": "nutrition-hair",
        "title": "头发生长需要的营养",
        "tags": ["营养", "饮食", "蛋白质", "铁", "锌", "维生素", "节食", "减肥"],
        "content": "头发主要由角蛋白构成，均衡饮食比单一补品更重要：每餐有足量优质蛋白（鱼、蛋、奶、豆制品、瘦肉），搭配富含铁、锌和 B 族维生素的食物。避免长期极低热量节食或快速减重。是否需要补充剂应结合饮食与检查结果，不建议自行大剂量服用生物素或铁剂。",
    },
    {
        "id": "warning-signs",
        "title": "需要专业评估的信号",
        "tags": ["就医", "斑片", "突发", "脓", "疼痛", "伤口", "严重", "孕哺", "过敏"],
        "content": "出现突然的斑片状脱发、短期内大量掉发、头皮红肿热痛、脓疱、开放性伤口、顽固剧烈瘙痒或短期内迅速扩大的皮损，应暂停自行护理并到皮肤科就诊。孕期、哺乳期、已知成分过敏或近期头皮受伤人群，使用含活性成分或去屑产品前应咨询医生或药师。",
    },
]


@dataclass
class RetrievedDoc:
    id: str
    title: str
    tags: list[str]
    content: str
    score: float
    # 引用来源（本轮知识库统一新增）：权威库命中时给出 reco_kb_documents 的 id/title/kbase；
    # 内嵌降级文档没有 reco 来源，evidence 为空 dict（保持向后兼容，不出现在 prompt 中）。
    evidence: dict[str, Any] = field(default_factory=dict)

    def prompt_dict(self) -> dict[str, Any]:
        return {"id": self.id, "title": self.title, "tags": self.tags, "content": self.content}

    def public_dict(self) -> dict[str, Any]:
        payload: dict[str, Any] = {"id": self.id, "title": self.title, "score": round(self.score, 4)}
        if self.evidence:
            payload["evidence"] = dict(self.evidence)
        return payload


@dataclass
class RetrievalResult:
    docs: list[RetrievedDoc]
    mode: str = "embedding"
    degraded: bool = False
    fallback_reason: str | None = None
    meta: dict[str, Any] = field(default_factory=dict)

    def ids(self) -> list[str]:
        return [d.id for d in self.docs]

    def prompt_payload(self) -> list[dict[str, Any]]:
        return [d.prompt_dict() for d in self.docs]

    def public_sources(self) -> list[dict[str, Any]]:
        return [d.public_dict() for d in self.docs]

    def evidence_list(self) -> list[dict[str, Any]]:
        """仅返回带来源的条目（reco_kb_* 命中）；内嵌降级文档不产生 evidence。"""
        return [dict(d.evidence) for d in self.docs if d.evidence]


def _char_ngrams(text: str) -> set[str]:
    chars = re.sub(r"[^\u4e00-\u9fffA-Za-z0-9]", "", text.lower())
    if len(chars) < 2:
        return {chars} if chars else set()
    grams = {chars[i : i + 2] for i in range(len(chars) - 1)}
    if len(chars) >= 3:
        grams |= {chars[i : i + 3] for i in range(len(chars) - 2)}
    return grams


class KnowledgeBase:
    def __init__(self, gateway: AIGateway, session_factory: sessionmaker, top_k: int = 4, batch_size: int = 8):
        self.gateway = gateway
        self.session_factory = session_factory
        self.top_k = max(1, top_k)
        self.batch_size = max(1, batch_size)
        self._lock = asyncio.Lock()
        # 非敏感公共知识缓存：相同归一化查询直接复用上次检索结果（内存 LRU + TTL）
        self._query_cache: dict[str, tuple[float, RetrievalResult]] = {}
        self._vectors_checked_at: float = 0.0
        # 权威库（reco_kb_*）检索配置：与推荐域共用 RECO_EMBEDDING_* 配置，但数据库连接
        # 复用第三阶段 Runtime 的 session_factory（同一库），不额外建立连接池。
        self._reco_settings_obj: Any | None = None

    # ------------------------------------------------------------------ seed / cache
    def ensure_seeded(self) -> int:
        """幂等写入内置护理知识文档（只增不删，不覆盖已有向量）。"""
        inserted = 0
        with self.session_factory() as session:
            existing = set(session.scalars(select(KnowledgeChunk.id)).all())
            for doc in KNOWLEDGE_DOCS:
                if doc["id"] in existing:
                    continue
                session.add(
                    KnowledgeChunk(
                        id=doc["id"],
                        title=doc["title"],
                        tags=list(doc["tags"]),
                        content=doc["content"],
                    )
                )
                inserted += 1
            if inserted:
                session.commit()
        return inserted

    def _embedding_key(self) -> str:
        s = self.gateway.settings
        return f"{s.embedding_model}:{s.embedding_dimensions}"

    def _load_all_docs(self) -> list[dict[str, Any]]:
        with self.session_factory() as session:
            rows = session.scalars(select(KnowledgeChunk).order_by(KnowledgeChunk.id)).all()
            if not rows:
                return [dict(d) for d in KNOWLEDGE_DOCS]
            return [
                {"id": r.id, "title": r.title, "tags": list(r.tags or []), "content": r.content}
                for r in rows
            ]

    async def _ensure_doc_vectors(self, ctx: CallContext) -> None:
        key = self._embedding_key()
        # 30 秒内已确认过向量完整性，避免每次检索都做一次全表扫描
        if time.monotonic() - self._vectors_checked_at < 30.0:
            return
        with self.session_factory() as session:
            rows = session.scalars(select(KnowledgeChunk).order_by(KnowledgeChunk.id)).all()
            missing = [r.id for r in rows if r.embedding is None or r.embedding_model != key]
        if not missing:
            return
        async with self._lock:
            with self.session_factory() as session:
                rows = session.scalars(select(KnowledgeChunk).order_by(KnowledgeChunk.id)).all()
                stale = [r.id for r in rows if r.embedding is None or r.embedding_model != key]
            if not stale:
                self._vectors_checked_at = time.monotonic()
                return
            docs = self._load_all_docs()
            by_id = {d["id"]: d for d in docs}
            stale_set = set(stale)
            texts = [
                f"{by_id[doc_id]['title']}。标签：{'、'.join(by_id[doc_id]['tags'])}。{by_id[doc_id]['content']}"
                for doc_id in stale
            ]
            vectors: list[list[float]] = []
            for start in range(0, len(texts), self.batch_size):
                batch = texts[start : start + self.batch_size]
                result = await self.gateway.embed(batch, ctx)
                vectors.extend(result.vectors)
            if len(vectors) != len(stale):
                raise RuntimeError("知识库向量数量与待更新文档数量不一致")
            now = datetime.now(timezone.utc)
            with self.session_factory() as session:
                for doc_id, vec in zip(stale, vectors):
                    row = session.get(KnowledgeChunk, doc_id)
                    if row is None:
                        continue
                    row.embedding = vec
                    row.embedding_model = key
                    row.updated_at = now
                session.commit()
            self._vectors_checked_at = time.monotonic()

    # ------------------------------------------------------------------ retrieval
    def lexical_search(self, query: str, docs: list[dict[str, Any]] | None = None) -> list[RetrievedDoc]:
        docs = docs if docs is not None else self._load_all_docs()
        q = query.lower()
        q_grams = _char_ngrams(query)
        scored: list[RetrievedDoc] = []
        for doc in docs:
            score = 0.0
            for tag in doc["tags"]:
                if str(tag).lower() in q:
                    score += 3.0
            title_grams = _char_ngrams(doc["title"])
            content_grams = _char_ngrams(doc["title"] + " " + " ".join(doc["tags"]) + " " + doc["content"])
            score += 4.0 * (len(q_grams & title_grams) / max(1, len(title_grams)))
            score += 2.0 * (len(q_grams & content_grams) / max(1, len(content_grams)))
            scored.append(
                RetrievedDoc(
                    id=doc["id"], title=doc["title"], tags=list(doc["tags"]), content=doc["content"], score=score
                )
            )
        scored.sort(key=lambda d: (-d.score, d.id))
        limit = min(self.top_k, len(scored))
        positive = [d for d in scored if d.score > 0][:limit]
        if len(positive) < limit:
            for extra in scored:
                if len(positive) >= limit:
                    break
                if extra not in positive:
                    positive.append(extra)
        return positive

    # ------------------------------------------------------------------ published reco knowledge bridge
    def _published_reco_docs(self, query: str, limit: int = 2) -> list[RetrievedDoc]:
        """从推荐引擎已发布知识库补充「审核通过」的运营资料，让后台导入并审核的知识进入报告引用。

        OPC 运营后台把知识资料写入 reco_kb_documents / reco_kb_chunks（审核→分块→向量化），
        与阶段三内置的 knowledge_chunks 是两套存储。这里按词面覆盖度做一次轻量补充召回：
        只读当前已发布版本中审核通过且启用的文档分块，标签命中优先，其次看标题/正文与
        报告检索词的字面重合。该表在阶段三单测环境可能不存在，缺失时静默跳过。
        """
        if limit <= 0:
            return []
        q = (query or "").lower()
        if not q:
            return []
        q_grams = _char_ngrams(query)
        try:
            with self.session_factory() as session:
                rows = session.execute(
                    text(
                        "SELECT c.id AS chunk_id, c.doc_uid AS doc_uid, c.chunk_index AS chunk_index, "
                        "       d.id AS document_id, d.kb_code AS kb_code, d.title AS title, d.tags AS tags, "
                        "       d.source_citation AS source_citation, c.section_path AS section_path, "
                        "       c.content AS content, d.section AS section "
                        "FROM reco_kb_chunks c "
                        "JOIN reco_kb_documents d ON d.id = c.document_id "
                        "JOIN reco_dataset_versions v ON v.id = c.dataset_version_id "
                        "WHERE v.dataset_type = 'knowledge' AND v.is_current = TRUE AND v.status = 'published' "
                        "  AND c.dataset_version_id = d.dataset_version_id "
                        "  AND c.review_status = 'approved' AND c.is_active = TRUE "
                        "  AND d.review_status = 'approved' AND d.is_active = TRUE "
                        "ORDER BY c.id"
                    )
                ).mappings().all()
        except SQLAlchemyError:
            return []
        if not rows:
            return []
        scored: list[tuple[float, str, RetrievedDoc]] = []
        seen_docs: set[str] = set()
        for row in rows:
            doc_uid = str(row["doc_uid"] or "")
            # 同一文档只取与检索词最贴合的一个分块，避免一份资料占满引用名额
            title = str(row["title"] or "")
            content = str(row["content"] or "")
            raw_tags = row["tags"]
            if isinstance(raw_tags, str):
                try:
                    raw_tags = json.loads(raw_tags)
                except (TypeError, ValueError):
                    raw_tags = [raw_tags]
            tags = [str(t) for t in (raw_tags or []) if str(t).strip()]
            score = 0.0
            for tag in tags:
                tl = tag.lower()
                if len(tl) >= 2 and tl in q:
                    score += 3.0
            title_grams = _char_ngrams(title)
            body_grams = _char_ngrams(title + " " + " ".join(tags) + " " + content)
            score += 4.0 * (len(q_grams & title_grams) / max(1, len(title_grams)))
            score += 2.0 * (len(q_grams & body_grams) / max(1, len(body_grams)))
            if score <= 0:
                continue
            if doc_uid in seen_docs:
                continue
            seen_docs.add(doc_uid)
            doc_id = doc_uid or f"reco-kb-{row['chunk_id']}"
            scored.append(
                (
                    score,
                    doc_id,
                    RetrievedDoc(
                        id=doc_id,
                        title=title or doc_id,
                        tags=tags,
                        content=content,
                        score=round(score, 4),
                        evidence={
                            "document_id": row["document_id"],
                            "doc_id": doc_id,
                            "title": title or doc_id,
                            "kbase": str(row["kb_code"] or ""),
                            "section_path": str(row["section_path"] or ""),
                            "source_citation": str(row["source_citation"] or ""),
                        },
                    ),
                )
            )
        scored.sort(key=lambda item: (-item[0], item[1]))
        return [item[2] for item in scored[:limit]]

    def _merge_published_reco(self, result: RetrievalResult, query: str) -> RetrievalResult:
        """把已发布知识库的补充引用并入检索结果；总量不超过契约允许的 6 条。"""
        try:
            room = min(2, max(0, 6 - len(result.docs)))
            extra = self._published_reco_docs(query, limit=room)
        except Exception:  # noqa: BLE001 — 补充引用失败不应让报告生成失败
            extra = []
        if not extra:
            return result
        known = {d.id for d in result.docs}
        merged = list(result.docs) + [d for d in extra if d.id not in known]
        meta = dict(result.meta or {})
        meta["published_knowledge"] = {"reco_sources": len(extra), "reco_ids": [d.id for d in extra]}
        merged_result = RetrievalResult(
            docs=merged,
            mode=result.mode,
            degraded=result.degraded,
            fallback_reason=result.fallback_reason,
            meta=meta,
        )
        if merged_result.evidence_list():
            meta["evidence"] = merged_result.evidence_list()
        return merged_result

    # ------------------------------------------------------------------ reco_kb_* authoritative retrieval
    def _reco_settings(self) -> Any:
        """权威库检索配置（RECO_EMBEDDING_*）。

        注意：第三阶段的真实 Embedding 配置同名不同前缀（EMBEDDING_API_KEY / EMBEDDING_MODEL），
        而 reco_kb_chunk_embeddings 里存的是第四阶段用 RECO_EMBEDDING_* 生成的向量（provider/model
        必须完全匹配才会参与向量召回）。因此这里一律以 RECO_EMBEDDING_* 为准，不在两者间做隐式映射：
        映射错误会让向量检索静默失配，比显式降级更危险。
        """
        if self._reco_settings_obj is None:
            from ..recommendation.config import get_reco_settings

            self._reco_settings_obj = get_reco_settings()
        return self._reco_settings_obj

    def _reco_search(self, query: str) -> dict[str, Any] | None:
        """同步调用第四阶段统一检索，只读 reco_kb_*；失败一律返回 None 交由内嵌知识库降级。"""
        try:
            from ..recommendation.knowledge_search import search_published_knowledge

            return search_published_knowledge(
                query=query,
                limit=self.top_k,
                settings=self._reco_settings(),
                session_factory=self.session_factory,
            )
        except Exception as exc:  # noqa: BLE001 — 权威库不可用时必须能回落到内嵌知识库
            logger.warning("reco_kb 权威库检索不可用，回落到内嵌知识库：%s", exc)
            return None

    def _result_from_reco(self, payload: dict[str, Any] | None) -> RetrievalResult | None:
        """把 search_published_knowledge 的结构转换为 RetrievalResult；无可用命中时返回 None。"""
        if not payload or not payload.get("available"):
            return None
        rows = payload.get("results") or []
        if not rows:
            return None
        retrieval = payload.get("retrieval") or {}
        vector = retrieval.get("vector") or {}
        degraded = bool(payload.get("degraded"))
        reasons = [str(r) for r in (payload.get("degraded_reasons") or [])]
        docs: list[RetrievedDoc] = []
        for row in rows:
            evidence = dict(row.get("evidence") or {})
            evidence.setdefault("chunk_id", row.get("chunk_id"))
            docs.append(
                RetrievedDoc(
                    id=str(row.get("doc_uid") or row.get("chunk_id")),
                    title=str(row.get("title") or ""),
                    tags=list(row.get("tags") or []),
                    content=str(row.get("content") or ""),
                    score=float(row.get("score") or 0.0),
                    evidence=evidence,
                )
            )
        if vector.get("used"):
            mode = "reco_kb_hybrid" if not degraded else "reco_kb_hybrid_degraded"
        else:
            mode = "reco_kb_lexical"
        if degraded:
            reason = "EMBEDDING_DEGRADED: " + "、".join(reasons) if reasons else "EMBEDDING_DEGRADED"
            if "LOCAL_HASH_DEMO_VECTOR_NON_SEMANTIC" in reasons:
                reason += (
                    "（真实 Embedding 未配置：检索使用 local_hash 词面向量与 ILIKE 词法混合，"
                    "semantic=false，仅演示/降级用途，不代表语义检索效果）"
                )
        else:
            reason = None
        version = payload.get("version") or {}
        meta: dict[str, Any] = {
            "knowledge_source": "reco_kb",
            "vector_store": "reco_kb_pgvector" if vector.get("used") else "reco_kb_lexical",
            "knowledge_cache": "miss",
            "reco_kb": {
                "version_id": version.get("version_id"),
                "version_tag": version.get("version_tag"),
                "mode": payload.get("mode"),
                "degraded": degraded,
                "degraded_reasons": reasons,
                "vector": vector,
                "lexical": retrieval.get("lexical"),
                "fusion": retrieval.get("fusion"),
                "embedding": retrieval.get("embedding"),
            },
            # 兼容 phase8 报告引用校验：记录本次并入的已发布资料 id
            "published_knowledge": {"reco_sources": len(docs), "reco_ids": [d.id for d in docs]},
        }
        evidence = [dict(d.evidence) for d in docs if d.evidence]
        if evidence:
            meta["evidence"] = evidence
        return RetrievalResult(
            docs=docs,
            mode=mode,
            degraded=degraded,
            fallback_reason=reason,
            meta=meta,
        )

    async def retrieve(self, query: str, ctx: CallContext | None = None) -> RetrievalResult:
        ctx = ctx or CallContext()
        if not query.strip():
            query = "日常头皮与头发护理"
        settings = self.gateway.settings
        ttl = float(getattr(settings, "knowledge_cache_ttl_seconds", 1800) or 0)
        max_entries = int(getattr(settings, "knowledge_cache_max_entries", 256) or 0)
        cache_key = re.sub(r"\s+", " ", query.strip().lower())[:400] + f"|{self.top_k}"
        if ttl > 0 and cache_key in self._query_cache:
            cached_at, cached = self._query_cache[cache_key]
            if time.monotonic() - cached_at < ttl:
                result = deepcopy(cached)
                result.meta = dict(result.meta or {}) | {"knowledge_cache": "hit"}
                if (result.meta or {}).get("knowledge_source") == "reco_kb":
                    return result  # 权威库结果已是最新发布版本，不再叠加内嵌补充引用
                return self._merge_published_reco(result, query)
            self._query_cache.pop(cache_key, None)

        # 1) 权威库优先：reco_kb_chunks JOIN reco_kb_documents（仅 published + approved + active）
        try:
            reco_payload = await asyncio.to_thread(self._reco_search, query)
        except Exception as exc:  # noqa: BLE001 — 权威库任何异常都必须能回落内嵌知识库
            logger.warning("reco_kb 权威库检索异常，回落到内嵌知识库：%s", exc)
            reco_payload = {"available": False, "mode": "reco_kb_unavailable", "results": []}
        reco_result = self._result_from_reco(reco_payload)
        if reco_result is not None:
            if ttl > 0 and max_entries > 0:
                if len(self._query_cache) >= max_entries:
                    oldest = min(self._query_cache, key=lambda k: self._query_cache[k][0])
                    self._query_cache.pop(oldest, None)
                self._query_cache[cache_key] = (time.monotonic(), deepcopy(reco_result))
            return reco_result

        # 2) 内嵌降级：第三阶段 KNOWLEDGE_DOCS（knowledge_chunks）向量检索 / 本地关键词检索
        try:
            await self._ensure_doc_vectors(ctx)
            q_result = await self.gateway.embed([query], ctx)
            q_vec = q_result.vectors[0]
            distance = KnowledgeChunk.embedding.cosine_distance(q_vec)
            with self.session_factory() as session:
                rows = session.execute(
                    select(KnowledgeChunk, distance.label("distance"))
                    .where(KnowledgeChunk.embedding.is_not(None))
                    .order_by(distance.asc(), KnowledgeChunk.id.asc())
                    .limit(self.top_k)
                ).all()
            docs: list[RetrievedDoc] = []
            for row, dist in rows:
                similarity = 1.0 - float(dist)
                docs.append(
                    RetrievedDoc(
                        id=row.id,
                        title=row.title,
                        tags=list(row.tags or []),
                        content=row.content,
                        score=similarity,
                    )
                )
            if not docs:
                raise RuntimeError("pgvector 中暂无可用知识向量")
            result = RetrievalResult(
                docs=docs,
                mode="embedding",
                degraded=False,
                fallback_reason=None,
                meta=(
                    q_result.meta.to_dict()
                    | {
                        "vector_store": "pgvector",
                        "knowledge_cache": "miss",
                        "knowledge_source": "embedded_knowledge_chunks",
                        "reco_kb": {
                            "mode": (reco_payload or {}).get("mode"),
                            "available": bool((reco_payload or {}).get("available")),
                            "reason": (reco_payload or {}).get("reason"),
                        },
                    }
                ),
            )
            if ttl > 0 and max_entries > 0:
                if len(self._query_cache) >= max_entries:
                    oldest = min(self._query_cache, key=lambda k: self._query_cache[k][0])
                    self._query_cache.pop(oldest, None)
                self._query_cache[cache_key] = (time.monotonic(), deepcopy(result))
            return self._merge_published_reco(result, query)
        except (AIError, SQLAlchemyError, RuntimeError, ValueError) as exc:
            code = getattr(exc, "code", None) or "EMBEDDING_RETRIEVAL_ERROR"
            message = getattr(exc, "message", None) or str(exc)
            fallback = RetrievalResult(
                docs=self.lexical_search(query),
                mode="lexical_fallback",
                degraded=True,
                fallback_reason=f"{code}: {message}",
                meta={
                    "embedding_error_code": code,
                    "knowledge_source": "embedded_knowledge_chunks",
                    "reco_kb": {
                        "mode": (reco_payload or {}).get("mode"),
                        "available": bool((reco_payload or {}).get("available")),
                        "reason": (reco_payload or {}).get("reason"),
                    },
                },
            )
            return self._merge_published_reco(fallback, query)
