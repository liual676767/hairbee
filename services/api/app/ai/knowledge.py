"""发小蜜护理知识库与检索（PostgreSQL + pgvector）。

检索优先使用真实 Embedding 模型：文档向量写入 `knowledge_chunks.embedding`（pgvector），
通过余弦距离 SQL 排序。Embedding 未配置或调用失败时，显式降级为本地关键词检索
（mode=lexical_fallback），不伪造语义向量结果。
"""
from __future__ import annotations

import asyncio
import math
import re
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import sessionmaker

from ..models import KnowledgeChunk
from .errors import AIError
from .gateway import AIGateway, CallContext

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

    def prompt_dict(self) -> dict[str, Any]:
        return {"id": self.id, "title": self.title, "tags": self.tags, "content": self.content}

    def public_dict(self) -> dict[str, Any]:
        return {"id": self.id, "title": self.title, "score": round(self.score, 4)}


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

    async def retrieve(self, query: str, ctx: CallContext | None = None) -> RetrievalResult:
        ctx = ctx or CallContext()
        if not query.strip():
            query = "日常头皮与头发护理"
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
            return RetrievalResult(
                docs=docs,
                mode="embedding",
                degraded=False,
                fallback_reason=None,
                meta=q_result.meta.to_dict() | {"vector_store": "pgvector"},
            )
        except (AIError, SQLAlchemyError, RuntimeError, ValueError) as exc:
            code = getattr(exc, "code", None) or "EMBEDDING_RETRIEVAL_ERROR"
            message = getattr(exc, "message", None) or str(exc)
            return RetrievalResult(
                docs=self.lexical_search(query),
                mode="lexical_fallback",
                degraded=True,
                fallback_reason=f"{code}: {message}",
                meta={"embedding_error_code": code},
            )
