"""推荐结果缓存（Redis，可选降级）。

缓存键包含 dataset_version_id / index_version / 请求哈希，版本发布或回滚后 index_version 递增，
旧缓存自然失效；Redis 不可用时静默降级（cache_status=unavailable），不影响推荐主流程。
"""
from __future__ import annotations

import json
from typing import Any, Protocol

from .config import RecoSettings


class CacheBackend(Protocol):
    available: bool
    status: str

    def get_json(self, key: str) -> Any | None: ...

    def set_json(self, key: str, value: Any, ttl_seconds: int = 300) -> None: ...

    def ping(self) -> bool: ...


class NullCache:
    available = False
    status = "disabled"

    def get_json(self, key: str) -> Any | None:
        return None

    def set_json(self, key: str, value: Any, ttl_seconds: int = 300) -> None:
        return None

    def ping(self) -> bool:
        return False


class InMemoryCache:
    """测试/无 Redis 环境下可选的进程内缓存（非共享）。"""

    available = True
    status = "in_memory"

    def __init__(self) -> None:
        self._store: dict[str, Any] = {}

    def get_json(self, key: str) -> Any | None:
        return self._store.get(key)

    def set_json(self, key: str, value: Any, ttl_seconds: int = 300) -> None:
        self._store[key] = value

    def ping(self) -> bool:
        return True


class RedisCache:
    def __init__(self, url: str, *, prefix: str = "hairbee:reco:v1", socket_timeout: float = 0.5) -> None:
        self.prefix = prefix
        self.socket_timeout = socket_timeout
        self._client: Any | None = None
        self._connect_error: str | None = None
        self.available = False
        self.status = "not_initialized"
        try:
            import redis  # type: ignore

            self._client = redis.Redis.from_url(
                url, socket_connect_timeout=socket_timeout, socket_timeout=socket_timeout, decode_responses=True, protocol=2
            )
            self._client.ping()
            self.available = True
            self.status = "connected"
        except Exception as exc:  # pragma: no cover - 依赖外部服务
            self.available = False
            self.status = "unavailable"
            self._connect_error = f"{exc.__class__.__name__}: {str(exc)[:160]}"

    @property
    def connect_error(self) -> str | None:
        return self._connect_error

    def ping(self) -> bool:
        if not self._client:
            return False
        try:
            self._client.ping()
            self.available = True
            self.status = "connected"
            return True
        except Exception as exc:  # pragma: no cover
            self.available = False
            self.status = "unavailable"
            self._connect_error = f"{exc.__class__.__name__}: {str(exc)[:160]}"
            return False

    def get_json(self, key: str) -> Any | None:
        if not self.available or not self._client:
            return None
        try:
            raw = self._client.get(f"{self.prefix}:{key}")
            return json.loads(raw) if raw else None
        except Exception:  # pragma: no cover
            self.available = False
            self.status = "unavailable"
            return None

    def set_json(self, key: str, value: Any, ttl_seconds: int = 300) -> None:
        if not self.available or not self._client:
            return
        try:
            self._client.setex(f"{self.prefix}:{key}", int(ttl_seconds), json.dumps(value, ensure_ascii=False))
        except Exception:  # pragma: no cover
            self.available = False
            self.status = "unavailable"


def build_cache(settings: RecoSettings) -> CacheBackend:
    if not settings.cache_enabled:
        return NullCache()
    return RedisCache(settings.redis_url, socket_timeout=0.5)
