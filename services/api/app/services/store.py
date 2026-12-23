"""分析任务持久化操作：状态迁移（行锁 + 审计）、缓存失效、智能体运行日志。"""
from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import func, select

from ..db import Database
from ..domain.state_machine import assert_transition
from ..errors import NotFoundError
from ..models import AICall, AgentRun, Analysis, StateEvent
from .cache import CacheService

logger = logging.getLogger("hairbee.store")

_UNSET: Any = object()


def iso(value: datetime | None) -> str | None:
    if value is None:
        return None
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc).isoformat()


class Store:
    def __init__(self, db: Database, cache: CacheService):
        self.db = db
        self.cache = cache

    @staticmethod
    def snapshot_key(analysis_id: str) -> str:
        return f"analysis:{analysis_id}:snapshot"

    @staticmethod
    def state_key(analysis_id: str) -> str:
        return f"analysis:{analysis_id}:state"

    def invalidate(self, analysis_id: str) -> None:
        self.cache.delete(self.snapshot_key(analysis_id), self.state_key(analysis_id))

    # ------------------------------------------------------------------ transitions
    def transition(
        self,
        analysis_id: str,
        event: str,
        target: str,
        *,
        detail: str | None = None,
        error_code: Any = _UNSET,
        error_message: Any = _UNSET,
        missing_services: Any = _UNSET,
        degraded_services: Any = _UNSET,
        started: bool = False,
        completed: bool = False,
    ) -> str:
        """在单事务内锁定任务行并执行状态机迁移；拒绝来自过期状态的迁移。"""
        now = datetime.now(timezone.utc)
        with self.db.session() as session:
            analysis = session.scalars(
                select(Analysis).where(Analysis.id == analysis_id).with_for_update()
            ).first()
            if analysis is None:
                raise NotFoundError("分析任务不存在")
            old_state = analysis.state
            assert_transition(old_state, event, target)
            analysis.state = target
            analysis.state_version = (analysis.state_version or 0) + 1
            analysis.updated_at = now
            if error_code is not _UNSET:
                analysis.error_code = error_code
            if error_message is not _UNSET:
                analysis.error_message = error_message
            if missing_services is not _UNSET:
                analysis.missing_services = list(missing_services)
            if degraded_services is not _UNSET:
                analysis.degraded_services = list(degraded_services)
            if started:
                analysis.started_at = now
                analysis.completed_at = None
            if completed:
                analysis.completed_at = now
            session.add(
                StateEvent(
                    analysis_id=analysis_id,
                    from_state=old_state,
                    to_state=target,
                    event=event,
                    detail=detail,
                    created_at=now,
                )
            )
            session.flush()
        self.invalidate(analysis_id)
        return target

    def update_fields(self, analysis_id: str, **fields: Any) -> None:
        now = datetime.now(timezone.utc)
        with self.db.session() as session:
            analysis = session.scalars(
                select(Analysis).where(Analysis.id == analysis_id).with_for_update()
            ).first()
            if analysis is None:
                raise NotFoundError("分析任务不存在")
            for key, value in fields.items():
                if hasattr(analysis, key):
                    setattr(analysis, key, value)
            analysis.updated_at = now
            session.flush()
        self.invalidate(analysis_id)

    def add_degraded_service(self, analysis_id: str, service: str) -> None:
        with self.db.session() as session:
            analysis = session.scalars(
                select(Analysis).where(Analysis.id == analysis_id).with_for_update()
            ).first()
            if analysis is None:
                return
            current = list(analysis.degraded_services or [])
            if service not in current:
                current.append(service)
                analysis.degraded_services = current
                analysis.updated_at = datetime.now(timezone.utc)
            session.flush()
        self.invalidate(analysis_id)

    # ------------------------------------------------------------------ agent runs
    def start_run(
        self,
        *,
        analysis_id: str,
        agent: str,
        step: str,
        prompt_version: str,
        prompt_hash: str,
        input_json: dict[str, Any],
    ) -> str:
        with self.db.session() as session:
            previous = session.scalar(
                select(func.count())
                .select_from(AgentRun)
                .where(AgentRun.analysis_id == analysis_id, AgentRun.agent == agent, AgentRun.step == step)
            )
            run = AgentRun(
                analysis_id=analysis_id,
                agent=agent,
                step=step,
                attempt=int(previous or 0) + 1,
                status="running",
                prompt_version=prompt_version,
                prompt_hash=prompt_hash,
                input_json=input_json,
            )
            session.add(run)
            session.flush()
            return run.id

    def finish_run(
        self,
        run_id: str,
        *,
        status: str,
        output_json: dict[str, Any] | None = None,
        error_code: str | None = None,
        error_message: str | None = None,
        latency_ms: int | None = None,
        provider: str | None = None,
        model: str | None = None,
    ) -> None:
        with self.db.session() as session:
            run = session.get(AgentRun, run_id)
            if run is None:
                return
            run.status = status
            run.output_json = output_json
            run.error_code = error_code
            run.error_message = error_message
            run.latency_ms = latency_ms
            run.provider = provider
            run.model = model
            run.finished_at = datetime.now(timezone.utc)
            session.flush()

    def record_ai_call(self, record: dict[str, Any]) -> None:
        """AIGateway 的落库回调；任何异常由网关捕获，不会影响业务响应。"""
        allowed = {
            "request_id",
            "analysis_id",
            "agent",
            "step",
            "modality",
            "provider",
            "model",
            "attempt",
            "is_fallback",
            "status",
            "latency_ms",
            "prompt_tokens",
            "completion_tokens",
            "total_tokens",
            "cost_cny",
            "usage_reported",
            "pricing_configured",
            "error_code",
            "error_message",
        }
        data = {k: v for k, v in record.items() if k in allowed}
        data.setdefault("attempt", 1)
        data.setdefault("cost_cny", 0.0)
        with self.db.session() as session:
            session.add(AICall(**data))
            session.flush()

    def analysis_usage(self, analysis_id: str) -> tuple[float, int]:
        """第十阶段预算护栏：返回该分析在数据库中的累计费用（CNY）与计费调用次数。"""
        with self.db.session() as session:
            row = session.execute(
                select(func.coalesce(func.sum(AICall.cost_cny), 0.0), func.count(AICall.id)).where(
                    AICall.analysis_id == analysis_id,
                    AICall.status.in_(("success", "invalid_output")),
                )
            ).one()
        return float(row[0] or 0.0), int(row[1] or 0)
