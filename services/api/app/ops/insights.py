"""Real database-backed analytics for the OPC operations centre.

No numbers on the operations dashboard are random or hard-coded. Every metric
below is computed from the application database. Cost figures are explicitly
labelled as estimates unless the upstream invoice/contract price was recorded.
"""
from __future__ import annotations

import json
import re
import uuid
from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal
from typing import Any
from zoneinfo import ZoneInfo

from sqlalchemy import text
from sqlalchemy.engine import Engine

TZ = ZoneInfo("Asia/Shanghai")
AGENT_ORDER = ["OrchestratorAgent", "VisionAgent", "HairProfileAgent", "RecommendationAgent", "ContentAgent"]


def _iso(value: Any) -> Any:
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, uuid.UUID):
        return str(value)
    return value


def _serial(value: Any) -> Any:
    if isinstance(value, dict):
        return {k: _serial(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_serial(v) for v in value]
    return _iso(value)


def _rows(conn, sql: str, params: dict[str, Any] | None = None) -> list[dict[str, Any]]:
    return [_serial(dict(r)) for r in conn.execute(text(sql), params or {}).mappings().all()]


def _one(conn, sql: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
    row = conn.execute(text(sql), params or {}).mappings().first()
    return _serial(dict(row)) if row else {}


def _scalar(conn, sql: str, params: dict[str, Any] | None = None) -> Any:
    return _iso(conn.execute(text(sql), params or {}).scalar())


def _money(value: Any) -> float:
    try:
        return float(value or 0)
    except (TypeError, ValueError):
        return 0.0


def _as_dict(value: Any) -> dict[str, Any]:
    if isinstance(value, dict):
        return value
    if isinstance(value, str):
        try:
            parsed = json.loads(value)
            return parsed if isinstance(parsed, dict) else {}
        except Exception:
            return {}
    return {}


def _as_list(value: Any) -> list[Any]:
    if isinstance(value, list):
        return value
    if isinstance(value, str):
        try:
            parsed = json.loads(value)
            return parsed if isinstance(parsed, list) else []
        except Exception:
            return []
    return []


def _day_bounds(day: date) -> tuple[datetime, datetime]:
    start = datetime.combine(day, time.min, tzinfo=TZ)
    return start.astimezone(timezone.utc), (start + timedelta(days=1)).astimezone(timezone.utc)


def _month_bounds(day: date) -> tuple[datetime, datetime]:
    first = day.replace(day=1)
    nxt = (first.replace(day=28) + timedelta(days=4)).replace(day=1)
    return _day_bounds(first)[0], _day_bounds(nxt)[0]


_SENSITIVE_KEY = re.compile(r"(password|passwd|secret|token|phone|contact|mobile|email|nickname|realname|real_name|username|birthday|avatar|image|photo|base64|id_card|idcard)", re.I)
_PHONE_RE = re.compile(r"(?<!\d)1[3-9]\d{9}(?!\d)")
_EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
_ID_RE = re.compile(r"(?<!\d)\d{17}[\dXx](?!\d)")
_DATA_IMAGE_RE = re.compile(r"data:image/[^;]+;base64,[A-Za-z0-9+/=\s]+")


def sanitize_for_ops(value: Any, *, depth: int = 0, max_items: int = 12, max_string: int = 220) -> Any:
    """Whitelist-free redaction for stage inputs/outputs shown in the console.

    It is intentionally conservative: keys that often carry personal data or
    image payloads are masked entirely; free text is length-limited and common
    identifiers (phone/email/ID/base64 image) are stripped.
    """
    if depth > 4:
        return "…（层级过深已省略）"
    if value is None or isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return value
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, str):
        if len(value) > 4000 and re.fullmatch(r"[A-Za-z0-9+/=\s]+", value):
            return f"[二进制/编码内容已脱敏，长度 {len(value)}]"
        out = _DATA_IMAGE_RE.sub("[图片数据已脱敏]", value)
        out = _ID_RE.sub("[身份证号已脱敏]", out)
        out = _PHONE_RE.sub("[手机号已脱敏]", out)
        out = _EMAIL_RE.sub("[邮箱已脱敏]", out)
        if len(out) > max_string:
            return out[:max_string] + f"…（截断，原文 {len(out)} 字）"
        return out
    if isinstance(value, list):
        items = [sanitize_for_ops(v, depth=depth + 1, max_items=max_items, max_string=max_string) for v in value[:max_items]]
        if len(value) > max_items:
            items.append(f"…（另有 {len(value) - max_items} 项已省略）")
        return items
    if isinstance(value, dict):
        out: dict[str, Any] = {}
        entries = list(value.items())
        for k, v in entries[: max_items * 3]:
            key = str(k)
            if _SENSITIVE_KEY.search(key):
                out[key] = "***已脱敏***"
            else:
                out[key] = sanitize_for_ops(v, depth=depth + 1, max_items=max_items, max_string=max_string)
        if len(entries) > max_items * 3:
            out["_truncated_keys"] = len(entries) - max_items * 3
        return out
    return sanitize_for_ops(str(value), depth=depth + 1, max_items=max_items, max_string=max_string)


class InsightsService:
    def __init__(self, engine: Engine):
        self.engine = engine

    # ------------------------------------------------------------------ overview
    def overview(self) -> dict[str, Any]:
        today = datetime.now(TZ).date()
        day_start, day_end = _day_bounds(today)
        month_start, _ = _month_bounds(today)
        now_utc = datetime.now(timezone.utc)
        with self.engine.connect() as conn:
            metrics = {
                "users_total": _scalar(conn, "SELECT COUNT(*) FROM users WHERE NOT is_demo AND status <> 'deleted'"),
                "users_today": _scalar(conn, "SELECT COUNT(*) FROM users WHERE NOT is_demo AND status <> 'deleted' AND created_at >= :s AND created_at < :e", {"s": day_start, "e": day_end}),
                "analyses_total": _scalar(conn, "SELECT COUNT(*) FROM analyses"),
                "analyses_today": _scalar(conn, "SELECT COUNT(*) FROM analyses WHERE created_at >= :s AND created_at < :e", {"s": day_start, "e": day_end}),
                "analyses_done": _scalar(conn, "SELECT COUNT(*) FROM analyses WHERE state IN ('completed','completed_degraded')"),
                "product_favorites": _scalar(conn, "SELECT COUNT(*) FROM uc_favorites WHERE item_type='product'"),
                "care_plans": _scalar(conn, "SELECT COUNT(*) FROM uc_care_plans"),
                "checkins": _scalar(conn, "SELECT COUNT(*) FROM uc_checkins"),
                "reports_total": _scalar(conn, "SELECT COUNT(*) FROM reports"),
                "products_total": _scalar(conn, "SELECT COUNT(*) FROM reco_products"),
                "products_active": _scalar(conn, "SELECT COUNT(*) FROM reco_products WHERE is_active AND NOT is_demo AND review_status = 'approved' AND dataset_version_id IN (SELECT id FROM reco_dataset_versions WHERE is_current AND status='published')"),
                "knowledge_total": _scalar(conn, "SELECT COUNT(*) FROM reco_kb_documents"),
                "knowledge_approved": _scalar(conn, "SELECT COUNT(*) FROM reco_kb_documents WHERE review_status = 'approved'"),
                "knowledge_pending": _scalar(conn, "SELECT COUNT(*) FROM reco_kb_documents WHERE review_status = 'pending'"),
                "feedback_pending": _scalar(conn, "SELECT COUNT(*) FROM uc_feedback WHERE COALESCE(status, 'pending') NOT IN ('resolved','replied','closed')"),
                "content_pending": _scalar(conn, "SELECT COUNT(*) FROM ops_content_items WHERE status = 'pending_review'"),
                "agents_enabled": _scalar(conn, "SELECT COUNT(*) FROM ops_agent_configs WHERE enabled = TRUE"),
                "ai_calls_today": _scalar(conn, "SELECT COUNT(*) FROM ai_calls WHERE created_at >= :s AND created_at < :e", {"s": day_start, "e": day_end}),
                "ai_cost_cny_today": round(_money(_scalar(conn, "SELECT COALESCE(SUM(cost_cny),0) FROM ai_calls WHERE created_at >= :s AND created_at < :e", {"s": day_start, "e": day_end})), 6),
                "ai_cost_cny_month": round(_money(_scalar(conn, "SELECT COALESCE(SUM(cost_cny),0) FROM ai_calls WHERE created_at >= :s", {"s": month_start})), 6),
                "ai_tokens_today": _scalar(conn, "SELECT COALESCE(SUM(total_tokens),0) FROM ai_calls WHERE created_at >= :s AND created_at < :e", {"s": day_start, "e": day_end}),
            }
            dates = [today - timedelta(days=i) for i in range(13, -1, -1)]
            first = _day_bounds(dates[0])[0]
            # 使用 UTC 加固定 +08:00 偏移，兼容未安装完整 IANA 时区库的精简 PostgreSQL 发行版。
            shanghai = "((created_at AT TIME ZONE 'UTC') + INTERVAL '8 hours')"
            users_daily = {str(r["day"]): r["n"] for r in _rows(conn, f"SELECT ({shanghai})::date AS day, COUNT(*) AS n FROM users WHERE NOT is_demo AND status <> 'deleted' AND created_at >= :s GROUP BY 1", {"s": first})}
            analyses_daily = {str(r["day"]): r["n"] for r in _rows(conn, f"SELECT ({shanghai})::date AS day, COUNT(*) AS n FROM analyses WHERE created_at >= :s GROUP BY 1", {"s": first})}
            reports_daily = {str(r["day"]): r["n"] for r in _rows(conn, f"SELECT ({shanghai})::date AS day, COUNT(*) AS n FROM reports WHERE created_at >= :s GROUP BY 1", {"s": first})}
            cost_daily = {str(r["day"]): round(_money(r["cost"]), 6) for r in _rows(conn, f"SELECT ({shanghai})::date AS day, COALESCE(SUM(cost_cny),0) AS cost FROM ai_calls WHERE created_at >= :s GROUP BY 1", {"s": first})}
            states = _rows(conn, "SELECT state AS name, COUNT(*) AS value FROM analyses GROUP BY state ORDER BY value DESC")
            categories = _rows(conn, "SELECT COALESCE(NULLIF(category,''),'未分类') AS name, COUNT(*) AS value FROM uc_feedback GROUP BY 1 ORDER BY value DESC")
            recent = _rows(
                conn,
                "SELECT a.id, a.nickname, a.state, a.error_code, a.created_at, a.completed_at, "
                "(SELECT COUNT(*)::int FROM reports r WHERE r.analysis_id = a.id) AS report_count, "
                "(SELECT COALESCE(SUM(c.cost_cny),0) FROM ai_calls c WHERE c.analysis_id = a.id) AS cost_cny "
                "FROM analyses a ORDER BY a.created_at DESC LIMIT 8",
            )
            alerts = self._alerts(conn)
            audit_recent = _rows(
                conn,
                "SELECT l.id, l.actor_type, l.action, l.resource, l.resource_id, l.created_at, u.username AS actor_username "
                "FROM audit_logs l LEFT JOIN admin_users u ON u.id = l.actor_id ORDER BY l.created_at DESC LIMIT 8",
            )
        return {
            "generated_at": now_utc.isoformat(),
            "timezone": "Asia/Shanghai",
            "metrics": metrics,
            "trend": {
                "dates": [str(d) for d in dates],
                "users": [users_daily.get(str(d), 0) for d in dates],
                "analyses": [analyses_daily.get(str(d), 0) for d in dates],
                "reports": [reports_daily.get(str(d), 0) for d in dates],
                "ai_cost_cny": [cost_daily.get(str(d), 0) for d in dates],
            },
            "analysis_states": states,
            "feedback_categories": categories,
            "recent_analyses": recent,
            "recent_audit": audit_recent,
            "alerts": alerts,
        }

    # --------------------------------------------------------------------- cost
    def cost(self) -> dict[str, Any]:
        today = datetime.now(TZ).date()
        now_utc = datetime.now(timezone.utc)
        day_start, _ = _day_bounds(today)
        month_start, _ = _month_bounds(today)
        last30 = _day_bounds(today - timedelta(days=29))[0]
        last12_month_start, _ = _month_bounds((today.replace(day=1) - timedelta(days=330)).replace(day=1))
        with self.engine.connect() as conn:
            settings = {r["key"]: r["value"] for r in _rows(conn, "SELECT key, value FROM ops_settings")}
            agg_sql = (
                "SELECT COUNT(*) AS calls, "
                "COUNT(*) FILTER (WHERE status = 'success') AS success_calls, "
                "COUNT(*) FILTER (WHERE status <> 'success') AS failed_calls, "
                "COALESCE(SUM(total_tokens),0) AS tokens, COALESCE(SUM(prompt_tokens),0) AS prompt_tokens, "
                "COALESCE(SUM(completion_tokens),0) AS completion_tokens, "
                "COALESCE(SUM(cost_cny),0) AS cost_cny, "
                "COALESCE(SUM(cost_cny) FILTER (WHERE status <> 'success'),0) AS failed_cost_cny, "
                "AVG(latency_ms) FILTER (WHERE latency_ms IS NOT NULL) AS avg_latency_ms, "
                "percentile_cont(0.9) WITHIN GROUP (ORDER BY latency_ms) FILTER (WHERE latency_ms IS NOT NULL) AS p90_latency_ms, "
                "COUNT(*) FILTER (WHERE COALESCE(pricing_configured,FALSE) = FALSE) AS estimated_calls, "
                "COUNT(*) FILTER (WHERE COALESCE(pricing_configured,FALSE) = TRUE) AS priced_calls "
                "FROM ai_calls WHERE created_at >= :s AND created_at < :e"
            )
            all_time = _one(conn, agg_sql.replace("WHERE created_at >= :s AND created_at < :e", ""))
            today_stat = _one(conn, agg_sql, {"s": day_start, "e": now_utc})
            month_stat = _one(conn, agg_sql, {"s": month_start, "e": now_utc})
            daily_rows = _rows(
                conn,
                "SELECT (((created_at AT TIME ZONE 'UTC') + INTERVAL '8 hours'))::date::text AS day, COUNT(*) AS calls, "
                "COUNT(*) FILTER (WHERE status <> 'success') AS failed_calls, "
                "COALESCE(SUM(total_tokens),0) AS tokens, COALESCE(SUM(cost_cny),0) AS cost_cny "
                "FROM ai_calls WHERE created_at >= :s GROUP BY 1 ORDER BY 1",
                {"s": last30},
            )
            daily = {r["day"]: r for r in daily_rows}
            days = [today - timedelta(days=i) for i in range(29, -1, -1)]
            monthly_rows = _rows(
                conn,
                "SELECT to_char((created_at AT TIME ZONE 'UTC') + INTERVAL '8 hours','YYYY-MM') AS month, COUNT(*) AS calls, "
                "COALESCE(SUM(total_tokens),0) AS tokens, COALESCE(SUM(cost_cny),0) AS cost_cny "
                "FROM ai_calls WHERE created_at >= :s GROUP BY 1 ORDER BY 1",
                {"s": last12_month_start},
            )
            by_agent = _rows(
                conn,
                "SELECT COALESCE(agent,'(未标记)') AS agent, COUNT(*) AS calls, "
                "COUNT(*) FILTER (WHERE status='success') AS success_calls, "
                "COUNT(*) FILTER (WHERE status<>'success') AS failed_calls, "
                "COALESCE(SUM(total_tokens),0) AS tokens, COALESCE(SUM(cost_cny),0) AS cost_cny, "
                "COALESCE(SUM(cost_cny) FILTER (WHERE status<>'success'),0) AS failed_cost_cny, "
                "AVG(latency_ms) AS avg_latency_ms, "
                "percentile_cont(0.9) WITHIN GROUP (ORDER BY latency_ms) FILTER (WHERE latency_ms IS NOT NULL) AS p90_latency_ms "
                "FROM ai_calls GROUP BY COALESCE(agent,'(未标记)') ORDER BY cost_cny DESC",
            )
            by_model = _rows(
                conn,
                "SELECT COALESCE(model,'(未标记)') AS model, COALESCE(provider,'') AS provider, "
                "COALESCE(modality,'') AS modality, COUNT(*) AS calls, "
                "COALESCE(SUM(total_tokens),0) AS tokens, COALESCE(SUM(cost_cny),0) AS cost_cny, "
                "COUNT(*) FILTER (WHERE COALESCE(pricing_configured,FALSE)=FALSE) AS estimated_calls "
                "FROM ai_calls GROUP BY 1,2,3 ORDER BY cost_cny DESC",
            )
            by_analysis = _rows(
                conn,
                "SELECT c.analysis_id, COUNT(*) AS calls, COALESCE(SUM(c.cost_cny),0) AS cost_cny, "
                "COALESCE(SUM(c.total_tokens),0) AS tokens, COALESCE(SUM(c.latency_ms),0) AS latency_ms, "
                "MAX(c.created_at) AS completed_at "
                "FROM ai_calls c WHERE c.analysis_id IS NOT NULL GROUP BY c.analysis_id ORDER BY completed_at DESC LIMIT 30",
            )
            per_detection = _one(
                conn,
                "SELECT AVG(s.cost_cny) AS avg_cost_cny, AVG(s.tokens) AS avg_tokens, COUNT(*) AS sampled_analyses "
                "FROM (SELECT analysis_id, SUM(cost_cny) AS cost_cny, SUM(total_tokens) AS tokens FROM ai_calls "
                "WHERE analysis_id IS NOT NULL GROUP BY analysis_id) s",
            )
            configured = _rows(
                conn,
                "SELECT id, model_key, display_name, provider, model_name, modality, input_price_per_million, "
                "output_price_per_million, image_price_per_call, embedding_price_per_million, currency, "
                "is_default, enabled, is_estimated, price_source, notes, updated_at FROM ops_model_configs ORDER BY is_default DESC, modality, id",
            )
        daily_budget = _money(settings.get("ai_daily_budget_cny", 50))
        monthly_budget = _money(settings.get("ai_monthly_budget_cny", 500))
        today_cost = _money(today_stat.get("cost_cny"))
        month_cost = _money(month_stat.get("cost_cny"))
        total_calls = int(all_time.get("calls") or 0)
        estimated_calls = int(all_time.get("estimated_calls") or 0)
        is_estimated = estimated_calls > 0 or total_calls == 0

        def stat_ratio(stat: dict[str, Any], budget: float) -> float | None:
            return round(_money(stat.get("cost_cny")) / budget * 100, 2) if budget > 0 else None

        return {
            "generated_at": now_utc.isoformat(),
            "currency": "CNY",
            "is_estimated": is_estimated,
            "cost_basis": (
                "估算费用：存在未配置真实单价的调用，或尚无调用记录；不能视为服务商正式账单"
                if is_estimated
                else "已配置单价的调用记录（仍以服务商账单为准）"
            ),
            "summary": {
                "total_calls": total_calls,
                "success_calls": int(all_time.get("success_calls") or 0),
                "failed_calls": int(all_time.get("failed_calls") or 0),
                "success_rate": round(int(all_time.get("success_calls") or 0) / total_calls * 100, 2) if total_calls else None,
                "total_tokens": int(all_time.get("tokens") or 0),
                "estimated_calls": estimated_calls,
                "priced_calls": int(all_time.get("priced_calls") or 0),
                "total_cost_cny": round(_money(all_time.get("cost_cny")), 6),
                "failed_cost_cny": round(_money(all_time.get("failed_cost_cny")), 6),
                "avg_latency_ms": round(float(all_time.get("avg_latency_ms") or 0), 1) if all_time.get("avg_latency_ms") is not None else None,
                "p90_latency_ms": round(float(all_time.get("p90_latency_ms") or 0), 1) if all_time.get("p90_latency_ms") is not None else None,
                "cost_per_call_cny": round(_money(all_time.get("cost_cny")) / total_calls, 6) if total_calls else None,
                "cost_per_detection_cny": round(_money(per_detection.get("avg_cost_cny")), 6) if per_detection.get("avg_cost_cny") is not None else None,
                "avg_tokens_per_detection": round(_money(per_detection.get("avg_tokens")), 1) if per_detection.get("avg_tokens") is not None else None,
                "sampled_analyses": int(per_detection.get("sampled_analyses") or 0),
            },
            "today": {"calls": int(today_stat.get("calls") or 0), "cost_cny": round(today_cost, 6), "tokens": int(today_stat.get("tokens") or 0), "budget_cny": daily_budget, "budget_pct": stat_ratio(today_stat, daily_budget)},
            "month": {"calls": int(month_stat.get("calls") or 0), "cost_cny": round(month_cost, 6), "tokens": int(month_stat.get("tokens") or 0), "budget_cny": monthly_budget, "budget_pct": stat_ratio(month_stat, monthly_budget)},
            "daily": [
                {
                    "date": str(d),
                    "calls": int((daily.get(str(d)) or {}).get("calls") or 0),
                    "failed_calls": int((daily.get(str(d)) or {}).get("failed_calls") or 0),
                    "tokens": int((daily.get(str(d)) or {}).get("tokens") or 0),
                    "cost_cny": round(_money((daily.get(str(d)) or {}).get("cost_cny")), 6),
                    "is_estimated": True,
                }
                for d in days
            ],
            "monthly": [{"month": r["month"], "calls": r["calls"], "tokens": r["tokens"], "cost_cny": round(_money(r["cost_cny"]), 6)} for r in monthly_rows],
            "by_agent": [
                {
                    **r,
                    "cost_cny": round(_money(r.get("cost_cny")), 6),
                    "failed_cost_cny": round(_money(r.get("failed_cost_cny")), 6),
                    "success_rate": round(int(r.get("success_calls") or 0) / int(r["calls"]) * 100, 2) if r.get("calls") else None,
                    "avg_latency_ms": round(float(r["avg_latency_ms"]), 1) if r.get("avg_latency_ms") is not None else None,
                    "p90_latency_ms": round(float(r["p90_latency_ms"]), 1) if r.get("p90_latency_ms") is not None else None,
                }
                for r in by_agent
            ],
            "by_model": [{**r, "cost_cny": round(_money(r.get("cost_cny")), 6), "is_estimated": True} for r in by_model],
            "recent_detections": [{**r, "cost_cny": round(_money(r.get("cost_cny")), 6)} for r in by_analysis],
            "pricing": configured,
        }

    # ------------------------------------------------------------------ monitor
    def monitor(self) -> dict[str, Any]:
        now_utc = datetime.now(timezone.utc)
        since = now_utc - timedelta(hours=24)
        with self.engine.connect() as conn:
            configs = _rows(conn, "SELECT agent_key, display_name, description, role, enabled, model_key, updated_at FROM ops_agent_configs")
            default_text = _scalar(conn, "SELECT model_key FROM ops_model_configs WHERE modality='text' AND is_default=TRUE ORDER BY enabled DESC LIMIT 1") or "deepseek-v4-flash"
            runs24 = _rows(
                conn,
                "SELECT agent, COUNT(*) AS runs, COUNT(*) FILTER (WHERE status='success') AS success_runs, "
                "AVG(latency_ms) AS avg_run_ms FROM agent_runs WHERE started_at >= :s GROUP BY agent",
                {"s": since},
            )
            calls24 = _rows(
                conn,
                "SELECT agent, COUNT(*) AS calls, COUNT(*) FILTER (WHERE status='success') AS success_calls, "
                "COALESCE(SUM(total_tokens),0) AS tokens, COALESCE(SUM(cost_cny),0) AS cost_cny, "
                "AVG(latency_ms) AS avg_latency_ms FROM ai_calls WHERE created_at >= :s GROUP BY agent",
                {"s": since},
            )
            running = _rows(
                conn,
                "SELECT r.id, r.analysis_id, r.agent, r.step, r.status, r.started_at, r.latency_ms "
                "FROM agent_runs r WHERE r.status IN ('running','queued','pending','started') ORDER BY r.started_at DESC LIMIT 20",
            )
            last_runs = _rows(
                conn,
                "SELECT DISTINCT ON (agent) agent, id, analysis_id, step, status, started_at, finished_at, latency_ms "
                "FROM agent_runs ORDER BY agent, started_at DESC",
            )
            tasks = _rows(
                conn,
                "SELECT a.id, a.nickname, a.state, a.error_code, a.created_at, a.started_at, a.completed_at, a.updated_at, "
                "(SELECT COUNT(*)::int FROM agent_runs r WHERE r.analysis_id = a.id) AS run_count, "
                "(SELECT COUNT(*)::int FROM ai_calls c WHERE c.analysis_id = a.id) AS call_count, "
                "(SELECT COALESCE(SUM(c.total_tokens),0) FROM ai_calls c WHERE c.analysis_id = a.id) AS tokens, "
                "(SELECT COALESCE(SUM(c.cost_cny),0) FROM ai_calls c WHERE c.analysis_id = a.id) AS cost_cny, "
                "(SELECT MAX(c.created_at) FROM ai_calls c WHERE c.analysis_id = a.id) AS last_call_at "
                "FROM analyses a ORDER BY a.created_at DESC LIMIT 30",
            )
            active_count = _scalar(conn, "SELECT COUNT(*) FROM analyses WHERE state IN ('queued','running')")
        run_map = {str(r["agent"]).lower(): r for r in runs24}
        call_map = {str(r["agent"]).lower(): r for r in calls24}
        last_map = {str(r["agent"]).lower(): r for r in last_runs}
        running_map: dict[str, int] = {}
        for r in running:
            running_map[str(r["agent"]).lower()] = running_map.get(str(r["agent"]).lower(), 0) + 1
        agents: list[dict[str, Any]] = []
        configured_keys = {c["agent_key"].lower() for c in configs}
        for key in AGENT_ORDER + sorted(configured_keys - {k.lower() for k in AGENT_ORDER}):
            cfg = next((c for c in configs if str(c["agent_key"]).lower() == key.lower()), None)
            if not cfg:
                continue
            lk = str(cfg["agent_key"]).lower()
            rr = run_map.get(lk) or {}
            cr = call_map.get(lk) or {}
            lr = last_map.get(lk)
            is_running = running_map.get(lk, 0) > 0
            total = int(cr.get("calls") or rr.get("runs") or 0)
            success = int(cr.get("success_calls") or rr.get("success_runs") or 0)
            enabled = bool(cfg.get("enabled"))
            agents.append({
                "agent_key": cfg["agent_key"],
                "display_name": cfg.get("display_name") or cfg["agent_key"],
                "description": cfg.get("description") or "",
                "role": cfg.get("role") or "",
                "enabled": enabled,
                "model_key": cfg.get("model_key") or default_text,
                "status": "disabled" if not enabled else ("running" if is_running else "idle"),
                "running_tasks": running_map.get(lk, 0),
                "calls_24h": int(cr.get("calls") or 0),
                "runs_24h": int(rr.get("runs") or 0),
                "success_rate_24h": round(success / total * 100, 2) if total else None,
                "avg_latency_ms_24h": round(float(cr.get("avg_latency_ms") or rr.get("avg_run_ms") or 0), 1) if (cr.get("avg_latency_ms") is not None or rr.get("avg_run_ms") is not None) else None,
                "tokens_24h": int(cr.get("tokens") or 0),
                "cost_cny_24h": round(_money(cr.get("cost_cny")), 6),
                "last_run": lr or None,
            })
        return {
            "generated_at": now_utc.isoformat(),
            "poll_interval_ms": 5000,
            "summary": {
                "agents_total": len(agents),
                "agents_enabled": sum(1 for a in agents if a["enabled"]),
                "agents_running": sum(1 for a in agents if a["status"] == "running"),
                "running_agent_steps": len(running),
                "active_tasks": int(active_count or 0),
                "calls_24h": sum(int(c.get("calls") or 0) for c in calls24),
                "tokens_24h": sum(int(c.get("tokens") or 0) for c in calls24),
                "cost_cny_24h": round(sum(_money(c.get("cost_cny")) for c in calls24), 6),
                "is_estimated": True,
            },
            "agents": agents,
            "active_steps": running,
            "tasks": [{**t, "cost_cny": round(_money(t.get("cost_cny")), 6)} for t in tasks],
        }

    def task_trace(self, analysis_id: str) -> dict[str, Any]:
        with self.engine.connect() as conn:
            task = _one(conn, "SELECT id, nickname, state, error_code, error_message, created_at, started_at, completed_at, updated_at FROM analyses WHERE id = :id", {"id": analysis_id})
            if not task:
                raise LookupError(analysis_id)
            runs = _rows(conn, "SELECT * FROM agent_runs WHERE analysis_id = :id ORDER BY started_at NULLS LAST, id", {"id": analysis_id})
            calls = _rows(conn, "SELECT * FROM ai_calls WHERE analysis_id = :id ORDER BY created_at NULLS LAST, id", {"id": analysis_id})
            reports = _rows(conn, "SELECT id, version, status, created_at, updated_at FROM reports WHERE analysis_id = :id ORDER BY version DESC", {"id": analysis_id})
            links = _rows(conn, "SELECT version_tag, template_id, created_at FROM ops_analysis_questionnaire_links WHERE analysis_id = :id", {"id": analysis_id})
        steps: list[dict[str, Any]] = []
        for r in runs:
            steps.append({
                "kind": "agent_run", "id": r.get("id"), "agent": r.get("agent"), "step": r.get("step"),
                "attempt": r.get("attempt"), "status": r.get("status"), "provider": r.get("provider"), "model": r.get("model"),
                "prompt_version": r.get("prompt_version"), "started_at": r.get("started_at"), "finished_at": r.get("finished_at"),
                "duration_ms": r.get("latency_ms"), "error_code": r.get("error_code"), "error_message": sanitize_for_ops(r.get("error_message")),
                "input_summary": sanitize_for_ops(_as_dict(r.get("input_json")) if isinstance(r.get("input_json"), str) else r.get("input_json")),
                "output_summary": sanitize_for_ops(_as_dict(r.get("output_json")) if isinstance(r.get("output_json"), str) else r.get("output_json")),
                "timestamp": r.get("started_at"),
            })
        for c in calls:
            steps.append({
                "kind": "ai_call", "id": c.get("id"), "agent": c.get("agent"), "step": c.get("step"),
                "status": c.get("status"), "provider": c.get("provider"), "model": c.get("model"), "modality": c.get("modality"),
                "duration_ms": c.get("latency_ms"), "timestamp": c.get("created_at"),
                "attempt": c.get("attempt"), "is_fallback": c.get("is_fallback"),
                "tokens": {"prompt": c.get("prompt_tokens"), "completion": c.get("completion_tokens"), "total": c.get("total_tokens")},
                "cost_cny": _money(c.get("cost_cny")), "pricing_configured": bool(c.get("pricing_configured")),
                "error_code": c.get("error_code"), "error_message": sanitize_for_ops(c.get("error_message")),
                "input_summary": {"说明": "模型调用层不保存原始提示词；阶段输入见相邻 agent_run 的脱敏摘要"},
                "output_summary": sanitize_for_ops({"status": c.get("status"), "usage_reported": c.get("usage_reported"), "error": c.get("error_message")}),
            })
        steps.sort(key=lambda s: str(s.get("timestamp") or ""))
        for s in steps:
            s.pop("timestamp", None)
        total_cost = round(sum(_money(c.get("cost_cny")) for c in calls), 6)
        return {
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "task": task, "questionnaire_links": links, "reports": reports,
            "steps": steps,
            "summary": {
                "steps": len(steps), "agent_runs": len(runs), "ai_calls": len(calls),
                "total_tokens": sum(int(c.get("total_tokens") or 0) for c in calls),
                "total_cost_cny": total_cost, "is_estimated": any(not bool(c.get("pricing_configured")) for c in calls) or not calls,
                "duration_ms": sum(_money(s.get("duration_ms")) for s in steps),
            },
            "redaction_note": "阶段输入/输出摘要已脱敏：手机号、邮箱、证件号、联系方式、图片及用户标识不展示原文；长文本截断。",
        }

    # ---------------------------------------------------------------- assistant
    def _settings(self, conn) -> dict[str, Any]:
        return {r["key"]: r["value"] for r in _rows(conn, "SELECT key, value FROM ops_settings")}

    def _alerts(self, conn) -> dict[str, Any]:
        settings = self._settings(conn)
        threshold = int(settings.get("product_completeness_threshold") or 80)
        stale_days = int(settings.get("product_price_stale_days") or 90)
        pending_knowledge = _rows(conn, "SELECT id, doc_uid, title, kb_code, review_status, updated_at FROM reco_kb_documents WHERE review_status = 'pending' ORDER BY updated_at DESC LIMIT 8")
        stale_products = _rows(
            conn,
            "SELECT id, product_uid, name, brand, price_cents, updated_at, "
            "EXTRACT(DAY FROM (now() - updated_at))::int AS age_days "
            "FROM reco_products WHERE is_active = TRUE AND updated_at < now() - make_interval(days => :days) "
            "ORDER BY updated_at ASC LIMIT 10",
            {"days": stale_days},
        )
        incomplete = []
        # 第十一阶段：把 12 项完整度判断下推到 SQL（一条聚合查询 + 窗口计数），只取不完整的前 12 条明细，
        # 避免全表拉取商品并逐行相关子查询。
        def _txt(col: str) -> str:
            return f"CASE WHEN COALESCE(BTRIM({col}::text), '') = '' THEN 1 ELSE 0 END"

        def _arr(col: str) -> str:
            return (
                f"CASE WHEN jsonb_typeof({col}) = 'array' THEN CASE WHEN jsonb_array_length({col}) = 0 THEN 1 ELSE 0 END ELSE 1 END"
            )

        missing_expr = " + ".join(
            [
                _txt("name"), _txt("brand"), _txt("category"),
                "CASE WHEN price_cents IS NULL OR price_cents = 0 THEN 1 ELSE 0 END",
                "CASE WHEN net_content_ml IS NULL THEN 1 ELSE 0 END",
                _txt("description"), _arr("target_hair_types"), _arr("target_scalp_types"), _arr("efficacy_tags"),
                _txt("usage"), _txt("cautions"), _txt("purchase_url"),
            ]
        )
        incompleteness_rows = _rows(
            conn,
            "SELECT id, name, brand, category, price_cents, net_content_ml, description, target_hair_types, "
            "target_scalp_types, efficacy_tags, usage, cautions, purchase_url, "
            f"({missing_expr}) AS missing_count, COUNT(*) OVER () AS incomplete_total "
            "FROM reco_products WHERE is_active = TRUE "
            f"AND ({missing_expr}) * 100 >= :threshold * 12 "
            "ORDER BY missing_count DESC, id ASC LIMIT 12",
            {"threshold": threshold},
        )
        incomplete_total = int(incompleteness_rows[0]["incomplete_total"]) if incompleteness_rows else 0
        for p in incompleteness_rows:
            report = self.product_completeness(p)
            if report["score"] < threshold:
                incomplete.append({"id": p["id"], "name": p.get("name"), "score": report["score"], "missing": report["missing"]})
        incomplete.sort(key=lambda x: x["score"])
        pending_content = _rows(conn, "SELECT id, title, content_type, source, status, created_at FROM ops_content_items WHERE status = 'pending_review' ORDER BY created_at DESC LIMIT 8")
        pending_feedback = _rows(conn, "SELECT id, category, content, status, created_at FROM uc_feedback WHERE COALESCE(status,'pending') NOT IN ('resolved','replied','closed') ORDER BY created_at DESC LIMIT 8")
        return {
            "pending_knowledge": {"count": _scalar(conn, "SELECT COUNT(*) FROM reco_kb_documents WHERE review_status='pending'"), "items": pending_knowledge},
            "stale_prices": {"count": len(stale_products), "stale_days": stale_days, "items": [{**p, "age_days": int(p.get("age_days") or 0)} for p in stale_products], "rule": f"上架商品价格/资料超过 {stale_days} 天未更新即提醒复核"},
            "incomplete_products": {"count": incomplete_total, "threshold": threshold, "items": incomplete[:12]},
            "pending_content": {"count": _scalar(conn, "SELECT COUNT(*) FROM ops_content_items WHERE status='pending_review'"), "items": pending_content},
            "pending_feedback": {"count": len(pending_feedback), "items": pending_feedback},
        }

    @staticmethod
    def product_completeness(product: dict[str, Any]) -> dict[str, Any]:
        """Same twelve checks as OpsService.product_completeness."""
        checks = [
            ("name", "商品名称"), ("brand", "品牌"), ("category", "品类"),
            ("price_cents", "价格"), ("net_content_ml", "规格"), ("description", "商品描述"),
            ("target_hair_types", "适用发质"), ("target_scalp_types", "适用头皮"),
            ("efficacy_tags", "功效标签"), ("usage", "使用方法"), ("cautions", "注意事项"), ("purchase_url", "购买链接"),
        ]
        missing: list[str] = []
        for key, label in checks:
            value = product.get(key)
            if isinstance(value, (list, tuple)):
                ok = len(value) > 0
            elif isinstance(value, str):
                ok = bool(value.strip())
            elif key == "price_cents":
                ok = value not in (None, 0)
            else:
                ok = value is not None
            if not ok:
                missing.append(label)
        score = int(round(100 * (len(checks) - len(missing)) / len(checks)))
        return {"score": score, "missing": missing, "level": "good" if score >= 80 else ("warn" if score >= 60 else "poor")}

    def _period(self, conn, start: datetime, end: datetime) -> dict[str, Any]:
        params = {"s": start, "e": end}
        # 第十一阶段：12 次串行往返合并为一次聚合查询（各表按时间范围走索引后标量子查询/聚合）。
        row = _rows(
            conn,
            "SELECT "
            "(SELECT COUNT(*) FROM users WHERE NOT is_demo AND status <> 'deleted' AND created_at >= :s AND created_at < :e) AS new_users, "
            "(SELECT COUNT(*) FROM analyses WHERE created_at >= :s AND created_at < :e) AS analyses, "
            "(SELECT COUNT(*) FROM analyses WHERE created_at >= :s AND created_at < :e AND state='done') AS analyses_done, "
            "(SELECT COUNT(*) FROM reports WHERE created_at >= :s AND created_at < :e) AS reports, "
            "(SELECT COUNT(*) FROM uc_feedback WHERE created_at >= :s AND created_at < :e) AS feedback, "
            "(SELECT COUNT(*) FROM reco_recommendations WHERE created_at >= :s AND created_at < :e) AS recommendations, "
            "(SELECT COUNT(*) FROM ai_calls WHERE created_at >= :s AND created_at < :e) AS ai_calls, "
            "(SELECT COUNT(*) FROM ai_calls WHERE created_at >= :s AND created_at < :e AND status <> 'success') AS ai_failed, "
            "(SELECT COALESCE(SUM(total_tokens),0) FROM ai_calls WHERE created_at >= :s AND created_at < :e) AS ai_tokens, "
            "(SELECT COALESCE(SUM(cost_cny),0) FROM ai_calls WHERE created_at >= :s AND created_at < :e) AS ai_cost_cny",
            params,
        )
        data = dict(row[0]) if row else {}
        result = {k: int(data.get(k) or 0) for k in ("new_users", "analyses", "analyses_done", "reports", "feedback", "recommendations", "ai_calls", "ai_failed", "ai_tokens")}
        result["ai_cost_cny"] = round(_money(float(data.get("ai_cost_cny") or 0.0)), 6)
        result["revenue_cny"] = (
            round(_money(_scalar(conn, "SELECT COALESCE(SUM(amount_cents),0) FROM uc_membership_orders WHERE created_at >= :s AND created_at < :e AND status IN ('paid','completed','success')", params)) / 100, 2)
            if self._table_exists(conn, "uc_membership_orders")
            else None
        )
        return result

    @staticmethod
    def _table_exists(conn, name: str) -> bool:
        return bool(conn.execute(text("SELECT to_regclass(:n)"), {"n": "public." + name}).scalar())

    def _needs(self, conn) -> list[dict[str, Any]]:
        links = _rows(conn, "SELECT submitted_payload FROM ops_analysis_questionnaire_links ORDER BY created_at DESC LIMIT 1000")
        counts: dict[str, dict[str, int]] = {}
        # Keys mirror ``Questionnaire.model_dump()`` stored in the version link.
        # Older drafts may still carry the former label-style keys; keep those
        # aliases so historical demand analysis remains readable.
        labels = {
            "hair_type": "发质类型", "scalp_oiliness": "头皮出油", "scalp_type": "头皮类型",
            "scalp_itching": "头皮瘙痒", "scalp_feeling": "头皮感受", "scalp_sensitivity": "头皮敏感度",
            "dandruff": "头屑情况", "hair_loss": "掉发量", "hair_loss_duration": "掉发持续时间",
            "thinning_areas": "稀疏部位", "hair_concerns": "头发困扰", "scalp_concerns": "头皮困扰",
            "chemical_treatment": "化学处理史", "dye_frequency": "烫染频率", "wash_frequency": "洗护频率",
            "care_goals": "养护目标", "desired_effects": "期望功效", "routine_preference": "护理偏好",
            "fragrance_preference": "香型偏好", "special_conditions": "特殊情况", "budget": "预算区间",
        }
        budgets: dict[str, int] = {}
        for row in links:
            payload = _as_dict(row.get("submitted_payload"))
            data = _as_dict(payload.get("data")) or payload.get("answers") or payload
            for key, label in labels.items():
                val = data.get(key)
                vals = val if isinstance(val, list) else ([val] if val not in (None, "") else [])
                for v in vals[:10]:
                    if isinstance(v, (str, int, float)) and str(v).strip():
                        bucket = counts.setdefault(key, {})
                        bucket[str(v).strip()] = bucket.get(str(v).strip(), 0) + 1
            lo, hi = data.get("budget_min_cny"), data.get("budget_max_cny")
            if lo is not None or hi is not None:
                try:
                    band = f"¥{float(lo):g}" if lo is not None else "不限"
                    band += "–" if lo is not None and hi is not None else ("以内" if hi is not None else "以上")
                    band += f"¥{float(hi):g}" if hi is not None else ""
                    budgets[band] = budgets.get(band, 0) + 1
                except (TypeError, ValueError):
                    pass
        out: list[dict[str, Any]] = []
        for key, label in labels.items():
            bucket = counts.get(key) or {}
            for value, count in sorted(bucket.items(), key=lambda kv: -kv[1])[:5]:
                out.append({"dimension": label, "value": value, "count": count})
        for value, count in sorted(budgets.items(), key=lambda kv: -kv[1])[:5]:
            out.append({"dimension": "预算区间", "value": value, "count": count})
        return out

    def _faqs(self, conn) -> list[dict[str, Any]]:
        rows = _rows(
            conn,
            "SELECT category, LEFT(TRIM(content), 120) AS question, COUNT(*) AS mentions, MAX(created_at) AS last_seen "
            "FROM uc_feedback WHERE content IS NOT NULL AND TRIM(content) <> '' GROUP BY category, LEFT(TRIM(content), 120) "
            "ORDER BY mentions DESC, last_seen DESC LIMIT 12",
        )
        return rows

    def _feedback_categories(self, conn) -> list[dict[str, Any]]:
        return _rows(conn, "SELECT COALESCE(NULLIF(category,''),'未分类') AS category, COUNT(*) AS count FROM uc_feedback GROUP BY 1 ORDER BY count DESC")

    def _report_draft(self, report_type: str, admin_id: Any, request_id: str | None) -> dict[str, Any]:
        now = datetime.now(TZ)
        today = now.date()
        if report_type == "weekly":
            end_day = today
            start_day = today - timedelta(days=6)
            prev_start_day = today - timedelta(days=13)
            prev_end_day = today - timedelta(days=7)
            label = f"每周运营报告（{start_day} 至 {end_day}）"
            report_key = "weekly"
            content_type = "article"
        else:
            end_day = today
            start_day = today
            prev_start_day = today - timedelta(days=1)
            prev_end_day = today - timedelta(days=1)
            label = f"每日运营摘要（{today}）"
            report_key = "daily"
            content_type = "post"
        start = _day_bounds(start_day)[0]
        end = _day_bounds(end_day + timedelta(days=1))[0]
        prev_start = _day_bounds(prev_start_day)[0]
        prev_end = _day_bounds(prev_end_day + timedelta(days=1))[0]
        with self.engine.begin() as conn:
            cur = self._period(conn, start, end)
            prev = self._period(conn, prev_start, prev_end)
            alerts = self._alerts(conn)
            top_categories = _rows(conn, "SELECT COALESCE(NULLIF(category,''),'未分类') AS name, COUNT(*) AS value FROM uc_feedback WHERE created_at >= :s AND created_at < :e GROUP BY 1 ORDER BY value DESC LIMIT 5", {"s": start, "e": end})
            top_products = _rows(conn, "SELECT name, brand, price_cents FROM reco_products WHERE is_active=TRUE AND review_status='approved' ORDER BY updated_at DESC LIMIT 3")
            lines = [
                f"# {label}", "",
                "> 本稿由小蜜运营助手基于数据库实时统计生成，未调用外部生成模型；发布前须经人工审核。", "",
                "## 核心数据", "",
                f"- 新增用户：{cur['new_users']}（上一周期 {prev['new_users']}）",
                f"- 发起发质检测：{cur['analyses']}，完成 {cur['analyses_done']}（上一周期发起 {prev['analyses']}）",
                f"- 新增报告：{cur['reports']}，新增反馈：{cur['feedback']}",
                f"- AI 调用 {cur['ai_calls']} 次，失败 {cur['ai_failed']} 次，Token {cur['ai_tokens']}，估算费用 ¥{cur['ai_cost_cny']:.4f}（非正式账单）",
                f"- 新增推荐任务：{cur['recommendations']}",
                "", "## 待办提醒", "",
                f"- 待审核知识 {alerts['pending_knowledge']['count']} 条；待审内容 {alerts['pending_content']['count']} 条；待处理反馈 {alerts['pending_feedback']['count']} 条",
                f"- 价格/资料需复核商品 {alerts['stale_prices']['count']} 款（超过 {alerts['stale_prices']['stale_days']} 天）；信息完整度不足 {alerts['incomplete_products']['count']} 款",
                "", "## 用户反馈分类", "",
            ]
            lines += [f"- {c['name']}：{c['value']} 条" for c in top_categories] or ["- 本周期暂无用户反馈"]
            lines += ["", "## 商品运营建议草稿", ""]
            lines += [f"- 可围绕「{p['name']}」（{p['brand']}，¥{_money(p['price_cents'])/100:.2f}）整理真实成分与适用人群说明；发布前核对商品库信息。" for p in top_products] or ["- 当前没有已上架且审核通过的商品"]
            lines += ["", "## 审核说明", "", "- 内容为数据摘要和运营草稿，不构成医疗建议；所有价格、功效与库存信息以审核后的真实资料为准。"]
            body = "\n".join(lines)
            summary = f"新增用户 {cur['new_users']}、检测 {cur['analyses']} 次、AI 估算费用 ¥{cur['ai_cost_cny']:.4f}；待审核知识 {alerts['pending_knowledge']['count']} 条。"
            draft_id = str(uuid.uuid4())
            conn.execute(text(
                "INSERT INTO ops_content_items (id,title,content_type,channel,summary,body,status,source,created_by,created_at,updated_at) "
                "VALUES (:id,:title,:ct,'in_app',:summary,:body,'pending_review','assistant',:by,now(),now())"
            ), {"id": draft_id, "title": label, "ct": content_type, "summary": summary, "body": body, "by": str(admin_id) if admin_id else "ops_assistant"})
            report_id = str(uuid.uuid4())
            conn.execute(text(
                "INSERT INTO ops_assistant_reports (id,report_type,title,summary,sections,metrics,status,generation_mode,model_key,data_as_of,created_by,created_at,updated_at) "
                "VALUES (:id,:rt,:title,:summary,CAST(:sections AS jsonb),CAST(:metrics AS jsonb),'draft','database_summary','no_external_model',:asof,:by,now(),now())"
            ), {
                "id": report_id, "rt": report_key, "title": label, "summary": summary,
                "sections": json.dumps({"markdown": body, "current": cur, "previous": prev, "alerts": alerts, "feedback_categories": top_categories}, ensure_ascii=False),
                "metrics": json.dumps(cur, ensure_ascii=False), "asof": now,
                "by": str(admin_id) if admin_id else "ops_assistant",
            })
            audit_ctx = self._audit_conn_factory(conn)
            self._audit(audit_ctx, admin_id, "ops.assistant.generate", "ops_assistant_reports", report_id, {"report_type": report_type, "content_draft_id": draft_id, "generation_mode": "database_summary"}, request_id)
        return {"report_id": report_id, "content_id": draft_id, "report_type": report_key, "status": "pending_review", "title": label, "summary": summary, "body": body}

    @staticmethod
    def _audit_conn_factory(conn):
        return conn

    @staticmethod
    def _audit(conn, admin_id: Any, action: str, resource: str, resource_id: Any, detail: dict[str, Any], request_id: str | None = None) -> None:
        from .service import OpsService
        # audit() expects an object with .execute(text, params); a Connection fits.
        OpsService.audit.__func__(None, conn, {"id": admin_id} if admin_id else None, action, resource, resource_id, detail, request_id)

    def assistant_overview(self) -> dict[str, Any]:
        today = datetime.now(TZ).date()
        day_start, day_end = _day_bounds(today)
        week_start = _day_bounds(today - timedelta(days=6))[0]
        prev_start = _day_bounds(today - timedelta(days=13))[0]
        prev_end = _day_bounds(today - timedelta(days=6))[0]
        with self.engine.connect() as conn:
            settings = self._settings(conn)
            daily_stats = self._period(conn, day_start, day_end)
            week_stats = self._period(conn, week_start, day_end)
            prev_stats = self._period(conn, prev_start, prev_end)
            alerts = self._alerts(conn)
            needs = self._needs(conn)
            faqs = self._faqs(conn)
            categories = self._feedback_categories(conn)
            pending_knowledge = alerts["pending_knowledge"]["items"]
            price_alerts = alerts["stale_prices"]
            completeness = alerts["incomplete_products"]
            marketing = _rows(conn, "SELECT id,title,content_type,channel,summary,status,source,created_at FROM ops_content_items WHERE source='assistant' ORDER BY created_at DESC LIMIT 6")
            reports = _rows(conn, "SELECT id,report_type,title,summary,status,generation_mode,data_as_of,created_at FROM ops_assistant_reports ORDER BY created_at DESC LIMIT 8")
            weekly_top_products = _rows(conn, "SELECT name, brand, price_cents FROM reco_products WHERE is_active=TRUE AND review_status='approved' ORDER BY updated_at DESC LIMIT 3")
            cost_row = _one(conn, "SELECT COUNT(*) AS calls, COALESCE(SUM(cost_cny),0) AS cost_cny, COALESCE(SUM(cost_cny) FILTER (WHERE status <> 'success'),0) AS failed_cost_cny, COALESCE(SUM(total_tokens),0) AS tokens FROM ai_calls WHERE created_at >= :s AND created_at < :e", {"s": week_start, "e": day_end})
            budgets = {
                "daily": _money(settings.get("ai_daily_budget_cny", 50)),
                "monthly": _money(settings.get("ai_monthly_budget_cny", 500)),
                "today_cost_cny": daily_stats["ai_cost_cny"],
                "is_estimated": True,
            }
            budgets["daily_pct"] = round(budgets["today_cost_cny"] / budgets["daily"] * 100, 2) if budgets["daily"] > 0 else None
            today_conv = _rows(conn, "SELECT COALESCE(NULLIF(category,''),'未分类') AS name, COUNT(*) AS value FROM uc_feedback WHERE created_at >= :s AND created_at < :e GROUP BY 1 ORDER BY value DESC", {"s": day_start, "e": day_end})
        deltas = {}
        for key in ("new_users", "analyses", "reports", "feedback", "recommendations", "ai_calls", "ai_cost_cny"):
            a, b = _money(week_stats.get(key)), _money(prev_stats.get(key))
            deltas[key] = round((a - b) / b * 100, 1) if b else None
        daily_bullets = [
            f"今日新增用户 {daily_stats['new_users']}，发起检测 {daily_stats['analyses']}，完成检测 {daily_stats['analyses_done']}，生成报告 {daily_stats['reports']} 份。",
            f"今日 AI 调用 {daily_stats['ai_calls']} 次（失败 {daily_stats['ai_failed']} 次），消耗 {daily_stats['ai_tokens']} Token，估算费用 ¥{daily_stats['ai_cost_cny']:.4f}。",
            f"待处理：知识 {alerts['pending_knowledge']['count']} 条、内容 {alerts['pending_content']['count']} 条、反馈 {alerts['pending_feedback']['count']} 条；价格资料复核 {price_alerts['count']} 款，信息不完整 {completeness['count']} 款。",
        ]
        return {
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "assistant_name": "小蜜运营助手",
            "generation_mode": "database_summary",
            "generation_note": "所有分析由真实数据库统计汇总；未调用外部生成模型，不编造经营数据。",
            "daily": {"date": str(today), "stats": daily_stats, "bullets": daily_bullets},
            "needs": {"items": needs, "note": "基于已提交问卷的画像标签频次" if needs else "暂无可统计的问卷提交；不展示虚构需求"},
            "faqs": {"items": faqs, "note": "来自用户反馈原文的重复问题聚合" if faqs else "暂无用户反馈可聚合"},
            "pending_knowledge": {"count": alerts["pending_knowledge"]["count"], "items": pending_knowledge},
            "price_alerts": price_alerts,
            "completeness": completeness,
            "marketing_drafts": marketing,
            "cost": {
                "week": {**cost_row, "cost_cny": round(_money(cost_row.get("cost_cny")), 6), "failed_cost_cny": round(_money(cost_row.get("failed_cost_cny")), 6)},
                "budgets": budgets,
                "is_estimated": True,
                "cost_basis": "估算费用，非服务商正式账单；真实计费以账单为准",
            },
            "feedback_categories": {"all_time": categories, "today": today_conv},
            "weekly": {
                "start": str(today - timedelta(days=6)), "end": str(today), "stats": week_stats, "previous": prev_stats,
                "deltas_pct": deltas, "top_products": weekly_top_products,
                "bullets": [
                    f"近 7 天新增用户 {week_stats['new_users']}，检测 {week_stats['analyses']} 次，报告 {week_stats['reports']} 份。",
                    f"近 7 天 AI 调用 {week_stats['ai_calls']} 次、失败 {week_stats['ai_failed']} 次，估算成本 ¥{week_stats['ai_cost_cny']:.4f}。",
                    f"运营待办：待审知识 {alerts['pending_knowledge']['count']}、待审内容 {alerts['pending_content']['count']}、待处理反馈 {alerts['pending_feedback']['count']}。",
                ],
            },
            "reports": reports,
        }

    def generate(self, kind: str, admin_id: Any, request_id: str | None = None) -> dict[str, Any]:
        kind = (kind or "weekly").strip().lower()
        if kind in ("daily", "weekly"):
            result = self._report_draft(kind, admin_id, request_id)
            result["kind"] = kind
            return result
        if kind == "marketing":
            view = self.assistant_overview()
            week = view["weekly"]["stats"]
            products = view["weekly"]["top_products"]
            title = f"运营内容草稿｜{view['weekly']['start']} 至 {view['weekly']['end']}"
            lines = [
                f"# {title}", "", "> 由小蜜运营助手根据真实数据库统计生成，未调用外部生成模型；当前为待审核草稿，审核通过前不可发布。", "",
                "## 本周观察", "",
                f"- 本周新增用户 {week['new_users']}，完成检测 {week['analyses_done']} 次，新增报告 {week['reports']} 份。",
                f"- 用户反馈聚焦：{'、'.join(c['name'] + ' ' + str(c['value']) + ' 条' for c in view['feedback_categories']['all_time'][:3]) or '暂无足够反馈'}。",
                "", "## 内容选题建议（草稿）", "",
            ]
            for i, p in enumerate(products, 1):
                lines.append(f"{i}. 以「{p['name']}」（{p['brand']}，¥{_money(p['price_cents'])/100:.2f}）为例，说明成分、适用发质和使用注意；不得虚构功效或医疗效果。")
            if not products:
                lines.append("- 当前无已上架商品，可先策划「如何读懂发质检测报告」科普选题；不引用虚构商品。")
            lines += ["", "## 合规提醒", "", "- 发布前请人工核对所有商品价格、成分、宣称与引用依据；涉及头皮疾病请提示就医，不作治愈承诺。"]
            body = "\n".join(lines)
            summary = "根据本周真实运营数据自动汇总的营销内容草稿，待人工审核。"
            content_id = str(uuid.uuid4())
            with self.engine.begin() as conn:
                conn.execute(text(
                    "INSERT INTO ops_content_items (id,title,content_type,channel,summary,body,status,source,created_by,created_at,updated_at) "
                    "VALUES (:id,:title,'post','community',:summary,:body,'pending_review','assistant',:by,now(),now())"
                ), {"id": content_id, "title": title, "summary": summary, "body": body, "by": str(admin_id) if admin_id else "ops_assistant"})
                self._audit(conn, admin_id, "ops.assistant.generate", "ops_content_items", content_id, {"kind": "marketing", "status": "pending_review", "generation_mode": "database_summary"}, request_id)
            return {"kind": "marketing", "content_id": content_id, "status": "pending_review", "title": title, "summary": summary, "body": body}
        if kind == "feedback_analysis":
            view = self.assistant_overview()
            cats = view["feedback_categories"]["all_time"]
            title = f"用户反馈分类分析｜{view['daily']['date']}"
            lines = [
                f"# {title}", "", "> 数据来自用户反馈表；本稿为统计摘要，待审核。", "", "## 分类分布", "",
            ]
            lines += [f"- {c['category']}：{c['count']} 条" for c in cats] or ["- 暂无用户反馈"]
            lines += ["", "## 高频问题候选", ""]
            lines += [f"- [{f['category'] or '未分类'}] {f['question']}（提及 {f['mentions']} 次）" for f in view["faqs"]["items"]] or ["- 暂无重复反馈可聚合"]
            lines += ["", "## 建议", "", "- 对未解决反馈逐条回复并归类；真实原因需人工核实，不能仅凭分类推断结论。"]
            body = "\n".join(lines)
            summary = f"反馈分类分析：共 {sum(int(c['count']) for c in cats)} 条，待审核。"
            content_id = str(uuid.uuid4())
            with self.engine.begin() as conn:
                conn.execute(text(
                    "INSERT INTO ops_content_items (id,title,content_type,channel,summary,body,status,source,created_by,created_at,updated_at) "
                    "VALUES (:id,:title,'faq','in_app',:summary,:body,'pending_review','assistant',:by,now(),now())"
                ), {"id": content_id, "title": title, "summary": summary, "body": body, "by": str(admin_id) if admin_id else "ops_assistant"})
                self._audit(conn, admin_id, "ops.assistant.generate", "ops_content_items", content_id, {"kind": "feedback_analysis", "status": "pending_review", "generation_mode": "database_summary"}, request_id)
            return {"kind": "feedback_analysis", "content_id": content_id, "status": "pending_review", "title": title, "summary": summary, "body": body}
        raise ValueError(kind)
