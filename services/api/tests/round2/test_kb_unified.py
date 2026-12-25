"""Agent D 知识库统一验收测试：分析链路 RAG 优先走 reco_kb_*（仅 published），内嵌 10 篇保留降级。

覆盖（AGENT_D_BRIEF 交付要求）：
  1. reco_kb published 文章命中，结果带 evidence（doc id / title / kbase）；
  2. draft（未发布版本）与 draft 文档/分块不命中；
  3. 权威库无结果或查询异常时，内嵌 10 篇（KNOWLEDGE_DOCS）降级路径仍工作；
  4. RetrievalResult.public_sources() 的 evidence 字段存在且结构稳定（报告 retrieval.sources 契约）。
"""
from __future__ import annotations

import pytest

from app.ai.knowledge import KNOWLEDGE_DOCS
from app.recommendation.config import RecoSettings
from app.recommendation.knowledge_search import search_published_knowledge
from tests.round2.kb_seed import seed_embedded_chunk, seed_kb_document, seed_knowledge_version

OIL_TITLE = "round2 测试种子：头皮出油的护理要点"
OIL_CONTENT = (
    "这是一段 round2 测试种子正文：头皮出油较快时，优先温和清洁头皮、按出油速度调整洗头频率，"
    "护发素只涂发中到发尾，避免过度去脂。该文本仅用于验证检索链路，不是专家知识。"
)
OIL_TAGS = ["控油", "头皮出油", "清洁"]


def _reco_settings() -> RecoSettings:
    return RecoSettings(
        embedding_provider="local_hash",
        embedding_model="hash-ngram-1024-v1",
        embedding_dim=1024,
        cache_enabled=False,
    )


# ---------------------------------------------------------------- 1. published 命中 + evidence
def test_published_document_hit_returns_evidence(kb_engine, kb_session_factory):
    version_id = seed_knowledge_version(kb_engine, version_tag="round2-kb-published-v1")
    seeded = seed_kb_document(
        kb_engine,
        version_id=version_id,
        doc_uid="ROU-TEST-001",
        title=OIL_TITLE,
        content=OIL_CONTENT,
        tags=OIL_TAGS,
        kb_code="care_routine",
    )

    payload = search_published_knowledge(
        query="头皮出油很快，控油洗发水应该怎么选",
        limit=4,
        settings=_reco_settings(),
        session_factory=kb_session_factory,
    )

    assert payload["available"] is True
    assert payload["version"] == {"version_id": version_id, "version_tag": "round2-kb-published-v1"}
    assert payload["results"], "published 文章应被检索命中"
    top = payload["results"][0]
    assert top["doc_uid"] == "ROU-TEST-001"
    assert top["chunk_id"] == seeded["chunk_id"]
    evidence = top["evidence"]
    assert evidence["document_id"] == seeded["document_id"]
    assert evidence["doc_id"] == "ROU-TEST-001"
    assert evidence["title"] == OIL_TITLE
    assert evidence["kbase"] == "care_routine"
    assert evidence["version_id"] == version_id
    # local_hash 未配置真实 Embedding：必须显式标注降级，不冒充语义检索
    assert payload["degraded"] is True
    assert "LOCAL_HASH_DEMO_VECTOR_NON_SEMANTIC" in payload["degraded_reasons"]
    assert payload["mode"] in {"hybrid_degraded", "lexical_only_degraded"}


# ---------------------------------------------------------------- 2. draft 不命中
def test_draft_dataset_version_is_not_searchable(kb_engine, kb_session_factory):
    draft_version = seed_knowledge_version(kb_engine, version_tag="round2-kb-draft-v1", status="draft", is_current=False)
    seed_kb_document(
        kb_engine,
        version_id=draft_version,
        doc_uid="ROU-DRAFT-001",
        title=OIL_TITLE + "（草稿）",
        content=OIL_CONTENT,
        tags=OIL_TAGS,
    )

    payload = search_published_knowledge(
        query="头皮出油很快，控油洗发水应该怎么选",
        limit=4,
        settings=_reco_settings(),
        session_factory=kb_session_factory,
    )

    assert payload["available"] is False
    assert payload["mode"] == "no_published_knowledge"
    assert payload["results"] == []


def test_unpublished_document_and_chunk_in_published_version_are_excluded(kb_engine, kb_session_factory):
    version_id = seed_knowledge_version(kb_engine, version_tag="round2-kb-mixed-v1")
    seed_kb_document(
        kb_engine,
        version_id=version_id,
        doc_uid="ROU-DRAFT-002",
        title=OIL_TITLE + "（文档未审核）",
        content=OIL_CONTENT,
        tags=OIL_TAGS,
        review_status="pending",
    )
    seed_kb_document(
        kb_engine,
        version_id=version_id,
        doc_uid="ROU-DRAFT-003",
        title=OIL_TITLE + "（分块未审核）",
        content=OIL_CONTENT,
        tags=OIL_TAGS,
        chunk_review_status="pending",
    )
    seed_kb_document(
        kb_engine,
        version_id=version_id,
        doc_uid="ROU-DRAFT-004",
        title=OIL_TITLE + "（已停用）",
        content=OIL_CONTENT,
        tags=OIL_TAGS,
        doc_active=False,
    )

    payload = search_published_knowledge(
        query="头皮出油很快，控油洗发水应该怎么选",
        limit=4,
        settings=_reco_settings(),
        session_factory=kb_session_factory,
    )

    ids = [r["doc_uid"] for r in payload["results"]]
    assert "ROU-DRAFT-002" not in ids
    assert "ROU-DRAFT-003" not in ids
    assert "ROU-DRAFT-004" not in ids
    assert payload["mode"] == "no_match"


# ---------------------------------------------------------------- 3. 内嵌 10 篇降级
@pytest.mark.asyncio
async def test_embedded_knowledge_still_works_when_reco_kb_empty(knowledge_base):
    """权威库无已发布版本 → retrieve 回落内嵌 KNOWLEDGE_DOCS（knowledge_chunks）词法检索。"""
    result = await knowledge_base.retrieve("头皮出油很快，控油洗发水应该怎么选")

    assert result.mode == "lexical_fallback"
    assert result.degraded is True
    assert result.fallback_reason and result.fallback_reason.startswith("MODEL_NOT_CONFIGURED")
    embedded_ids = {d["id"] for d in KNOWLEDGE_DOCS}
    assert result.ids(), "内嵌降级路径必须仍能返回知识条目"
    assert set(result.ids()) <= embedded_ids
    assert "oily-scalp" in result.ids()
    assert result.meta["knowledge_source"] == "embedded_knowledge_chunks"
    assert result.meta["reco_kb"]["mode"] == "no_published_knowledge"
    # 内嵌降级条目没有 reco_kb 来源，不应伪造 evidence
    assert all(not d.evidence for d in result.docs)


@pytest.mark.asyncio
async def test_embedded_knowledge_falls_back_when_reco_query_raises(monkeypatch, knowledge_base):
    """权威库查询抛异常 → retrieve 必须回落内嵌路径，不得让报告生成失败。"""

    def _boom(self, query):  # noqa: ANN001
        raise RuntimeError("模拟 reco_kb 查询异常")

    monkeypatch.setattr(type(knowledge_base), "_reco_search", _boom, raising=True)
    result = await knowledge_base.retrieve("敏感头皮泛红，该怎么避开香精和刺激成分")

    assert result.mode == "lexical_fallback"
    assert result.degraded is True
    assert result.ids()
    assert "sensitive-scalp" in result.ids()


# ---------------------------------------------------------------- 4. 分析链路走 reco_kb + evidence
@pytest.mark.asyncio
async def test_analysis_retrieval_prefers_reco_kb_and_carries_evidence(kb_engine, kb_session_factory, kb_seed_reco):
    """有已发布权威库时，KnowledgeBase.retrieve 必须优先返回 reco_kb 结果并带 evidence。"""
    from app.ai.gateway import AIGateway
    from app.ai.knowledge import KnowledgeBase
    from app.config import Settings
    import os

    settings = Settings(
        _env_file=None,
        database_url=os.environ.get(
            "TEST_DATABASE_URL",
            "postgresql+psycopg://hairbee:hairbee_dev@127.0.0.1:55432/hairbee_d_test",
        ),
        redis_url=os.environ.get("TEST_REDIS_URL", "redis://127.0.0.1:56379/5"),
        data_dir=os.path.join(os.environ.get("TEMP", "."), "hairbee_round2_kb"),
        knowledge_cache_ttl_seconds=0,
    )
    kb = KnowledgeBase(AIGateway(settings), kb_session_factory, top_k=4)

    result = await kb.retrieve("头皮出油很快，控油洗发水应该怎么选")

    assert result.meta["knowledge_source"] == "reco_kb"
    assert result.mode.startswith("reco_kb_")
    assert result.ids()[0] == kb_seed_reco["doc_uid"]
    sources = result.public_sources()
    assert sources and sources[0]["id"] == kb_seed_reco["doc_uid"]
    assert sources[0]["title"] == OIL_TITLE
    # evidence：doc id / title / kbase 三项齐全，并带来源文档主键
    evidence = sources[0]["evidence"]
    assert set(evidence) >= {"document_id", "doc_id", "title", "kbase", "version_id"}
    assert evidence["document_id"] == kb_seed_reco["document_id"]
    assert evidence["kbase"] == "care_routine"
    assert result.meta["evidence"][0]["doc_id"] == kb_seed_reco["doc_uid"]
    # 报告正文引用：Markdown 渲染用 sources 的 id/title，二者都必须可读
    assert all(s["id"] and s["title"] for s in sources)


@pytest.fixture()
def kb_seed_reco(kb_engine, kb_session_factory):
    version_id = seed_knowledge_version(kb_engine, version_tag="round2-kb-analysis-v1")
    seeded = seed_kb_document(
        kb_engine,
        version_id=version_id,
        doc_uid="ROU-ANALYSIS-001",
        title=OIL_TITLE,
        content=OIL_CONTENT,
        tags=OIL_TAGS,
    )
    return {"version_id": version_id, "doc_uid": "ROU-ANALYSIS-001", **seeded}


# ---------------------------------------------------------------- 5. 候选集不能按主键截断
def test_late_imported_document_is_recallable_among_many_docs(kb_engine, kb_session_factory):
    """回归：词法候选若按 chunk 主键顺序截断，后导入的资料永远进不了候选集（实测过的坑）。

    先在库里堆 12 篇无关种子（超过 candidate_k=12），最后才种目标文档，目标必须仍被召回。
    """
    version_id = seed_knowledge_version(kb_engine, version_tag="round2-kb-recency-v1")
    for idx in range(12):
        seed_kb_document(
            kb_engine,
            version_id=version_id,
            doc_uid=f"ROU-DECOY-{idx:02d}",
            title=f"round2 干扰种子 {idx}：染烫与毛躁",
            content="染烫后发尾毛躁分叉的护理要点（干扰用种子文本，与目标检索词无关）。",
            tags=["染烫", "毛躁", "分叉"],
        )
    seed_kb_document(
        kb_engine,
        version_id=version_id,
        doc_uid="ROU-LATE-001",
        title=OIL_TITLE,
        content=OIL_CONTENT,
        tags=OIL_TAGS,
    )

    payload = search_published_knowledge(
        query="头皮出油很快，控油洗发水应该怎么选",
        limit=4,
        settings=_reco_settings(),
        session_factory=kb_session_factory,
    )

    ids = [r["doc_uid"] for r in payload["results"]]
    assert "ROU-LATE-001" in ids, f"后导入的已发布资料必须可召回，实际：{ids}"
    assert ids[0] == "ROU-LATE-001", f"目标资料应排第一，实际：{ids}"


# ---------------------------------------------------------------- 6. top_k 与文档去重
def test_results_respect_top_k_and_document_dedup(kb_engine, kb_session_factory):
    """同一文档多个分块只占一个引用名额，且结果数不超过 limit。"""
    version_id = seed_knowledge_version(kb_engine, version_tag="round2-kb-limit-v1")
    seed_kb_document(
        kb_engine,
        version_id=version_id,
        doc_uid="ROU-MULTI-001",
        title=OIL_TITLE,
        content=OIL_CONTENT,
        tags=OIL_TAGS,
        extra_chunks=2,
    )
    seed_kb_document(
        kb_engine,
        version_id=version_id,
        doc_uid="ROU-MULTI-002",
        title=OIL_TITLE + "（另一篇）",
        content=OIL_CONTENT,
        tags=OIL_TAGS,
    )
    payload = search_published_knowledge(
        query="头皮出油很快，控油洗发水应该怎么选",
        limit=2,
        settings=_reco_settings(),
        session_factory=kb_session_factory,
    )
    ids = [r["doc_uid"] for r in payload["results"]]
    assert len(ids) == 2
    assert ids.count("ROU-MULTI-001") == 1
    assert set(ids) == {"ROU-MULTI-001", "ROU-MULTI-002"}
