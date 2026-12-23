"""应用级错误定义。"""
from __future__ import annotations


class ServiceError(Exception):
    """带稳定错误码与 HTTP 状态码的业务异常。"""

    def __init__(self, code: str, message: str, status_code: int = 400, details: dict | None = None):
        self.code = code
        self.message = message
        self.status_code = status_code
        self.details = details or {}
        super().__init__(message)


class NotFoundError(ServiceError):
    def __init__(self, message: str = "资源不存在"):
        super().__init__("NOT_FOUND", message, 404)


class ConflictError(ServiceError):
    def __init__(self, code: str, message: str, details: dict | None = None):
        super().__init__(code, message, 409, details)


class PayloadTooLargeError(ServiceError):
    def __init__(self, message: str):
        super().__init__("PHOTO_TOO_LARGE", message, 413)
