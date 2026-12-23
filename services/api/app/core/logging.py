"""结构化日志：JSON 行格式、请求链路 ID、敏感信息脱敏。"""
from __future__ import annotations

import json
import logging
import re
import sys
from datetime import datetime, timezone
from typing import Any

from app.core.config import settings
from app.core.response import get_request_id

_PHONE_RE = re.compile(r"(?<!\d)(1[3-9]\d)\d{4}(\d{4})(?!\d)")
_EMAIL_RE = re.compile(r"([A-Za-z0-9._%+-])[A-Za-z0-9._%+-]*(@[A-Za-z0-9.-]+\.[A-Za-z]{2,})")
_SECRET_RE = re.compile(
    r"(?i)(bearer\s+[A-Za-z0-9._\-]+|sk-[A-Za-z0-9]{8,}|(?:password|passwd|secret|token|api[_-]?key)[\"'\s:=]+[^\s,\"}]+)"
)


def mask_phone(value: str | None) -> str | None:
    if not value:
        return value
    return _PHONE_RE.sub(r"\1****\2", value)


def mask_email(value: str | None) -> str | None:
    if not value or "@" not in value:
        return value
    name, domain = value.split("@", 1)
    if len(name) <= 1:
        return f"*@{domain}"
    return f"{name[0]}***@{domain}"


def mask_account(value: str | None) -> str | None:
    if not value:
        return value
    if "@" in value:
        return mask_email(value)
    return mask_phone(value)


def mask_text(value: str) -> str:
    value = _SECRET_RE.sub("[REDACTED]", value)
    value = _PHONE_RE.sub(r"\1****\2", value)
    value = _EMAIL_RE.sub(lambda m: f"{m.group(1)}***{m.group(2)}", value)
    return value


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "ts": datetime.now(timezone.utc).isoformat(timespec="milliseconds"),
            "level": record.levelname,
            "logger": record.name,
            "message": mask_text(record.getMessage()),
            "request_id": get_request_id(),
        }
        for key in ("method", "path", "status", "duration_ms", "client_ip", "event", "task_id", "user_id"):
            value = getattr(record, key, None)
            if value is not None:
                payload[key] = value
        if record.exc_info:
            payload["exc"] = mask_text(self.formatException(record.exc_info))
        return json.dumps(payload, ensure_ascii=False)


class ReadableFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        rid = get_request_id()
        base = f"{self.formatTime(record, '%Y-%m-%d %H:%M:%S')} | {record.levelname:<7} | {record.name}"
        if rid:
            base += f" | req={rid[:8]}"
        return f"{base} | {mask_text(record.getMessage())}"


def setup_logging() -> None:
    root = logging.getLogger()
    if root.handlers:
        root.handlers.clear()
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(JsonFormatter() if settings.LOG_JSON else ReadableFormatter())
    root.addHandler(handler)
    root.setLevel(settings.LOG_LEVEL.upper())
    for noisy in ("uvicorn.access", "uvicorn.error", "sqlalchemy.engine"):
        logging.getLogger(noisy).handlers = []
        logging.getLogger(noisy).propagate = False if noisy == "uvicorn.access" else True
    # 屏蔽 httpx 请求明细，避免日志中带出敏感参数
    logging.getLogger("httpx").setLevel(logging.WARNING)
