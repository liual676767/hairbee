"""调用日志、智能体运行日志、状态事件与费用统计查询。"""
from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import case, func, select

from ..db import Database
from ..models import AICall, AgentRun, Analysis, StateEvent
from .store import iso

ERROR_STATUSES = ("timeout", "error", "rate_limited", "auth_error", "invalid_response", "invalid_output")


def _clean(value: Any) -> Any:
    if isinstance(value, datetime):
        return iso(value)
    if isinstance(value, Decimal):
        return float(value)
    return value


def _row_dict(row: Any) -> dict[str, Any]:
    return {k: _clean(v) for k, v in row._mapping.items()}


def list_runs(db: Database, analysis_id: str) -> list[dict[str, Any]]:
    with db.session() as session:
        rows = session.scalars(
            select(AgentRun).where(AgentRun.analysis_id == analysis_id).order_by(AgentRun.started_at.asc(), AgentRun.id.asc())
        ).all()
        return [
            {
                "id": r.id,
                "agent": r.agent,
                "step": r.step,
                "attempt": r.attempt,
                "status": r.status,
                "prompt_version": r.prompt_version,
                "prompt_hash": r.prompt_hash,
                "provider": r.provider,
                "model": r.model,
                "input": r.input_json or {},
                "output": r.output_json,
                "error_code": r.error_code,
                "error_message": r.error_message,
                "latency_ms": r.latency_ms,
                "started_at": iso(r.started_at),
                "finished_at": iso(r.finished_at),
            }
            for r in rows
        ]


def list_events(db: Database, analysis_id: str) -> list[dict[str, Any]]:
    with db.session() as session:
        rows = session.scalars(
            select(StateEvent)
            .where(StateEvent.analysis_id == analysis_id)
            .order_by(StateEvent.created_at.asc(), StateEvent.id.asc())
        ).all()
        return [
            {
                "id": e.id,
                "from_state": e.from_state,
                "to_state": e.to_state,
                "event": e.event,
                "detail": e.detail,
                "created_at": iso(e.created_at),
            }
            for e in rows
        ]


def list_ai_calls(db: Database, analysis_id: str | None = None, limit: int = 100) -> list[dict[str, Any]]:
    limit = max(1, min(limit, 300))
    with db.session() as session:
        stmt = select(AICall).order_by(AICall.created_at.desc(), AICall.id.desc()).limit(limit)
        if analysis_id:
            stmt = stmt.where(AICall.analysis_id == analysis_id)
        rows = session.scalars(stmt).all()
        return [
            {
                "id": c.id,
                "request_id": c.request_id,
                "analysis_id": c.analysis_id,
                "agent": c.agent,
                "step": c.step,
                "modality": c.modality,
                "provider": c.provider,
                "model": c.model,
                "attempt": c.attempt,
                "is_fallback": c.is_fallback,
                "status": c.status,
                "latency_ms": c.latency_ms,
                "prompt_tokens": c.prompt_tokens,
                "completion_tokens": c.completion_tokens,
                "total_tokens": c.total_tokens,
                "cost_cny": round(float(c.cost_cny or 0.0), 8),
                "usage_reported": c.usage_reported,
                "pricing_configured": c.pricing_configured,
                "error_code": c.error_code,
                "error_message": c.error_message,
                "created_at": iso(c.created_at),
            }
            for c in rows
        ]


def _scope_filter(stmt, analysis_id: str | None):
    return stmt.where(AICall.analysis_id == analysis_id) if analysis_id else stmt


def get_ai_stats(db: Database, analysis_id: str | None = None) -> dict[str, Any]:
    success_case = case((AICall.status == "success", 1), else_=0)
    error_case = case((AICall.status.in_(ERROR_STATUSES), 1), else_=0)
    unconfigured_case = case((AICall.status == "unconfigured", 1), else_=0)
    invalid_case = case((AICall.status == "invalid_output", 1), else_=0)
    fallback_case = case((AICall.is_fallback.is_(True), 1), else_=0)
    priced_case = case((AICall.pricing_configured.is_(True), 1), else_=0)
    usage_case = case((AICall.usage_reported.is_(True), 1), else_=0)

    agg_cols = [
        func.count(AICall.id).label("calls"),
        func.coalesce(func.sum(success_case), 0).label("success_calls"),
        func.coalesce(func.sum(error_case), 0).label("error_calls"),
        func.coalesce(func.sum(unconfigured_case), 0).label("unconfigured_calls"),
        func.coalesce(func.sum(invalid_case), 0).label("invalid_output_calls"),
        func.coalesce(func.sum(fallback_case), 0).label("fallback_calls"),
        func.coalesce(func.sum(priced_case), 0).label("priced_calls"),
        func.coalesce(func.sum(usage_case), 0).label("usage_reported_calls"),
        func.coalesce(func.sum(AICall.prompt_tokens), 0).label("prompt_tokens"),
        func.coalesce(func.sum(AICall.completion_tokens), 0).label("completion_tokens"),
        func.coalesce(func.sum(AICall.total_tokens), 0).label("total_tokens"),
        func.coalesce(func.sum(AICall.cost_cny), 0.0).label("cost_cny"),
        func.coalesce(func.avg(AICall.latency_ms), 0.0).label("avg_latency_ms"),
    ]

    with db.session() as session:
        totals_row = session.execute(_scope_filter(select(*agg_cols), analysis_id)).one()
        totals = _row_dict(totals_row)
        totals["cost_cny"] = round(float(totals["cost_cny"] or 0.0), 8)
        totals["avg_latency_ms"] = round(float(totals["avg_latency_ms"] or 0.0), 1)
        totals["success_rate"] = (
            round(float(totals["success_calls"]) / float(totals["calls"]), 4) if totals["calls"] else 0.0
        )

        def grouped(group_col, label_name: str) -> list[dict[str, Any]]:
            stmt = _scope_filter(select(group_col.label(label_name), *agg_cols).group_by(group_col), analysis_id)
            out: list[dict[str, Any]] = []
            for row in session.execute(stmt).all():
                item = _row_dict(row)
                item[label_name] = item[label_name] or "unknown"
                item["cost_cny"] = round(float(item["cost_cny"] or 0.0), 8)
                item["avg_latency_ms"] = round(float(item["avg_latency_ms"] or 0.0), 1)
                out.append(item)
            out.sort(key=lambda x: (-x["calls"], str(x[label_name])))
            return out

        by_modality = grouped(AICall.modality, "modality")
        by_agent = grouped(AICall.agent, "agent")
        by_model = grouped(AICall.model, "model")

        err_stmt = (
            select(AICall)
            .where(AICall.status.in_(tuple(ERROR_STATUSES) + ("unconfigured",)))
            .order_by(AICall.created_at.desc())
            .limit(12)
        )
        err_stmt = _scope_filter(err_stmt, analysis_id)
        recent = session.scalars(err_stmt).all()
        recent_errors = [
            {
                "id": c.id,
                "analysis_id": c.analysis_id,
                "agent": c.agent,
                "modality": c.modality,
                "provider": c.provider,
                "model": c.model,
                "status": c.status,
                "error_code": c.error_code,
                "error_message": c.error_message,
                "attempt": c.attempt,
                "created_at": iso(c.created_at),
            }
            for c in recent
        ]

    return {
        "scope": f"analysis:{analysis_id}" if analysis_id else "all",
        "analysis_id": analysis_id,
        "totals": totals,
        "by_modality": by_modality,
        "by_agent": by_agent,
        "by_model": by_model,
        "recent_errors": recent_errors,
    }
