"""推荐结果缓存（Redis，可选降级）。

缓存键包含 dataset_version_id / index_version / 请求哈希，版本发布或回滚后 index_version 递增，
旧缓存自然失效；Redis 不可用时静默降级（cache_status=unavailable），不影响推荐主流程。
"""
from __future__ import annotations

import json
import time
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
    # 第十一阶段：故障后冷却重试间隔（秒）。原实现一旦某次请求异常就把 available 永久置 False，
    # 之后所有推荐永久绕过缓存，直到进程重启；现在冷却后自动 ping 探测恢复。
    RETRY_INTERVAL_SECONDS = 5.0

    def __init__(self, url: str, *, prefix: str = "hairbee:reco:v1", socket_timeout: float = 0.5) -> None:
        self.prefix = prefix
        self.socket_timeout = socket_timeout
        self._client: Any | None = None
        self._connect_error: str | None = None
        self.available = False
        self.status = "not_initialized"
        self._next_retry_at = 0.0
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
            self._connect_error = None
            return True
        except Exception as exc:  # pragma: no cover
            self.available = False
            self.status = "unavailable"
            self._connect_error = f"{exc.__class__.__name__}: {str(exc)[:160]}"
            return False

    def _ensure_available(self) -> bool:
        """可用时直接返回 True；不可用时按冷却间隔尝试一次恢复探测。"""
        if self.available and self._client:
            return True
        if not self._client:
            return False
        now = time.monotonic()
        if now < self._next_retry_at:
            return False
        self._next_retry_at = now + self.RETRY_INTERVAL_SECONDS
        return self.ping()

    def _mark_unavailable(self, exc: Exception) -> None:
        self.available = False
        self.status = "unavailable"
        self._connect_error = f"{exc.__class__.__name__}: {str(exc)[:160]}"
        self._next_retry_at = time.monotonic() + self.RETRY_INTERVAL_SECONDS

    def get_json(self, key: str) -> Any | None:
        if not self._ensure_available():
            return None
        try:
            raw = self._client.get(f"{self.prefix}:{key}")
            return json.loads(raw) if raw else None
        except Exception as exc:  # pragma: no cover
            self._mark_unavailable(exc)
            return None

    def set_json(self, key: str, value: Any, ttl_seconds: int = 300) -> None:
        if not self._ensure_available():
            return
        try:
            self._client.setex(f"{self.prefix}:{key}", int(ttl_seconds), json.dumps(value, ensure_ascii=False))
        except Exception as exc:  # pragma: no cover
            self._mark_unavailable(exc)


def build_cache(settings: RecoSettings) -> CacheBackend:
    if not settings.cache_enabled:
        return NullCache()
    return RedisCache(settings.redis_url, socket_timeout=0.5)
