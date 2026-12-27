"""运行时装配：PostgreSQL/pgvector、Redis、统一 AI Gateway、五个智能体与调度引擎。"""
from __future__ import annotations

import asyncio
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
from .evaluation import EvaluationRunner
from .registry import ModelRegistry
from .services.cache import CacheService
from .services.storage import PhotoStorage
from .services.store import Store
from .tuning import TuningService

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
        self.gateway.set_budget_lookup(self.store.analysis_usage)
        self.registry = ModelRegistry(self.db, self.gateway)
        self.registry.ensure_seeded()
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
        # 第十阶段：模型优化与微调预留（训练样本治理，不执行真实训练）与独立评测执行器
        self.tuning = TuningService(self.db)
        self.evaluator = EvaluationRunner(self)
        self.recovered_tasks: int = 0
        self._sweeper_task: asyncio.Task | None = None

    async def startup(self) -> None:
        cache_ok = self.cache.ping()
        if not cache_ok:
            logger.warning("Redis 未就绪，运行于数据库直读降级模式")
        self.recovered_tasks = self.engine.recover_interrupted()
        if self.recovered_tasks:
            logger.warning("已标记 %s 个因服务中断而停滞的任务为失败（可重试）", self.recovered_tasks)
        # 第十一阶段：周期清理失联 worker 的孤儿任务 & 重新调度长时间滞留 queued 的任务
        self._sweeper_task = asyncio.create_task(self._sweep_loop(), name="hairbee-orphan-sweeper")

    async def _sweep_loop(self) -> None:
        while True:
            await asyncio.sleep(60)
            try:
                stale = self.engine.recover_stale_active(300.0)
                requeued = self.engine.resubmit_orphaned_queued(90.0)
                if stale or requeued:
                    logger.warning("孤儿任务清理：标记失败 %s 个，重新调度 %s 个", stale, requeued)
                from .services.photo_retention import sweep
                await asyncio.to_thread(sweep, self)
                synced = self.registry.sync_defaults()
                if synced:
                    logger.info("模型默认版本同步：%s", ", ".join(synced))
            except asyncio.CancelledError:
                raise
            except Exception:  # noqa: BLE001 - 清理异常不应终止服务
                logger.exception("孤儿任务清理循环异常")

    async def shutdown(self) -> None:
        if self._sweeper_task is not None and not self._sweeper_task.done():
            self._sweeper_task.cancel()
            try:
                await self._sweeper_task
            except asyncio.CancelledError:
                pass
        await self.engine.shutdown()
        await self.gateway.aclose()
        self.cache.close()
        self.db.dispose()

    def health(self) -> dict[str, Any]:
        db_ok = self.db.healthcheck()
        cache_ok = self.cache.ping()
        return {"database": "ok" if db_ok else "error", "cache": "ok" if cache_ok else "degraded"}
