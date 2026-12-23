"""统一异常体系与业务错误码。"""
from __future__ import annotations

from typing import Any

# 业务错误码（与 HTTP 状态码分离，前端按 code 处理）
ERR_VALIDATION = 42200
ERR_UNAUTHORIZED = 40100
ERR_TOKEN_EXPIRED = 40101
ERR_TOKEN_INVALID = 40102
ERR_FORBIDDEN = 40300
ERR_DEMO_ONLY = 40310
ERR_ACCOUNT_DISABLED = 40320
ERR_NOT_FOUND = 40400
ERR_CONFLICT = 40900
ERR_RATE_LIMITED = 42900
ERR_INTERNAL = 50000
ERR_SERVICE_UNAVAILABLE = 50300
ERR_PROVIDER_NOT_CONFIGURED = 50310


class AppError(Exception):
    """可预期的业务异常，会被全局异常处理器转换为统一响应。"""

    def __init__(
        self,
        code: int,
        message: str,
        status_code: int = 400,
        *,
        detail: Any = None,
        headers: dict[str, str] | None = None,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.status_code = status_code
        self.detail = detail
        self.headers = headers or {}


class UnauthorizedError(AppError):
    def __init__(self, message: str = "登录状态已失效，请重新登录", code: int = ERR_UNAUTHORIZED) -> None:
        super().__init__(code, message, 401, headers={"WWW-Authenticate": "Bearer"})


class ForbiddenError(AppError):
    def __init__(self, message: str = "无权执行此操作", code: int = ERR_FORBIDDEN) -> None:
        super().__init__(code, message, 403)


class NotFoundError(AppError):
    def __init__(self, message: str = "资源不存在") -> None:
        super().__init__(ERR_NOT_FOUND, message, 404)


class ConflictError(AppError):
    def __init__(self, message: str = "数据已存在或状态冲突") -> None:
        super().__init__(ERR_CONFLICT, message, 409)
