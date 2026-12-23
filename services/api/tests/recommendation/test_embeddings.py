"""Embedding 适配器单元测试：本地哈希向量与真实模型适配器的能力边界。"""
from __future__ import annotations

import json
import math

import httpx
import pytest

from app.recommendation.config import RecoSettings
from app.recommendation.embeddings import (
    OpenAICompatibleEmbedder,
    LocalHashEmbedder,
    build_embedder,
)
from app.recommendation.errors import RecoEmbeddingNotConfiguredError, RecoValidationError
from app.recommendation.utils import cosine


class TestLocalHashEmbedder:
    def test_output_shape_normalized_and_deterministic(self):
        emb = LocalHashEmbedder(1024)
        vecs = emb.embed(["控油蓬松洗发水 水杨酸", "控油蓬松洗发水 水杨酸", "干性头皮舒缓保湿"])
        assert len(vecs) == 3 and all(len(v) == 1024 for v in vecs)
        assert vecs[0] == vecs[1]
        assert all(abs(math.sqrt(sum(x * x for x in v)) - 1.0) < 1e-9 for v in vecs)
        assert emb.info.semantic is False and emb.info.is_demo_vector is True
        assert emb.info.provider == "local_hash"
        assert "非语义" not in emb.info.model and emb.info.notice

    def test_lexical_overlap_higher_similarity(self):
        emb = LocalHashEmbedder(1024)
        q, same, other = emb.embed(["去屑洗发水 吡罗克酮乙醇胺盐", "去屑洗发水 吡罗克酮乙醇胺盐 温和", "染烫修护发膜 乳木果油"])
        assert cosine(q, same) > 0.5
        assert cosine(q, same) > cosine(q, other)

    def test_unsupported_dimension_and_empty_input(self):
        with pytest.raises(RecoValidationError) as exc:
            LocalHashEmbedder(768)
        assert exc.value.error_key == "RECO_EMBEDDING_DIM_UNSUPPORTED"
        emb = LocalHashEmbedder(1024)
        assert emb.embed([]) == []
        with pytest.raises(ValueError):
            emb.embed(["   "])

    def test_different_texts_differ(self):
        emb = LocalHashEmbedder(1024)
        a, b = emb.embed(["油性头皮控油", "干性头皮保湿"])
        assert a != b


class TestOpenAICompatibleEmbedder:
    def test_unconfigured_raises_explicit_error(self):
        emb = OpenAICompatibleEmbedder(api_key="", base_url="https://example.invalid/v1", model="text-embedding-v3")
        assert emb.configured is False
        with pytest.raises(RecoEmbeddingNotConfiguredError) as exc:
            emb.embed(["需要真实向量"])
        assert exc.value.error_key == "RECO_EMBEDDING_NOT_CONFIGURED"
        assert "RECO_EMBEDDING_API_KEY" in exc.value.message

    def test_real_adapter_protocol_via_mock_transport(self):
        captured: dict = {}

        def handler(request: httpx.Request) -> httpx.Response:
            captured["url"] = str(request.url)
            captured["auth"] = request.headers.get("authorization")
            body = json.loads(request.content)
            captured["body"] = body
            data = {"data": [{"index": i, "embedding": [0.1 * (i + 1)] * 1024} for i in range(len(body["input"]))]}
            return httpx.Response(200, json=data)

        emb = OpenAICompatibleEmbedder(
            api_key="sk-test-key",
            base_url="https://embedding.example.invalid/v1",
            model="text-embedding-v3",
            dimension=1024,
            transport=httpx.MockTransport(handler),
        )
        vectors = emb.embed(["文本一", "文本二"])
        assert len(vectors) == 2 and len(vectors[0]) == 1024
        assert captured["url"] == "https://embedding.example.invalid/v1/embeddings"
        assert captured["auth"] == "Bearer sk-test-key"
        assert captured["body"]["model"] == "text-embedding-v3"
        assert captured["body"]["dimensions"] == 1024
        assert emb.info.semantic is True and emb.info.is_demo_vector is False and emb.info.notice is None

    def test_invalid_response_and_upstream_error_are_not_faked(self):
        def bad_dim(request: httpx.Request) -> httpx.Response:
            return httpx.Response(200, json={"data": [{"index": 0, "embedding": [0.1, 0.2]}]})

        emb = OpenAICompatibleEmbedder(
            api_key="k", base_url="https://embedding.example.invalid/v1", model="m", transport=httpx.MockTransport(bad_dim)
        )
        with pytest.raises(RecoEmbeddingNotConfiguredError) as exc:
            emb.embed(["x"])
        assert exc.value.detail.get("reason") == "invalid_dimension"

        def unauthorized(request: httpx.Request) -> httpx.Response:
            return httpx.Response(401, json={"error": "bad key"})

        emb2 = OpenAICompatibleEmbedder(
            api_key="k", base_url="https://embedding.example.invalid/v1", model="m", transport=httpx.MockTransport(unauthorized)
        )
        with pytest.raises(RecoEmbeddingNotConfiguredError) as exc2:
            emb2.embed(["x"])
        assert exc2.value.detail.get("status_code") == 401


class TestBuildEmbedder:
    def test_factory_by_settings(self):
        s1 = RecoSettings(embedding_provider="local_hash", embedding_dim=1024)
        assert isinstance(build_embedder(s1), LocalHashEmbedder)
        s2 = RecoSettings(embedding_provider="openai_compatible", embedding_api_key="", embedding_model="text-embedding-v3")
        emb = build_embedder(s2)
        assert isinstance(emb, OpenAICompatibleEmbedder) and emb.configured is False
        s3 = RecoSettings(embedding_provider="unknown-provider")
        with pytest.raises(RecoValidationError) as exc:
            build_embedder(s3)
        assert exc.value.error_key == "RECO_EMBEDDING_PROVIDER_UNKNOWN"
