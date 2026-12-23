"""AI 网关稳定错误类型与中文提示。"""
from __future__ import annotations

from typing import Any

MODALITY_LABELS = {"text": "DeepSeek 文本模型", "vision": "视觉理解模型", "embedding": "Embedding 向量模型"}
MODALITY_ENV_HINTS = {
    "text": "DEEPSEEK_API_KEY（可选 DEEPSEEK_BASE_URL / DEEPSEEK_MODEL）",
    "vision": "VISION_API_KEY（可选 VISION_BASE_URL / VISION_MODEL）",
    "embedding": "EMBEDDING_API_KEY（可选 EMBEDDING_BASE_URL / EMBEDDING_MODEL）",
}


class AIError(Exception):
    code = "AI_ERROR"
    retryable = False

    def __init__(
        self,
        message: str,
        *,
        provider: str | None = None,
        model: str | None = None,
        retryable: bool | None = None,
        details: dict[str, Any] | None = None,
    ):
        self.message = message
        self.provider = provider
        self.model = model
        if retryable is not None:
            self.retryable = retryable
        self.details = details or {}
        super().__init__(message)


class ModelNotConfiguredError(AIError):
    code = "MODEL_NOT_CONFIGURED"

    def __init__(self, modality: str, provider: str | None = None, model: str | None = None):
        self.modality = modality
        label = MODALITY_LABELS.get(modality, modality)
        hint = MODALITY_ENV_HINTS.get(modality, "")
        super().__init__(
            f"{label}尚未接入：请配置 {hint} 后重试",
            provider=provider,
            model=model,
            details={"modality": modality, "env_hint": hint},
        )


class AITimeoutError(AIError):
    code = "AI_TIMEOUT"
    retryable = True

    def __init__(self, message: str = "模型服务响应超时", **kwargs: Any):
        super().__init__(message, **kwargs)


class AIRateLimitError(AIError):
    code = "AI_RATE_LIMITED"
    retryable = True

    def __init__(self, message: str = "模型服务限流，请稍后重试", **kwargs: Any):
        super().__init__(message, **kwargs)


class AIAuthError(AIError):
    code = "AI_AUTH_FAILED"
    retryable = False

    def __init__(self, message: str = "模型服务鉴权失败，请检查 API Key 是否有效", **kwargs: Any):
        super().__init__(message, **kwargs)


class AIUpstreamError(AIError):
    code = "AI_UPSTREAM_ERROR"
    retryable = True

    def __init__(self, message: str = "模型服务暂时不可用", **kwargs: Any):
        super().__init__(message, **kwargs)


class AIInvalidOutputError(AIError):
    code = "AI_INVALID_OUTPUT"
    retryable = False

    def __init__(
        self,
        message: str = "模型返回内容未通过结构化校验",
        *,
        raw_content: str = "",
        issues: list[str] | None = None,
        **kwargs: Any,
    ):
        self.raw_content = raw_content
        self.issues = issues or []
        super().__init__(message, details={"issues": self.issues}, **kwargs)


class AIEmbeddingError(AIError):
    code = "AI_EMBEDDING_INVALID"
    retryable = False

    def __init__(self, message: str = "Embedding 服务返回了无效向量", **kwargs: Any):
        super().__init__(message, **kwargs)


class AIBudgetExceededError(AIError):
    """单次分析或单次调用的费用 / 调用次数预算已用尽，后续模型调用被中止。"""

    code = "AI_BUDGET_EXCEEDED"
    retryable = False

    def __init__(self, message: str = "本次分析已达到 AI 费用或调用次数预算上限，已停止后续模型调用", **kwargs: Any):
        super().__init__(message, **kwargs)
