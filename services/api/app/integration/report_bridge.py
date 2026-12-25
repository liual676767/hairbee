"""第六阶段集成：第三阶段 AI 报告 → 第五阶段个人中心报告 的投影桥。

设计要点
--------
1. **不伪造模型结果**：本模块不做任何模型调用，只读取第三阶段
   ``compose_report_content()`` 已落库的结构化字段（``hair_profile`` / ``vision`` /
   ``recommendations``），按下面公开的**确定性公式**投影成第五阶段 ``uc_reports``
   需要的六项指标。任何字段缺失时使用 ``unknown`` 档位，并在
   :func:`derive_metrics` 的返回值里给出 ``assumptions``，便于审计。
2. **幂等**：以 ``(user_id, source_ref=analysis_id)`` 唯一确定一行，重复同步只更新
   内容，不新增历史记录。
3. **不修改第三阶段表**：第三阶段 ``analyses`` 仍无 ``user_id``，归属关系由
   ``integration_analysis_links`` 维护（见 ``app/integration/models.py``）。

指标公式（0-100，全部 clamp 到 [20, 100]）
------------------------------------------
记 ``p = report.hair_profile``、``v = report.vision``：

- ``scalp_health`` = 100 − (oiliness_score−1)×9 − dandruff_penalty − hairloss_penalty
  − (10 if professional_advice_needed else 0)
- ``density``      = density_base(v.hair_density_appearance) − hairloss_penalty
- ``moisture``     = quality_base(p.hair_quality) + scalp_moisture_adj(p.scalp_type)
- ``elasticity``   = quality_base(p.hair_quality) − hairloss_penalty/2
- ``shine``        = quality_base(p.hair_quality)
- ``frizz_control``= quality_base(p.hair_quality) + scalp_frizz_adj(p.scalp_type)

其中 ``dandruff_penalty = {none:0, mild:8, moderate:18, severe:28}``，
``hairloss_penalty = {low:0, moderate:10, high:22}``，
``density_base = {dense:88, moderate:72, sparse:48, cannot_determine:60}``，
``quality_base = {good:85, fair:65, poor:42}``，
``scalp_moisture_adj = {dry:-12, sensitive:-6, oily:0, combination:0, normal:0}``，
``scalp_frizz_adj = {dry:-10, sensitive:-4, oily:0, combination:0, normal:0}``。

``overall_score`` = 六项指标的算术平均（四舍五入）。
"""

from __future__ import annotations

import logging
from datetime import date, datetime, timezone
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.user_center.models import UCReport

logger = logging.getLogger(__name__)

DANDRUFF_PENALTY = {"none": 0, "mild": 8, "moderate": 18, "severe": 28}
HAIRLOSS_PENALTY = {"low": 0, "moderate": 10, "high": 22}
DENSITY_BASE = {"dense": 88, "moderate": 72, "sparse": 48, "cannot_determine": 60}
QUALITY_BASE = {"good": 85, "fair": 65, "poor": 42}
SCALP_MOISTURE_ADJ = {"dry": -12, "sensitive": -6, "oily": 0, "combination": 0, "normal": 0}
SCALP_FRIZZ_ADJ = {"dry": -10, "sensitive": -4, "oily": 0, "combination": 0, "normal": 0}

METRIC_KEYS = ("moisture", "elasticity", "density", "scalp_health", "shine", "frizz_control")

# uc_reports.metrics 里的保留键：记录本次分析的来源与降级情况（不下发给六项指标）。
PROVENANCE_KEY = "_provenance"

# 缺失字段时的保守取值：既不假装健康，也不制造恐慌。
UNKNOWN_DENSITY_BASE = 60
UNKNOWN_QUALITY_BASE = 62


def _clamp(value: float, low: int = 20, high: int = 100) -> int:
    return int(round(min(max(value, low), high)))


def _lookup(mapping: dict[str, int], key: Any, default: int) -> tuple[int, bool]:
    if isinstance(key, str) and key in mapping:
        return mapping[key], True
    return default, False


def derive_metrics(report: dict[str, Any]) -> dict[str, Any]:
    """从第三阶段报告结构投影六项指标，返回 ``{metrics, overall_score, assumptions}``。"""
    profile = report.get("hair_profile") or {}
    vision = report.get("vision") or {}
    assumptions: list[str] = []

    oiliness = profile.get("oiliness_score")
    if not isinstance(oiliness, int) or not 1 <= oiliness <= 5:
        oiliness = 3
        assumptions.append("hair_profile.oiliness_score 缺失或非法，按 3（中位）计算")

    dandruff_penalty, ok = _lookup(DANDRUFF_PENALTY, profile.get("dandruff_level"), 0)
    if not ok:
        assumptions.append("hair_profile.dandruff_level 缺失或非法，按 none 计算")

    hairloss_penalty, ok = _lookup(HAIRLOSS_PENALTY, profile.get("hair_loss_risk"), 0)
    if not ok:
        assumptions.append("hair_profile.hair_loss_risk 缺失或非法，按 low 计算")

    density_base, ok = _lookup(DENSITY_BASE, vision.get("hair_density_appearance"), UNKNOWN_DENSITY_BASE)
    if not ok:
        assumptions.append("vision.hair_density_appearance 缺失或非法，按 unknown(60) 计算")

    quality_base, ok = _lookup(QUALITY_BASE, profile.get("hair_quality"), UNKNOWN_QUALITY_BASE)
    if not ok:
        assumptions.append("hair_profile.hair_quality 缺失或非法，按 unknown(62) 计算")

    scalp_type = profile.get("scalp_type")
    moisture_adj, ok = _lookup(SCALP_MOISTURE_ADJ, scalp_type, 0)
    if not ok:
        assumptions.append("hair_profile.scalp_type 缺失或非法，不做头皮类型修正")
    frizz_adj, _ = _lookup(SCALP_FRIZZ_ADJ, scalp_type, 0)

    needs_doctor = bool(profile.get("professional_advice_needed"))

    metrics = {
        "scalp_health": _clamp(100 - (oiliness - 1) * 9 - dandruff_penalty - hairloss_penalty - (10 if needs_doctor else 0)),
        "density": _clamp(density_base - hairloss_penalty),
        "moisture": _clamp(quality_base + moisture_adj),
        "elasticity": _clamp(quality_base - hairloss_penalty / 2),
        "shine": _clamp(quality_base),
        "frizz_control": _clamp(quality_base + frizz_adj),
    }
    ordered = {key: metrics[key] for key in METRIC_KEYS}
    overall = int(round(sum(ordered.values()) / len(ordered)))
    return {"metrics": ordered, "overall_score": overall, "assumptions": assumptions}


def _text(value: Any) -> str:
    return str(value).strip() if value is not None else ""


def _join_list(value: Any, sep: str = "；") -> str:
    if isinstance(value, (list, tuple)):
        return sep.join(_text(x) for x in value if _text(x))
    return _text(value)


def derive_recommendations(report: dict[str, Any]) -> list[dict[str, str]]:
    """把第三阶段 ``recommendations`` 压成第五阶段可直接展示的 ``[{title, content}]``。

    第三阶段真实结构（见 ``app/services/reports.py::render_markdown``）：
    ``routine[]`` 为 ``{order,title,how_to[],timing,frequency,cautions[]}``，
    ``ingredient_guidance[]`` 为 ``{goal,note,look_for[],avoid_or_limit[]}``，
    另有 ``lifestyle_habits[]`` / ``avoid_list[]``。旧的 ``{detail/description}``
    ``{ingredient/reason}`` 扁平字段仍作为兜底兼容，避免历史报告投影为空。
    """
    recs = report.get("recommendations") or {}
    if not isinstance(recs, dict):
        return []
    items: list[dict[str, str]] = []
    for step in recs.get("routine") or []:
        if not isinstance(step, dict):
            continue
        title = _text(step.get("title")) or _text(step.get("action")) or "护理步骤"
        parts: list[str] = []
        how_to = _join_list(step.get("how_to"))
        legacy = _text(step.get("detail")) or _text(step.get("description"))
        if how_to:
            parts.append(how_to)
        elif legacy:
            parts.append(legacy)
        timing = _text(step.get("timing"))
        frequency = _text(step.get("frequency"))
        meta = "，".join(x for x in (timing, frequency) if x)
        if meta:
            parts.append(f"（{meta}）")
        cautions = _join_list(step.get("cautions"))
        if cautions:
            parts.append(f"注意：{cautions}")
        content = " ".join(parts).strip()
        if content:
            items.append({"title": title[:60], "content": content[:500]})
    for guidance in recs.get("ingredient_guidance") or []:
        if not isinstance(guidance, dict):
            continue
        title = (_text(guidance.get("goal")) or _text(guidance.get("ingredient"))
                 or _text(guidance.get("name")) or "成分建议")
        parts = []
        note = _text(guidance.get("note")) or _text(guidance.get("reason")) or _text(guidance.get("guidance"))
        if note:
            parts.append(note)
        look_for = _join_list(guidance.get("look_for"), "、")
        if look_for:
            parts.append(f"可关注成分：{look_for}")
        avoid = _join_list(guidance.get("avoid_or_limit"), "、")
        if avoid:
            parts.append(f"避免/限制：{avoid}")
        content = "；".join(parts).strip()
        if content:
            items.append({"title": title[:60], "content": content[:500]})
    for habit in recs.get("lifestyle_habits") or []:
        text = _text(habit)
        if text:
            items.append({"title": "生活习惯", "content": text[:500]})
    for avoid in recs.get("avoid_list") or []:
        text = _text(avoid)
        if text:
            items.append({"title": "需要避免", "content": text[:500]})
    return items[:12]


def _report_date(report: dict[str, Any]) -> date:
    for key in ("created_at", "generated_at", "updated_at"):
        raw = report.get(key)
        if isinstance(raw, str) and len(raw) >= 10:
            try:
                return date.fromisoformat(raw[:10])
            except ValueError:
                continue
    return datetime.now(timezone.utc).date()


def sync_report(
    session,
    *,
    user_id: str,
    analysis_id: str,
    report: dict[str, Any],
) -> tuple[UCReport, dict[str, Any]]:
    """幂等地把第三阶段报告同步为该用户的 ``uc_reports`` 行，返回 ``(row, 派生信息)``。

    调用方负责 commit（``UCDatabase.session()`` 上下文管理器已包含 commit）。
    """
    derived = derive_metrics(report)
    title = str(report.get("title") or "AI 发质分析报告").strip()[:80]
    summary = str((report.get("hair_profile") or {}).get("summary") or report.get("disclaimer") or "").strip()
    recommendations = derive_recommendations(report)

    # 诚实性：把「本次分析是否降级」随投影一并落库。
    # 第三阶段报告 content 顶层有 degraded / degradation_notes（见
    # app/services/reports.py compose_report_content），但 uc_reports 没有对应列，
    # 且本轮不允许改表结构，因此写进 metrics JSON 的保留键 ``_provenance``。
    # ``_metric_items`` 按 REPORT_METRICS 白名单取值，保留键不会污染对外六项指标。
    degraded = bool(report.get("degraded"))
    raw_notes = report.get("degradation_notes") or []
    degradation_notes = [str(note)[:200] for note in raw_notes if str(note).strip()][:10]
    metrics = dict(derived["metrics"])
    metrics[PROVENANCE_KEY] = {
        "degraded": degraded,
        "degradation_notes": degradation_notes,
    }

    row = session.scalar(
        select(UCReport).where(UCReport.user_id == user_id, UCReport.source_ref == analysis_id)
    )
    if row is None:
        row = UCReport(
            user_id=user_id,
            title=title,
            source="ai_analysis",
            source_ref=analysis_id,
            report_date=_report_date(report),
            overall_score=derived["overall_score"],
            metrics=metrics,
            summary=summary,
            recommendations=recommendations,
        )
        session.add(row)
    else:
        row.title = title
        row.report_date = _report_date(report)
        row.overall_score = derived["overall_score"]
        row.metrics = metrics
        row.summary = summary
        row.recommendations = recommendations
    session.flush()
    return row, derived


def delete_derived_report(user_id: str, analysis_id: str) -> dict[str, int]:
    """删除单条报告对应的第三阶段派生数据（报告行、照片文件、快照缓存）。

    由统一入口在用户删除个人中心报告后调用（F_REPORT P2-4）。用户预期「删除我的报告」
    应覆盖派生源，因此同步清理第三阶段 ``reports`` 行、照片文件与快照缓存键。
    仅当 ``integration_analysis_links`` 中该 ``analysis_id`` 确实归属 ``user_id`` 时才动手，
    避免越权删除他人数据。全部通过 ORM 主键/等值条件操作，不含字符串拼接 SQL。

    Returns:
        ``{"analysis": 1, "photo_files": n, "snapshot": n}``；归属不符时各项为 0。
    """
    from app.integration.models import AnalysisLink
    from app.models import Analysis, Photo

    from .analysis_router import _engine
    from .account_purge import _runtime

    counts = {"analysis": 0, "photo_files": 0, "snapshot": 0}

    with Session(_engine()) as session:
        owned = session.scalar(
            select(AnalysisLink).where(
                AnalysisLink.analysis_id == analysis_id,
                AnalysisLink.user_id == user_id,
            )
        )
        if owned is None:
            return counts

        files = list(session.scalars(select(Photo.filename).where(Photo.analysis_id == analysis_id)))

        analysis_row = session.get(Analysis, analysis_id)
        if analysis_row is not None:
            session.delete(analysis_row)
            counts["analysis"] = 1
        session.delete(owned)
        session.commit()

    if _runtime is not None:
        for filename in files:
            try:
                if _runtime.storage.exists(filename):
                    _runtime.storage.delete(filename)
                    counts["photo_files"] += 1
            except Exception as exc:  # noqa: BLE001 - 单个文件失败不阻断其余清理
                logger.warning("删除报告照片失败 filename=%s err=%s", filename, exc)
        try:
            _runtime.cache.delete(_runtime.store.snapshot_key(analysis_id))
            counts["snapshot"] = 1
        except Exception as exc:  # noqa: BLE001
            logger.warning("删除报告快照缓存失败 analysis_id=%s err=%s", analysis_id, exc)

    return counts


__all__ = [
    "METRIC_KEYS",
    "PROVENANCE_KEY",
    "delete_derived_report",
    "derive_metrics",
    "derive_recommendations",
    "sync_report",
]
