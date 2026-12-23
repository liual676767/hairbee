"""请求上下文与统一响应结构。"""
from __future__ import annotations

import uuid
from contextvars import ContextVar
from typing import Any, Generic, TypeVar

from pydantic import BaseModel

T = TypeVar("T")

_request_id: ContextVar[str | None] = ContextVar("hairbee_request_id", default=None)


def new_request_id() -> str:
    return uuid.uuid4().hex


def set_request_id(value: str | None) -> None:
    _request_id.set(value)


def get_request_id() -> str | None:
    return _request_id.get()


class ApiResponse(BaseModel, Generic[T]):
    code: int = 0
    message: str = "ok"
    data: T | None = None
    request_id: str | None = None


def ok(data: Any = None, message: str = "ok") -> dict[str, Any]:
    return {
        "code": 0,
        "message": message,
        "data": data,
        "request_id": get_request_id(),
    }


def fail(code: int, message: str, detail: Any = None) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "code": code,
        "message": message,
        "data": None,
        "request_id": get_request_id(),
    }
    if detail is not None:
        payload["detail"] = detail
    return payload
