"""我的收藏、我的报告、历史报告对比与发质趋势。"""
from __future__ import annotations

from typing import Any

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .constants import FAVORITE_TYPES, REPORT_METRICS
from .errors import UCError
from .models import UCFavorite, UCReport, UCUser
from .schemas import FavoriteCreateIn
from .timeutil import iso_utc, utcnow

# 与 app.integration.report_bridge.PROVENANCE_KEY 保持一致的保留键。
# user_center 不依赖 integration 包（单向依赖），故此处重复字面量并加守护测试。
PROVENANCE_KEY = "_provenance"


# ----------------------------- 收藏 -----------------------------
def favorite_dict(item: UCFavorite) -> dict[str, Any]:
    return {
        "id": item.id,
        "item_type": item.item_type,
        "item_type_label": FAVORITE_TYPES.get(item.item_type, item.item_type),
        "item_id": item.item_id,
        "title": item.title,
        "subtitle": item.subtitle,
        "meta": item.meta or {},
        "created_at": iso_utc(item.created_at),
    }


def list_favorites(session: Session, user_id: str, item_type: str | None = None) -> dict[str, Any]:
    stmt = select(UCFavorite).where(UCFavorite.user_id == user_id)
    if item_type:
        if item_type not in FAVORITE_TYPES:
            raise UCError("INVALID_FAVORITE_TYPE", "收藏类型不支持", 400)
        stmt = stmt.where(UCFavorite.item_type == item_type)
    rows = session.scalars(stmt.order_by(UCFavorite.created_at.desc())).all()
    return {"items": [favorite_dict(row) for row in rows], "total": len(rows)}


def add_favorite(session: Session, user_id: str, payload: FavoriteCreateIn) -> dict[str, Any]:
    existing = session.scalar(
        select(UCFavorite).where(
            UCFavorite.user_id == user_id,
            UCFavorite.item_type == payload.item_type,
            UCFavorite.item_id == payload.item_id,
        )
    )
    if existing is not None:
        raise UCError("ALREADY_FAVORITED", "该内容已在你的收藏中", 409)
    item = UCFavorite(
        user_id=user_id,
        item_type=payload.item_type,
        item_id=payload.item_id,
        title=payload.title,
        subtitle=payload.subtitle,
        meta=payload.meta or {},
        created_at=utcnow(),
    )
    session.add(item)
    try:
        session.commit()
    except IntegrityError as exc:
        session.rollback()
        raise UCError("ALREADY_FAVORITED", "该内容已在你的收藏中", 409) from exc
    session.refresh(item)
    return {"message": "已加入收藏", "favorite": favorite_dict(item)}


def remove_favorite(session: Session, user_id: str, favorite_id: str) -> dict[str, Any]:
    item = session.scalar(select(UCFavorite).where(UCFavorite.id == favorite_id, UCFavorite.user_id == user_id))
    if item is None:
        # 不区分「不存在」与「属于其他用户」，避免泄露他人资源是否存在。
        raise UCError("FAVORITE_NOT_FOUND", "收藏不存在或已取消", 404)
    session.delete(item)
    session.commit()
    return {"message": "已取消收藏", "deleted_id": favorite_id}


# ----------------------------- 报告 -----------------------------
def _metric_items(metrics: dict[str, Any]) -> list[dict[str, Any]]:
    return [
        {"key": key, "label": label, "value": int(metrics.get(key, 0))}
        for key, label in REPORT_METRICS.items()
    ]


def _projection_notice(row: UCReport) -> dict[str, Any]:
    """诚实性标注：六项指标是确定性投影，不是模型直接输出。

    ``source == "ai_analysis"`` 的行由 ``report_bridge.sync_report`` 从第三阶段报告
    按固定公式投影而来（见 ``derive_metrics``），必须向外明示 ``is_model_output: false``，
    避免用户把投影数字误读为 AI 视觉结论（INTERFACE_FREEZE §2.5）。
    其他来源（如演示种子数据）不构成 AI 结论，标注为无模型来源。

    另据 ``sync_report`` 写入 ``metrics["_provenance"]`` 的信息，明示该次分析是否发生
    降级（真实模型不可用而走了规则/降级路径）。降级报告与真实 AI 报告必须可被用户区分。
    """
    if row.source == "ai_analysis":
        provenance = (row.metrics or {}).get(PROVENANCE_KEY)
        notice: dict[str, Any] = {
            "formula": "deterministic-projection/v1",
            "is_model_output": False,
            "notice": "以上六项指标由报告数据按固定公式换算得出，不是模型直接生成的结论。",
        }
        if isinstance(provenance, dict):
            degraded = bool(provenance.get("degraded"))
            notes = provenance.get("degradation_notes") or []
            notice["analysis_degraded"] = degraded
            notice["degradation_notes"] = notes
            if degraded:
                notice["notice"] = (
                    "以上六项指标由报告数据按固定公式换算得出，不是模型直接生成的结论；"
                    "且本次分析在部分环节出现降级（未完全使用真实模型），结果仅供参考。"
                )
        return notice
    return {
        "formula": None,
        "is_model_output": False,
        "notice": "该报告不是 AI 分析产出。",
    }


def report_summary(row: UCReport) -> dict[str, Any]:
    return {
        "id": row.id,
        "title": row.title,
        "source": row.source,
        "report_date": row.report_date.isoformat(),
        "overall_score": row.overall_score,
        "summary": row.summary,
        "metric_items": _metric_items(row.metrics or {}),
        "is_model_output": False,
        "created_at": iso_utc(row.created_at),
    }


def report_detail(row: UCReport) -> dict[str, Any]:
    return {
        **report_summary(row),
        "metrics": {key: int((row.metrics or {}).get(key, 0)) for key in REPORT_METRICS},
        "recommendations": row.recommendations or [],
        "projection": _projection_notice(row),
    }


def _owned_report(session: Session, user_id: str, report_id: str) -> UCReport:
    row = session.scalar(select(UCReport).where(UCReport.id == report_id, UCReport.user_id == user_id))
    if row is None:
        raise UCError("REPORT_NOT_FOUND", "报告不存在或无权访问", 404)
    return row


def list_reports(session: Session, user_id: str) -> dict[str, Any]:
    rows = session.scalars(
        select(UCReport).where(UCReport.user_id == user_id).order_by(UCReport.report_date.desc(), UCReport.created_at.desc())
    ).all()
    return {"items": [report_summary(row) for row in rows], "total": len(rows)}


def get_report(session: Session, user_id: str, report_id: str) -> dict[str, Any]:
    return {"report": report_detail(_owned_report(session, user_id, report_id))}


def delete_report(session: Session, user_id: str, report_id: str) -> dict[str, Any]:
    """删除本人单条报告，返回删除信息（含 ``source_ref`` 供上层级联清理派生数据）。

    只负责 ``uc_reports`` 本行；第三阶段派生的 ``reports``/照片/快照由统一入口的
    级联钩子清理（见 ``app/integration/report_bridge.delete_derived_report``）。
    """
    row = _owned_report(session, user_id, report_id)
    payload = {
        "id": row.id,
        "source": row.source,
        "source_ref": row.source_ref,
        "title": row.title,
    }
    session.delete(row)
    session.commit()
    return {"message": "已删除该报告", "deleted": payload}


def _direction(delta: float) -> str:
    if delta > 0:
        return "improved"
    if delta < 0:
        return "declined"
    return "stable"


def _direction_label(direction: str) -> str:
    return {"improved": "提升", "declined": "下降", "stable": "持平"}[direction]


def compare_reports(
    session: Session, user_id: str, base_id: str | None = None, target_id: str | None = None
) -> dict[str, Any]:
    if bool(base_id) != bool(target_id):
        raise UCError("COMPARE_PARAMS_INCOMPLETE", "请同时选择两份报告进行对比", 400)
    if base_id and target_id:
        base = _owned_report(session, user_id, base_id)
        target = _owned_report(session, user_id, target_id)
    else:
        rows = session.scalars(
            select(UCReport)
            .where(UCReport.user_id == user_id)
            .order_by(UCReport.report_date.desc(), UCReport.created_at.desc())
            .limit(2)
        ).all()
        if len(rows) < 2:
            raise UCError("NEED_TWO_REPORTS", "至少需要两份报告才能进行历史对比", 400)
        target, base = rows[0], rows[1]
    if base.id == target.id:
        raise UCError("SAME_REPORT", "请选择两份不同的报告进行对比", 400)

    base_metrics = base.metrics or {}
    target_metrics = target.metrics or {}
    metric_rows: list[dict[str, Any]] = []
    for key, label in REPORT_METRICS.items():
        base_value = int(base_metrics.get(key, 0))
        target_value = int(target_metrics.get(key, 0))
        delta = target_value - base_value
        direction = _direction(delta)
        metric_rows.append(
            {
                "key": key,
                "label": label,
                "base": base_value,
                "target": target_value,
                "delta": delta,
                "direction": direction,
                "direction_label": _direction_label(direction),
            }
        )
    overall_delta = target.overall_score - base.overall_score
    overall_direction = _direction(overall_delta)
    changed = sorted((m for m in metric_rows if m["delta"] != 0), key=lambda m: abs(m["delta"]), reverse=True)
    insights: list[str] = []
    for item in changed[:3]:
        verb = "提升" if item["delta"] > 0 else "下降"
        insights.append(f"{item['label']}{verb} {abs(item['delta'])} 分（{item['base']} → {item['target']}）")
    if not insights:
        insights.append("两份报告各项指标持平，建议继续保持当前护理节奏")
    days = abs((target.report_date - base.report_date).days)
    return {
        "base": report_summary(base),
        "target": report_summary(target),
        "days_between": days,
        "overall": {
            "base": base.overall_score,
            "target": target.overall_score,
            "delta": overall_delta,
            "direction": overall_direction,
            "direction_label": _direction_label(overall_direction),
            "summary": f"综合评分{_direction_label(overall_direction)} {abs(overall_delta)} 分（{base.overall_score} → {target.overall_score}）",
        },
        "metrics": metric_rows,
        "insights": insights,
    }


def hair_trends(session: Session, user_id: str, metric: str = "overall") -> dict[str, Any]:
    allowed = ["overall", *REPORT_METRICS.keys()]
    if metric not in allowed:
        raise UCError("INVALID_METRIC", "趋势指标不支持", 400)
    rows = session.scalars(
        select(UCReport).where(UCReport.user_id == user_id).order_by(UCReport.report_date.asc(), UCReport.created_at.asc())
    ).all()
    points: list[dict[str, Any]] = []
    for row in rows:
        value = row.overall_score if metric == "overall" else int((row.metrics or {}).get(metric, 0))
        points.append(
            {
                "report_id": row.id,
                "date": row.report_date.isoformat(),
                "value": value,
                "overall_score": row.overall_score,
            }
        )
    label = "综合评分" if metric == "overall" else REPORT_METRICS[metric]
    available_metrics = [{"key": "overall", "label": "综合评分"}] + [
        {"key": key, "label": value} for key, value in REPORT_METRICS.items()
    ]
    if not points:
        return {
            "metric": metric,
            "metric_label": label,
            "points": [],
            "report_count": 0,
            "first": None,
            "latest": None,
            "delta": 0,
            "change_percent": 0.0,
            "average": None,
            "best": None,
            "worst": None,
            "direction": "none",
            "direction_label": "暂无数据",
            "available_metrics": available_metrics,
        }
    first, latest = points[0], points[-1]
    values = [p["value"] for p in points]
    delta = latest["value"] - first["value"]
    direction = "up" if delta > 0 else "down" if delta < 0 else "flat"
    direction_label = {"up": "稳步上升", "down": "有所回落", "flat": "保持平稳"}[direction]
    best = max(points, key=lambda p: p["value"])
    worst = min(points, key=lambda p: p["value"])
    return {
        "metric": metric,
        "metric_label": label,
        "points": points,
        "report_count": len(points),
        "first": first,
        "latest": latest,
        "delta": delta,
        "change_percent": round(delta / first["value"] * 100, 1) if first["value"] else 0.0,
        "average": round(sum(values) / len(values), 1),
        "best": best,
        "worst": worst,
        "direction": direction,
        "direction_label": direction_label,
        "available_metrics": available_metrics,
    }
