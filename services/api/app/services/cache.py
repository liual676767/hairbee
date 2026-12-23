"""Redis 缓存、运行锁与健康检查。

Redis 不可用时自动降级为“仅数据库”模式（记录告警，不让请求崩溃）；
分析进度始终以 PostgreSQL 中状态机为准，缓存只做短 TTL 加速。
"""
from __future__ import annotations

import json
import logging
from typing import Any

import redis
from redis.exceptions import RedisError

from ..config import Settings

logger = logging.getLogger("hairbee.cache")


class CacheService:
    def __init__(self, settings: Settings):
        self.settings = settings
        self.enabled = settings.redis_enabled
        self.prefix = settings.redis_key_prefix.rstrip(":")
        self._last_error: str | None = None
        self.client: redis.Redis | None = None
        if self.enabled:
            self.client = redis.Redis.from_url(
                settings.redis_url,
                decode_responses=True,
                socket_connect_timeout=1.0,
                socket_timeout=1.0,
                health_check_interval=30,
                protocol=2,
            )

    def _key(self, key: str) -> str:
        return f"{self.prefix}:{key.lstrip(':')}"

    def ping(self) -> bool:
        if not self.enabled or self.client is None:
            self._last_error = "disabled"
            return False
        try:
            ok = bool(self.client.ping())
            if ok:
                self._last_error = None
            return ok
        except RedisError as exc:
            self._last_error = exc.__class__.__name__
            logger.warning("Redis 不可用，缓存降级：%s", self._last_error)
            return False

    @property
    def last_error(self) -> str | None:
        return self._last_error

    def get_json(self, key: str) -> Any | None:
        if not self.enabled or self.client is None:
            return None
        try:
            raw = self.client.get(self._key(key))
            return json.loads(raw) if raw else None
        except (RedisError, json.JSONDecodeError) as exc:
            self._last_error = exc.__class__.__name__
            return None

    def set_json(self, key: str, value: Any, ttl: int | None = None) -> bool:
        if not self.enabled or self.client is None:
            return False
        try:
            self.client.set(
                self._key(key), json.dumps(value, ensure_ascii=False), ex=ttl or self.settings.cache_ttl_seconds
            )
            return True
        except (RedisError, TypeError) as exc:
            self._last_error = exc.__class__.__name__
            logger.warning("Redis 写入失败：%s", self._last_error)
            return False

    def delete(self, *keys: str) -> None:
        if not self.enabled or self.client is None or not keys:
            return
        try:
            self.client.delete(*(self._key(k) for k in keys))
        except RedisError as exc:
            self._last_error = exc.__class__.__name__

    def acquire_lock(self, key: str, token: str, ttl_seconds: int = 900) -> bool:
        """SET NX EX 运行锁，避免同一分析被重复调度。Redis 不可用时返回 True（由进程内锁兜底）。"""
        if not self.enabled or self.client is None:
            return True
        try:
            return bool(self.client.set(self._key(key), token, nx=True, ex=ttl_seconds))
        except RedisError as exc:
            self._last_error = exc.__class__.__name__
            return True

    def release_lock(self, key: str, token: str) -> None:
        if not self.enabled or self.client is None:
            return
        try:
            full = self._key(key)
            if self.client.get(full) == token:
                self.client.delete(full)
        except RedisError as exc:
            self._last_error = exc.__class__.__name__

    def renew_lock(self, key: str, token: str, ttl_seconds: int = 180) -> bool:
        """第十一阶段：仅当锁仍归当前 token 持有时续期，支持长耗时流水线。"""
        if not self.enabled or self.client is None:
            return True
        try:
            full = self._key(key)
            if self.client.get(full) == token:
                return bool(self.client.expire(full, ttl_seconds))
            return False
        except RedisError as exc:
            self._last_error = exc.__class__.__name__
            return False

    def is_locked(self, key: str) -> bool:
        """锁键是否仍存在（用于恢复流程判断任务是否由其他 worker 持有）。"""
        if not self.enabled or self.client is None:
            return False
        try:
            return bool(self.client.exists(self._key(key)))
        except RedisError as exc:
            self._last_error = exc.__class__.__name__
            return False

    def close(self) -> None:
        if self.client is not None:
            try:
                self.client.close()
            except RedisError:
                pass
