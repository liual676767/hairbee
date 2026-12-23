"""Embedding 适配器。

两种实现，能力边界必须显式区分、不得混淆：
  1. LocalHashEmbedder —— 本地字符 n-gram 特征哈希向量（1024 维，确定性，离线可用）。
     semantic=False、is_demo_vector=True：只反映字面重合，不具备语义理解能力，
     仅用于演示与单元测试，响应与数据库中都会带明确标注。
  2. OpenAICompatibleEmbedder —— 真实 Embedding 模型适配器（OpenAI 兼容 /embeddings 协议，
     如阿里云百炼 text-embedding-v3）。必须显式配置 RECO_EMBEDDING_API_KEY，未配置时抛
     RECO_EMBEDDING_NOT_CONFIGURED，绝不伪造向量。semantic=True、is_demo_vector=False。
"""
from __future__ import annotations

import hashlib
import math
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any

import httpx

from .config import RecoSettings
from .constants import LOCAL_HASH_DEMO_NOTICE
from .errors import RecoEmbeddingNotConfiguredError, RecoValidationError
from .utils import char_ngrams

SUPPORTED_VECTOR_DIM = 1024


@dataclass(frozen=True)
class EmbeddingInfo:
    provider: str
    model: str
    dimension: int
    semantic: bool
    is_demo_vector: bool
    notice: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "provider": self.provider,
            "model": self.model,
            "dimension": self.dimension,
            "semantic": self.semantic,
            "is_demo_vector": self.is_demo_vector,
            "recall_mode": "vector_semantic" if self.semantic else "vector_local_hash_demo",
            "notice": self.notice,
        }


class EmbeddingProvider(ABC):
    info: EmbeddingInfo

    @abstractmethod
    def embed(self, texts: list[str]) -> list[list[float]]:  # pragma: no cover - interface
        raise NotImplementedError


class LocalHashEmbedder(EmbeddingProvider):
    """本地确定性哈希向量（非语义模型，仅演示/离线测试使用）。"""

    def __init__(self, dimension: int = SUPPORTED_VECTOR_DIM):
        if dimension != SUPPORTED_VECTOR_DIM:
            raise RecoValidationError(
                f"本地哈希向量当前仅支持 {SUPPORTED_VECTOR_DIM} 维（与 reco_* 表 vector({SUPPORTED_VECTOR_DIM}) 对齐）",
                error_key="RECO_EMBEDDING_DIM_UNSUPPORTED",
            )
        self.dimension = dimension
        self.info = EmbeddingInfo(
            provider="local_hash",
            model="hash-ngram-1024-v1",
            dimension=dimension,
            semantic=False,
            is_demo_vector=True,
            notice=LOCAL_HASH_DEMO_NOTICE,
        )

    def _embed_one(self, text: str) -> list[float]:
        grams = char_ngrams(text, 1, 3)
        if not grams:
            raise ValueError("Embedding 输入文本为空")
        counts: dict[str, int] = {}
        for g in grams:
            counts[g] = counts.get(g, 0) + 1
        vec = [0.0] * self.dimension
        for gram, count in counts.items():
            digest = hashlib.blake2b(gram.encode("utf-8"), digest_size=8).digest()
            h = int.from_bytes(digest, "big")
            bucket = h % self.dimension
            sign = 1.0 if (h >> 63) & 1 == 0 else -1.0
            vec[bucket] += sign * (1.0 + math.log(count))
        norm = math.sqrt(sum(v * v for v in vec))
        if norm <= 1e-12:
            raise ValueError("向量范数为 0")
        return [v / norm for v in vec]

    def embed(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        return [self._embed_one(t) for t in texts]


class OpenAICompatibleEmbedder(EmbeddingProvider):
    """真实 Embedding 模型适配器（OpenAI 兼容协议）。"""

    def __init__(
        self,
        *,
        api_key: str,
        base_url: str,
        model: str,
        dimension: int = SUPPORTED_VECTOR_DIM,
        timeout_seconds: float = 30.0,
        transport: httpx.BaseTransport | None = None,
    ):
        if dimension != SUPPORTED_VECTOR_DIM:
            raise RecoValidationError(
                f"Embedding 维度必须为 {SUPPORTED_VECTOR_DIM}（与 reco_* 表 vector({SUPPORTED_VECTOR_DIM}) 对齐）",
                error_key="RECO_EMBEDDING_DIM_UNSUPPORTED",
            )
        self.api_key = api_key.strip()
        self.base_url = base_url.strip().rstrip("/")
        self.model = model.strip()
        self.dimension = dimension
        self.timeout_seconds = timeout_seconds
        self._transport = transport
        self.info = EmbeddingInfo(
            provider="openai_compatible",
            model=self.model,
            dimension=dimension,
            semantic=True,
            is_demo_vector=False,
            notice=None,
        )

    @property
    def configured(self) -> bool:
        return bool(self.api_key and self.base_url and self.model)

    def embed(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        if not self.configured:
            raise RecoEmbeddingNotConfiguredError(
                "真实 Embedding 模型未配置：请设置 RECO_EMBEDDING_PROVIDER=openai_compatible、"
                "RECO_EMBEDDING_API_KEY、RECO_EMBEDDING_BASE_URL、RECO_EMBEDDING_MODEL 后重试",
                detail={"provider": "openai_compatible", "model": self.model},
            )
        payload: dict[str, Any] = {
            "model": self.model,
            "input": [t[:4000] for t in texts],
            "encoding_format": "float",
            "dimensions": self.dimension,
        }
        try:
            with httpx.Client(transport=self._transport, timeout=self.timeout_seconds) as client:
                resp = client.post(
                    f"{self.base_url}/embeddings",
                    headers={"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"},
                    json=payload,
                )
        except httpx.TimeoutException as exc:
            raise RecoEmbeddingNotConfiguredError("Embedding 服务请求超时，请稍后重试", detail={"reason": "timeout"}) from exc
        except httpx.HTTPError as exc:
            raise RecoEmbeddingNotConfiguredError(
                f"Embedding 服务连接失败：{exc.__class__.__name__}", detail={"reason": "connection_error"}
            ) from exc
        if resp.status_code >= 400:
            raise RecoEmbeddingNotConfiguredError(
                f"Embedding 服务返回 HTTP {resp.status_code}",
                detail={"reason": "upstream_error", "status_code": resp.status_code, "body": resp.text[:300]},
            )
        data = resp.json()
        items = data.get("data")
        if not isinstance(items, list) or len(items) != len(texts):
            raise RecoEmbeddingNotConfiguredError(
                "Embedding 服务返回的向量数量与输入不一致", detail={"reason": "invalid_response"}
            )
        vectors: list[list[float]] = []
        for item in sorted(items, key=lambda x: int(x.get("index", 0))):
            vec = item.get("embedding")
            if not isinstance(vec, list) or len(vec) != self.dimension:
                raise RecoEmbeddingNotConfiguredError(
                    f"Embedding 服务返回向量维度异常（期望 {self.dimension}）", detail={"reason": "invalid_dimension"}
                )
            converted: list[float] = []
            for v in vec:
                if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(float(v)):
                    raise RecoEmbeddingNotConfiguredError(
                        "Embedding 服务返回了非数值向量", detail={"reason": "invalid_value"}
                    )
                converted.append(float(v))
            vectors.append(converted)
        return vectors


def build_embedder(settings: RecoSettings) -> EmbeddingProvider:
    provider = settings.embedding_provider.strip().lower()
    if provider == "local_hash":
        return LocalHashEmbedder(settings.embedding_dim or SUPPORTED_VECTOR_DIM)
    if provider == "openai_compatible":
        return OpenAICompatibleEmbedder(
            api_key=settings.embedding_api_key,
            base_url=settings.embedding_base_url,
            model=settings.embedding_model,
            dimension=settings.embedding_dim or SUPPORTED_VECTOR_DIM,
            timeout_seconds=settings.embedding_timeout_seconds,
        )
    raise RecoValidationError(
        f"未知的 RECO_EMBEDDING_PROVIDER：{settings.embedding_provider!r}（支持 local_hash / openai_compatible）",
        error_key="RECO_EMBEDDING_PROVIDER_UNKNOWN",
    )
