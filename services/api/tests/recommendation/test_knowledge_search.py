"""四大专业知识库混合检索测试。"""
from __future__ import annotations

import pytest

from app.recommendation.config import RecoSettings
from app.recommendation.embeddings import EmbeddingInfo, LocalHashEmbedder
from app.recommendation.errors import RecoEmbeddingNotConfiguredError, RecoValidationError
from app.recommendation.knowledge_search import KnowledgeSearchService, extract_keywords


class TestKnowledgeBases:
    def test_bases_overview(self, engine):
        res = engine.knowledge_bases()
        assert res["published"] is True
        assert {b["kb_code"] for b in res["bases"]} == {"ingredient", "scalp_hair", "regulation", "care_routine"}
        by_code = {b["kb_code"]: b for b in res["bases"]}
        assert by_code["ingredient"]["documents"] == 20 and by_code["ingredient"]["chunks"] == 35
        assert by_code["scalp_hair"]["documents"] == 11
        assert by_code["regulation"]["documents"] == 10
        assert by_code["care_routine"]["documents"] == 12
        assert sum(b["chunks"] for b in res["bases"]) == 95
        assert res["embedding"]["provider"] == "local_hash" and res["embedding"]["semantic"] is False


class TestKeywordExtraction:
    def test_extracts_vocabulary_and_terms(self):
        kws = extract_keywords("孕期可以用含水杨酸的洗发水吗")
        assert "水杨酸" in kws and "孕期" in kws
        kws2 = extract_keywords("含 OCT 的去屑成分有哪些")
        assert "去屑" in kws2 and any(k in kws2 for k in ("OCT", "oct"))
        assert len(extract_keywords("")) == 0


class TestHybridSearch:
    def test_hybrid_query_returns_relevant_chunks_with_citations(self, engine):
        res = engine.knowledge_search("孕期可以用含水杨酸的洗发水吗", top_k=4)
        assert res["retrieval"]["mode"] == "hybrid_degraded"
        assert res["retrieval"]["degraded"] is True
        assert res["retrieval"]["vector"]["provider"] == "local_hash" and res["retrieval"]["vector"]["semantic"] is False
        assert res["retrieval"]["vector"]["notice"]
        assert res["retrieval"]["vector"]["used"] is True and res["retrieval"]["lexical"]["used"] is True
        assert "LOCAL_HASH_DEMO_VECTOR_NON_SEMANTIC" in res["retrieval"]["degraded_reasons"]
        results = res["results"]
        assert 1 <= len(results) <= 4
        doc_uids = [r["doc_uid"] for r in results]
        assert "ING-001" in doc_uids and "ROU-012" in doc_uids  # 水杨酸 + 孕期护发
        scores = [r["rrf_score"] for r in results]
        assert scores == sorted(scores, reverse=True)
        for r in results:
            assert r["content"] and r["source_citation"] and r["verification_note"]
            assert r["kb_code"] in {"ingredient", "scalp_hair", "regulation", "care_routine"}
            assert r["is_demo"] is False
            assert r["sources"] and set(r["sources"]) <= {"vector", "lexical"}
            assert r["rrf_norm"] <= 1.0
        assert res["dataset"]["version_tag"] == "test-knowledge-v1"

    def test_kb_code_filter_restricts_results(self, engine):
        res = engine.knowledge_search("吡罗克酮乙醇胺盐 去屑", kb_code="ingredient", top_k=3)
        assert res["results"] and all(r["kb_code"] == "ingredient" for r in res["results"])
        assert res["results"][0]["doc_uid"] == "ING-002"
        res2 = engine.knowledge_search("去屑洗发水怎么用 停留时间", kb_code="care_routine", top_k=3)
        assert res2["results"] and all(r["kb_code"] == "care_routine" for r in res2["results"])
        assert any(r["doc_uid"] == "ROU-005" for r in res2["results"])

    def test_regulation_query_hits_prohibited_words_doc(self, engine):
        res = engine.knowledge_search("广告法禁用词 根治 国家级", kb_code="regulation", top_k=3)
        uids = [r["doc_uid"] for r in res["results"]]
        assert "REG-004" in uids

    def test_invalid_query_and_kb_code(self, engine):
        with pytest.raises(RecoValidationError) as exc:
            engine.knowledge_search("a")
        assert exc.value.error_key == "RECO_KB_QUERY_INVALID"
        with pytest.raises(RecoValidationError) as exc2:
            engine.knowledge_search("去屑", kb_code="unknown_kb")
        assert exc2.value.error_key == "RECO_KB_CODE_INVALID"

    def test_top_k_bounds_and_lexical_only_when_vector_unavailable(self, engine, test_settings):
        class BrokenEmbedder:
            def __init__(self):
                self.info = EmbeddingInfo(provider="openai_compatible", model="text-embedding-v3", dimension=1024, semantic=True, is_demo_vector=False, notice=None)

            def embed(self, texts):
                raise RecoEmbeddingNotConfiguredError("Embedding 未配置（测试模拟）")

        svc = KnowledgeSearchService(engine.repo, test_settings, embedder=BrokenEmbedder())
        orig = svc._chunk_embedding_count
        svc._chunk_embedding_count = lambda *a, **k: 95  # type: ignore[method-assign]
        try:
            res = svc.search("去屑成分 吡罗克酮乙醇胺盐", top_k=3)
        finally:
            svc._chunk_embedding_count = orig  # type: ignore[method-assign]
        assert res["retrieval"]["vector"]["status"] == "failed"
        assert res["retrieval"]["mode"] == "lexical_only_degraded"
        assert res["retrieval"]["degraded"] is True
        assert res["results"] and all(r["vector_rank"] is None and r["sources"] == ["lexical"] for r in res["results"])

        # top_k 上限保护
        res_big = engine.knowledge_search("头皮护理", top_k=50)
        assert len(res_big["results"]) <= 20
