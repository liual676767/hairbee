"""基于 Redis 的固定窗口限流（故障时降级放行并记录告警）。"""
from __future__ import annotations

import logging

from fastapi import Request

from app.core.config import settings
from app.core.exceptions import ERR_RATE_LIMITED, AppError
from app.core.redis_client import get_redis

logger = logging.getLogger(__name__)


def client_ip(request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


async def enforce_rate_limit(request: Request, scope: str, limit: int | None = None) -> None:
    if not settings.RATE_LIMIT_ENABLED:
        return
    max_requests = limit or settings.RATE_LIMIT_LOGIN_PER_MINUTE
    key = f"hairbee:rl:{scope}:{client_ip(request)}"
    try:
        redis = get_redis()
        current = await redis.incr(key)
        if current == 1:
            await redis.expire(key, 60)
        ttl = await redis.ttl(key)
        if current > max_requests:
            retry_after = max(ttl, 1)
            raise AppError(
                code=ERR_RATE_LIMITED,
                message=f"操作过于频繁，请 {retry_after} 秒后再试",
                status_code=429,
                headers={"Retry-After": str(retry_after)},
            )
    except AppError:
        raise
    except Exception as exc:  # noqa: BLE001
        logger.warning("限流组件不可用，本次请求放行: %s", exc)
