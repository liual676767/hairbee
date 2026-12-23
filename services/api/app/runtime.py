"""运行时装配：PostgreSQL/pgvector、Redis、统一 AI Gateway、五个智能体与调度引擎。"""
from __future__ import annotations

import logging
from typing import Any

import httpx

from .ai.agents import (
    ContentAgent,
    HairProfileAgent,
    OrchestratorAgent,
    RecommendationAgent,
    VisionAgent,
)
from .ai.gateway import AIGateway
from .ai.knowledge import KnowledgeBase
from .config import Settings
from .db import Database
from .engine import AnalysisEngine
from .services.cache import CacheService
from .services.storage import PhotoStorage
from .services.store import Store

logger = logging.getLogger("hairbee.runtime")


class Runtime:
    def __init__(self, settings: Settings, http_transport: httpx.AsyncBaseTransport | None = None):
        self.settings = settings
        settings.ensure_directories()
        self.db = Database(settings)
        self.db.init_schema()
        self.cache = CacheService(settings)
        self.store = Store(self.db, self.cache)
        self.gateway = AIGateway(settings, recorder=self.store.record_ai_call, transport=http_transport)
        self.knowledge = KnowledgeBase(
            self.gateway, self.db.session_factory, top_k=settings.knowledge_top_k
        )
        self.knowledge.ensure_seeded()
        self.storage = PhotoStorage(settings)
        self.orchestrator = OrchestratorAgent(self.gateway, self.store)
        self.vision = VisionAgent(self.gateway, self.store)
        self.hair_profile = HairProfileAgent(self.gateway, self.store)
        self.recommendation = RecommendationAgent(self.gateway, self.store)
        self.content = ContentAgent(self.gateway, self.store)
        self.engine = AnalysisEngine(self)
        self.recovered_tasks: int = 0

    async def startup(self) -> None:
        cache_ok = self.cache.ping()
        if not cache_ok:
            logger.warning("Redis 未就绪，运行于数据库直读降级模式")
        self.recovered_tasks = self.engine.recover_interrupted()
        if self.recovered_tasks:
            logger.warning("已标记 %s 个因服务中断而停滞的任务为失败（可重试）", self.recovered_tasks)

    async def shutdown(self) -> None:
        await self.engine.shutdown()
        await self.gateway.aclose()
        self.cache.close()
        self.db.dispose()

    def health(self) -> dict[str, Any]:
        db_ok = self.db.healthcheck()
        cache_ok = self.cache.ping()
        return {"database": "ok" if db_ok else "error", "cache": "ok" if cache_ok else "degraded"}
