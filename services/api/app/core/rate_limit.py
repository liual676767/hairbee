"""基于 Redis 的固定窗口限流（生产环境故障时拒绝请求）。"""
from __future__ import annotations

import asyncio
import logging

from fastapi import Request

from app.core.config import settings
from app.core.exceptions import ERR_RATE_LIMITED, AppError
from app.core.redis_client import get_redis

logger = logging.getLogger(__name__)


def client_ip(request: Request) -> str:
    """返回用于限流的客户端 IP。

    第十一阶段：不再无条件信任 X-Forwarded-For 第一段（攻击者每次换一个 XFF 即可绕过
    登录限流）。仅当配置了 TRUSTED_PROXY_HOPS>0 时，按从右向左的代理跳数取真实客户端 IP。
    """
    peer = request.client.host if request.client else "unknown"
    hops = settings.TRUSTED_PROXY_HOPS
    if hops > 0:
        forwarded = request.headers.get("x-forwarded-for", "")
        parts = [p.strip() for p in forwarded.split(",") if p.strip()]
        if parts:
            idx = len(parts) - hops
            return parts[idx] if 0 <= idx < len(parts) else parts[0]
    return peer


async def enforce_rate_limit(request: Request, scope: str, limit: int | None = None) -> None:
    if not settings.RATE_LIMIT_ENABLED:
        return
    max_requests = limit or settings.RATE_LIMIT_LOGIN_PER_MINUTE
    key = f"hairbee:rl:{scope}:{client_ip(request)}"
    try:
        redis = get_redis()

        async def _window() -> tuple[int, int]:
            current = await redis.incr(key)
            if current == 1:
                await redis.expire(key, 60)
            ttl = await redis.ttl(key)
            return int(current), int(ttl or 0)

        # 限制 Redis 故障时的等待时间
        current, ttl = await asyncio.wait_for(_window(), timeout=1.5)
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
        logger.warning("限流组件不可用 error_type=%s", type(exc).__name__)
        if settings.is_production:
            raise AppError(50300, "请求保护服务暂不可用，请稍后重试", 503) from exc
