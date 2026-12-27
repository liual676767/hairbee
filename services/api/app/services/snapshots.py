"""分析快照：所有进度、步骤状态、缺失服务都由后端真实状态计算/缓存。"""
from __future__ import annotations

from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import selectinload

from ..config import Settings
from ..db import Database
from ..domain.state_machine import (
    AnalysisState,
    STATE_PROGRESS,
)
from ..errors import NotFoundError
from ..models import Analysis, StateEvent
from .cache import CacheService
from .store import Store, iso

SERVICE_LABELS = {
    "text": "DeepSeek 文本模型",
    "vision": "独立视觉理解模型",
    "embedding": "Embedding 向量模型",
}

STATE_LABELS: dict[str, str] = {
    AnalysisState.DRAFT: "待完成照片与问卷",
    AnalysisState.PHOTOS_READY: "照片已就绪，待填写问卷",
    AnalysisState.READY: "资料已就绪，待开始分析",
    AnalysisState.BLOCKED_CONFIG: "AI 模型服务待接入",
    AnalysisState.QUEUED: "已进入分析队列",
    AnalysisState.PLANNING: "OrchestratorAgent 正在制定分析计划",
    AnalysisState.VISION_ANALYSIS: "VisionAgent 正在观察照片",
    AnalysisState.PROFILE_BUILDING: "HairProfileAgent 正在生成发质档案",
    AnalysisState.RECOMMENDING: "RecommendationAgent 正在匹配护理建议",
    AnalysisState.CONTENT_GENERATING: "ContentAgent 正在撰写 7 日养护内容",
    AnalysisState.COMPLETED: "分析完成",
    AnalysisState.COMPLETED_DEGRADED: "分析完成（降级）",
    AnalysisState.FAILED: "分析失败",
}

CURRENT_AGENT: dict[str, str | None] = {
    AnalysisState.QUEUED: "OrchestratorAgent",
    AnalysisState.PLANNING: "OrchestratorAgent",
    AnalysisState.VISION_ANALYSIS: "VisionAgent",
    AnalysisState.PROFILE_BUILDING: "HairProfileAgent",
    AnalysisState.RECOMMENDING: "RecommendationAgent",
    AnalysisState.CONTENT_GENERATING: "ContentAgent",
}

# 失败来源状态 -> 对应阶段
STAGE_FOR_SOURCE_STATE = {
    AnalysisState.QUEUED: "planning",
    AnalysisState.PLANNING: "planning",
    AnalysisState.VISION_ANALYSIS: "vision",
    AnalysisState.PROFILE_BUILDING: "profile",
    AnalysisState.RECOMMENDING: "recommendation",
    AnalysisState.CONTENT_GENERATING: "content",
}

STAGE_SEQUENCE = ["planning", "vision", "profile", "recommendation", "content", "report"]
RUNNING_STAGE = {
    AnalysisState.QUEUED: "planning",
    AnalysisState.PLANNING: "planning",
    AnalysisState.VISION_ANALYSIS: "vision",
    AnalysisState.PROFILE_BUILDING: "profile",
    AnalysisState.RECOMMENDING: "recommendation",
    AnalysisState.CONTENT_GENERATING: "content",
}

STAGE_META = [
    ("upload", "照片采集与质检", "上传头顶发缝、发际线等角度照片并完成本地技术质检"),
    ("questionnaire", "问卷提交", "补充发质、头皮与生活习惯信息"),
    ("planning", "制定分析计划", "OrchestratorAgent 生成个性化调度计划与风险提示"),
    ("vision", "照片发质观察", "VisionAgent 调用独立视觉模型观察头皮与发丝"),
    ("profile", "生成发质档案", "HairProfileAgent 融合问卷与视觉观察形成档案"),
    ("recommendation", "匹配护理建议", "RecommendationAgent 检索知识库并生成护理方案"),
    ("content", "撰写 7 日养护内容", "ContentAgent 生成可执行的每日养护计划"),
    ("report", "保存结构化报告", "持久化报告、调用日志与费用统计"),
]
STAGE_DETAILS = {
    "planning": "Agent 正在调用 DeepSeek 生成个性化分析计划",
    "vision": "Agent 正在调用独立视觉模型观察照片",
    "profile": "Agent 正在融合问卷与视觉证据生成发质档案",
    "recommendation": "Agent 正在检索护理知识并生成建议",
    "content": "Agent 正在撰写 7 日养护内容",
    "report": "正在汇总并保存报告",
}
STEP_AGENT = {
    "planning": "OrchestratorAgent",
    "vision": "VisionAgent",
    "profile": "HairProfileAgent",
    "recommendation": "RecommendationAgent",
    "content": "ContentAgent",
}


def photos_ready(analysis: Analysis, settings: Settings) -> tuple[bool, list[str], int]:
    passed = [p for p in analysis.photos if p.quality_passed]
    passed_views = {p.view_type for p in passed}
    missing_views = [v for v in settings.required_views if v not in passed_views]
    ready = len(passed) >= settings.min_photos and not missing_views
    return ready, missing_views, len(passed)


def _step(key: str, title: str, subtitle: str, status: str, detail: str = "", agent: str | None = None) -> dict[str, Any]:
    return {
        "key": key,
        "title": title,
        "subtitle": subtitle,
        "agent": agent,
        "status": status,
        "detail": detail,
    }


def _failed_stage(analysis: Analysis) -> str:
    events = [e for e in analysis.events if e.to_state == AnalysisState.FAILED]
    if not events:
        return "planning"
    events.sort(key=lambda e: e.created_at)
    return STAGE_FOR_SOURCE_STATE.get(events[-1].from_state, "planning")


def _percent(analysis: Analysis) -> tuple[int, str]:
    state = analysis.state
    if state == AnalysisState.FAILED:
        failed_events = sorted(
            [e for e in analysis.events if e.to_state == AnalysisState.FAILED], key=lambda e: e.created_at
        )
        if failed_events:
            return STATE_PROGRESS.get(failed_events[-1].from_state, 0), "failed"
        return 0, "failed"
    if state == AnalysisState.BLOCKED_CONFIG:
        return STATE_PROGRESS[state], "blocked"
    if state == AnalysisState.COMPLETED:
        return 100, "done"
    if state == AnalysisState.COMPLETED_DEGRADED:
        return 100, "degraded"
    if state in RUNNING_STAGE:
        return STATE_PROGRESS[state], "running"
    return STATE_PROGRESS[state], "workflow"


def _build_steps(analysis: Analysis, settings: Settings) -> list[dict[str, Any]]:
    state = analysis.state
    ready, missing_views, passed_count = photos_ready(analysis, settings)
    q_done = analysis.questionnaire is not None
    steps: list[dict[str, Any]] = []

    # 1. 照片
    if state == AnalysisState.DRAFT:
        status = "current"
        if not ready:
            need = []
            if missing_views:
                need.append("缺少角度：" + "、".join(missing_views))
            if passed_count < settings.min_photos:
                need.append(f"至少需要 {settings.min_photos} 张通过质检的照片")
            detail = f"已通过 {passed_count} 张；" + "；".join(need) if need else "请上传照片"
        else:  # pragma: no cover - 正常不会出现
            detail = "照片已满足要求"
    else:
        status = "done"
        detail = f"已通过 {passed_count} 张照片（本地技术质检，非 AI 结论）"
    steps.append(_step("upload", STAGE_META[0][1], STAGE_META[0][2], status, detail))

    # 2. 问卷
    if q_done:
        q_status = "done"
        q_detail = "问卷已保存"
    elif state == AnalysisState.DRAFT:
        q_status, q_detail = "pending", "照片齐全后提交问卷"
    else:
        q_status, q_detail = "current", "请填写并提交问卷"
    steps.append(_step("questionnaire", STAGE_META[1][1], STAGE_META[1][2], q_status, q_detail))

    # 3-7. 智能体阶段 + 报告
    running_stage = RUNNING_STAGE.get(state)
    failed_stage = _failed_stage(analysis) if state == AnalysisState.FAILED else None
    blocked = state == AnalysisState.BLOCKED_CONFIG
    report = analysis.report
    missing_text = "、".join(SERVICE_LABELS.get(m, m) for m in (analysis.missing_services or []))

    for key in ("planning", "vision", "profile", "recommendation", "content"):
        idx, title, subtitle = next((i, t, s) for i, (k, t, s) in enumerate(STAGE_META) if k == key)
        agent = STEP_AGENT[key]
        status = "pending"
        detail = ""
        if blocked and key == "planning":
            status = "blocked"
            detail = f"AI 模型服务待接入：{missing_text or '配置缺失'}；未调用任何模型，未生成替代结果"
        elif state in (AnalysisState.COMPLETED, AnalysisState.COMPLETED_DEGRADED):
            if state == AnalysisState.COMPLETED_DEGRADED and key == "content":
                has_content = bool(report and (report.content_json or {}).get("content"))
                if has_content:
                    status, detail = "done", "7 日养护内容已生成（本次降级来自检索或非核心能力）"
                else:
                    status, detail = "degraded", "ContentAgent 未能完成内容生成，核心档案与建议已保存"
            else:
                status, detail = "done", "已完成"
        elif state == AnalysisState.FAILED and failed_stage:
            if STAGE_SEQUENCE.index(key) < STAGE_SEQUENCE.index(failed_stage):
                status, detail = "done", "已完成"
            elif key == failed_stage:
                status = "failed"
                detail = analysis.error_message or "执行失败"
            else:
                status, detail = "pending", ""
        elif running_stage:
            if idx < STAGE_SEQUENCE.index(running_stage):
                status, detail = "done", "已完成"
            elif key == running_stage:
                status = "current"
                detail = "已入队，等待调度器接单" if state == AnalysisState.QUEUED else STAGE_DETAILS[key]
            else:
                status, detail = "pending", ""
        if key == "vision" and not passed_count and not (report and report.content_json.get("vision")):
            status, detail = "pending", "未分析照片"
        steps.append(_step(key, title, subtitle, status, detail, agent=agent))

    # 8. 报告
    if state == AnalysisState.COMPLETED:
        r_status, r_detail = "done", "报告已保存到数据库"
    elif state == AnalysisState.COMPLETED_DEGRADED:
        r_status, r_detail = "degraded", "核心报告已保存，并记录降级原因"
    elif state == AnalysisState.FAILED:
        r_status = "pending" if failed_stage != "report" else "failed"
        r_detail = "分析失败，未生成报告"
    elif blocked:
        r_status, r_detail = "pending", "模型服务就绪并完成分析后生成"
    else:
        r_status, r_detail = "pending", "分析完成后自动保存"
    steps.append(_step("report", STAGE_META[7][1], STAGE_META[7][2], r_status, r_detail))
    return steps


def build_snapshot(analysis: Analysis, settings: Settings) -> dict[str, Any]:
    ready, missing_views, passed_count = photos_ready(analysis, settings)
    q = analysis.questionnaire
    percent, mode = _percent(analysis)
    state = analysis.state
    report = analysis.report
    missing_services = list(analysis.missing_services or [])
    snapshot = {
        "id": analysis.id,
        "nickname": analysis.nickname or "",
        "state": state,
        "state_label": STATE_LABELS.get(state, state),
        "state_version": analysis.state_version,
        "progress": {
            "percent": percent,
            "label": STATE_LABELS.get(state, state),
            "mode": mode,
            "steps": _build_steps(analysis, settings),
        },
        "photos": [
            {
                "id": p.id,
                "view_type": p.view_type,
                "original_name": p.original_name,
                "content_type": p.content_type,
                "size_bytes": p.size_bytes,
                "width": p.width,
                "height": p.height,
                "quality_status": p.quality_status,
                "quality_passed": p.quality_passed,
                "quality": p.quality_json or {},
                "created_at": iso(p.created_at),
            }
            for p in sorted(analysis.photos, key=lambda x: x.created_at)
        ],
        "photos_ready": ready,
        "missing_views": missing_views,
        "questionnaire_submitted": q is not None,
        "requirements": {
            "min_photos": settings.min_photos,
            "max_photos": settings.max_photos,
            "required_views": settings.required_views,
            "allowed_views": ["top", "hairline", "side", "other"],
            "max_photo_bytes": settings.max_photo_bytes,
            "min_photo_side": settings.min_photo_side,
        },
        "missing_services": missing_services,
        "missing_service_labels": [SERVICE_LABELS.get(m, m) for m in missing_services],
        "degraded_services": list(analysis.degraded_services or []),
        "error_code": analysis.error_code,
        "error_message": analysis.error_message,
        "current_agent": CURRENT_AGENT.get(state),
        "report_id": report.id if report else None,
        "report_status": report.status if report else None,
        "created_at": iso(analysis.created_at),
        "updated_at": iso(analysis.updated_at),
        "started_at": iso(analysis.started_at),
        "completed_at": iso(analysis.completed_at),
        "can_start": state == AnalysisState.READY,
        "can_retry": state in (AnalysisState.FAILED, AnalysisState.BLOCKED_CONFIG),
    }
    return snapshot


def _load_analysis(db: Database, analysis_id: str) -> Analysis:
    with db.session() as session:
        analysis = session.scalars(
            select(Analysis)
            .where(Analysis.id == analysis_id)
            .options(
                selectinload(Analysis.photos),
                selectinload(Analysis.questionnaire),
                selectinload(Analysis.report),
                selectinload(Analysis.events),
            )
        ).first()
        if analysis is None:
            raise NotFoundError("分析任务不存在")
        return analysis


def get_snapshot(db: Database, cache: CacheService, settings: Settings, analysis_id: str) -> dict[str, Any]:
    key = Store.snapshot_key(analysis_id)
    cached = cache.get_json(key)
    if isinstance(cached, dict):
        return cached
    analysis = _load_analysis(db, analysis_id)
    snapshot = build_snapshot(analysis, settings)
    cache.set_json(key, snapshot, ttl=settings.cache_ttl_seconds)
    return snapshot
