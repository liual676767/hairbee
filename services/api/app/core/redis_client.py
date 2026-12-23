"""Redis 异步客户端：缓存、登录限流、任务状态预留。"""
from __future__ import annotations

import logging
from typing import Any

from redis.asyncio import Redis

from app.core.config import settings

logger = logging.getLogger(__name__)

_client: Redis | None = None


def get_redis() -> Redis:
    global _client
    if _client is None:
        _client = Redis.from_url(settings.REDIS_URL, encoding="utf-8", decode_responses=True, protocol=2)
    return _client


async def ping_redis() -> bool:
    try:
        return bool(await get_redis().ping())
    except Exception as exc:  # noqa: BLE001
        logger.warning("Redis 不可用: %s", exc)
        return False


async def close_redis() -> None:
    global _client
    if _client is not None:
        await _client.aclose()
        _client = None


async def get_json(key: str) -> Any | None:
    try:
        import json

        raw = await get_redis().get(key)
        return json.loads(raw) if raw else None
    except Exception as exc:  # noqa: BLE001
        logger.warning("Redis 读取失败 key=%s: %s", key, exc)
        return None


async def set_json(key: str, value: Any, ttl_seconds: int) -> None:
    try:
        import json

        await get_redis().set(key, json.dumps(value, ensure_ascii=False), ex=ttl_seconds)
    except Exception as exc:  # noqa: BLE001
        logger.warning("Redis 写入失败 key=%s: %s", key, exc)
