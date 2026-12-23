"""Redis 异步客户端：缓存、登录限流、任务状态预留。"""
from __future__ import annotations

import logging
import asyncio
from typing import Any

from redis.asyncio import Redis

from app.core.config import settings

logger = logging.getLogger(__name__)

_client: Redis | None = None


def get_redis() -> Redis:
    global _client
    if _client is None:
        # 第十一阶段：必须设置连接/读写超时，Redis 黑洞时不能拖死登录限流与健康探针
        _client = Redis.from_url(
            settings.REDIS_URL,
            encoding="utf-8",
            decode_responses=True,
            protocol=2,
            socket_timeout=1.5,
            socket_connect_timeout=1.5,
            retry_on_timeout=False,
            health_check_interval=30,
        )
    return _client


async def ping_redis() -> bool:
    try:
        # 第十一阶段：即使 socket 超时未生效，也硬性把探针限制在 1.5 秒内，避免拖死健康检查/看板
        return bool(await asyncio.wait_for(get_redis().ping(), timeout=1.5))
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
