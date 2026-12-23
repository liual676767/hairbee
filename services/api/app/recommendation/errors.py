"""推荐域稳定错误码（业务码与 HTTP 状态码分离，与项目统一响应结构 code 字段对齐）。

号段约定：431xx 专用于第四阶段（推荐/知识库/商品库），避免与基础域 4xxxx 冲突。
"""
from __future__ import annotations

from typing import Any


class RecoError(Exception):
    """推荐域业务异常，统一被 API 层转换为 {code, message, data, detail, request_id}。"""

    def __init__(
        self,
        error_key: str,
        code: int,
        message: str,
        status_code: int = 400,
        detail: dict[str, Any] | None = None,
    ) -> None:
        self.error_key = error_key
        self.code = code
        self.message = message
        self.status_code = status_code
        self.detail = detail or {}
        super().__init__(message)

    def to_payload(self, request_id: str | None = None) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "code": self.code,
            "message": self.message,
            "data": None,
            "request_id": request_id,
            "detail": {"error_key": self.error_key, **self.detail},
        }
        return payload


class RecoValidationError(RecoError):
    def __init__(self, message: str, error_key: str = "RECO_VALIDATION_FAILED", detail: dict | None = None):
        super().__init__(error_key, 43101, message, 422, detail)


class RecoNotFoundError(RecoError):
    def __init__(self, message: str, error_key: str = "RECO_RESOURCE_NOT_FOUND", detail: dict | None = None):
        super().__init__(error_key, 43103, message, 404, detail)


class RecoConflictError(RecoError):
    def __init__(self, message: str, error_key: str = "RECO_STATE_CONFLICT", detail: dict | None = None):
        super().__init__(error_key, 43108, message, 409, detail)


class RecoPublishBlockedError(RecoError):
    def __init__(self, message: str, detail: dict | None = None):
        super().__init__("RECO_PUBLISH_BLOCKED", 43109, message, 409, detail)


class RecoEmbeddingNotConfiguredError(RecoError):
    def __init__(self, message: str, detail: dict | None = None):
        super().__init__("RECO_EMBEDDING_NOT_CONFIGURED", 43106, message, 503, detail)


class RecoAdminAuthError(RecoError):
    def __init__(self, message: str, error_key: str = "RECO_ADMIN_UNAUTHORIZED", status_code: int = 401):
        super().__init__(error_key, 43113 if status_code == 401 else 43112, message, status_code)


class RecoEngineNotReadyError(RecoError):
    def __init__(self, message: str, detail: dict | None = None):
        super().__init__("RECO_ENGINE_NOT_READY", 43102, message, 409, detail)
