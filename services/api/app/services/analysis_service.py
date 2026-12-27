"""业务服务：创建分析、上传/删除照片、提交问卷、启动/重试分析。"""
from __future__ import annotations

import base64
import json
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import TYPE_CHECKING, Any

from sqlalchemy import select, text
from sqlalchemy.exc import ProgrammingError
from sqlalchemy.orm import selectinload

from ..domain.quality import inspect_and_sanitize
from ..domain.schemas import Questionnaire
from ..domain.state_machine import AnalysisState, StateEvent, assert_transition, can_edit
from ..errors import ConflictError, NotFoundError
from ..models import Analysis, Photo, Questionnaire as QuestionnaireRow, StateEvent as StateEventRow
from .snapshots import get_snapshot

if TYPE_CHECKING:  # pragma: no cover
    from ..runtime import Runtime

ALLOWED_VIEWS = {"top", "hairline", "side", "other"}


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _requirements_met(photos: list[Photo], rt: "Runtime") -> tuple[bool, list[str], int]:
    passed = [p for p in photos if p.quality_passed]
    views = {p.view_type for p in passed}
    missing_views = [v for v in rt.settings.required_views if v not in views]
    return len(passed) >= rt.settings.min_photos and not missing_views, missing_views, len(passed)


def _load_for_update(session, analysis_id: str) -> Analysis:
    analysis = session.scalars(
        select(Analysis)
        .where(Analysis.id == analysis_id)
        .with_for_update()
        .options(
            selectinload(Analysis.photos),
            selectinload(Analysis.questionnaire),
            selectinload(Analysis.report),
        )
    ).first()
    if analysis is None:
        raise NotFoundError("分析任务不存在")
    return analysis


def _apply_transition(session, analysis: Analysis, event: str, target: str, detail: str, now: datetime) -> None:
    old = analysis.state
    assert_transition(old, event, target)
    analysis.state = target
    analysis.state_version = (analysis.state_version or 0) + 1
    analysis.updated_at = now
    session.add(
        StateEventRow(
            analysis_id=analysis.id,
            from_state=old,
            to_state=target,
            event=event,
            detail=detail,
            created_at=now,
        )
    )


def create_analysis(rt: "Runtime", nickname: str = "") -> dict[str, Any]:
    with rt.db.session() as session:
        analysis = Analysis(nickname=nickname.strip(), state=AnalysisState.DRAFT, state_version=0)
        session.add(analysis)
        session.flush()
        analysis_id = analysis.id
        # Phase 7: pin the currently published questionnaire snapshot when the
        # detection is created.  Later admin publishes therefore affect only
        # new detections; an in-flight draft keeps the version it started with.
        try:
            with session.begin_nested():
                version = session.execute(
                    text(
                        "SELECT id, version_tag FROM ops_questionnaire_versions "
                        "WHERE is_current = TRUE AND status = 'published' "
                        "ORDER BY published_at DESC NULLS LAST, id DESC LIMIT 1"
                    )
                ).mappings().first()
                if version:
                    session.execute(
                        text(
                            "INSERT INTO ops_analysis_questionnaire_links "
                            "(analysis_id, template_id, version_tag, submitted_payload, created_at) "
                            "VALUES (:aid, :tid, :tag, DEFAULT, now()) ON CONFLICT (analysis_id) DO NOTHING"
                        ),
                        {"aid": analysis_id, "tid": version["id"], "tag": version["version_tag"]},
                    )
        except ProgrammingError as exc:
            if getattr(exc.orig, "sqlstate", "") != "42P01":
                raise
            # Legacy deployments may not have initialised the phase-7 ops
            # tables yet; core detection creation must keep working.
            pass
    rt.cache.delete(rt.store.snapshot_key(analysis_id))
    return get_snapshot(rt.db, rt.cache, rt.settings, analysis_id)


def upload_photo(
    rt: "Runtime",
    analysis_id: str,
    view_type: str,
    original_name: str,
    content_type: str | None,
    raw: bytes,
) -> dict[str, Any]:
    if view_type not in ALLOWED_VIEWS:
        raise ConflictError("PHOTO_VIEW_INVALID", f"不支持的拍摄角度：{view_type}")
    with rt.db.session() as session:
        analysis = session.scalars(
            select(Analysis).where(Analysis.id == analysis_id).options(selectinload(Analysis.photos))
        ).first()
        if analysis is None:
            raise NotFoundError("分析任务不存在")
        if not can_edit(analysis.state):
            raise ConflictError(
                "ANALYSIS_NOT_EDITABLE", f"当前状态（{analysis.state}）不可修改照片，请新建分析或等待任务结束"
            )
        if len(analysis.photos) >= rt.settings.max_photos:
            raise ConflictError(
                "PHOTO_LIMIT_REACHED",
                f"最多上传 {rt.settings.max_photos} 张照片，请先删除不需要的照片",
                {"max_photos": rt.settings.max_photos},
            )

    # 图片解码/重编码在事务外执行，避免长时间占用数据库行锁
    sanitized = inspect_and_sanitize(raw, rt.settings, content_type)
    photo_id = str(uuid.uuid4())
    relative = f"{analysis_id}/{photo_id}.jpg"
    rt.storage.save_jpeg(analysis_id, photo_id, sanitized.data)
    safe_original = "photo.jpg" if rt.settings.app_env.lower() in {"prod", "production"} else (original_name or "").replace("\\", "/").split("/")[-1][:180] or "photo.jpg"
    now = _now()
    try:
        with rt.db.session() as session:
            analysis = _load_for_update(session, analysis_id)
            if not can_edit(analysis.state):
                raise ConflictError("ANALYSIS_NOT_EDITABLE", "分析已开始，无法再上传照片")
            if len(analysis.photos) >= rt.settings.max_photos:
                raise ConflictError(
                    "PHOTO_LIMIT_REACHED", f"最多上传 {rt.settings.max_photos} 张照片"
                )
            old_state = analysis.state
            photo = Photo(
                id=photo_id,
                analysis_id=analysis_id,
                view_type=view_type,
                filename=relative,
                original_name=safe_original,
                content_type="image/jpeg",
                size_bytes=sanitized.size_bytes,
                width=sanitized.width,
                height=sanitized.height,
                sha256=sanitized.sha256,
                quality_status=sanitized.status,
                quality_passed=sanitized.passed,
                quality_json=sanitized.quality,
                created_at=now,
            )
            from .photo_retention import schedule
            schedule(session, photo, now)
            session.add(photo)
            analysis.photos.append(photo)
            session.flush()
            detail_prefix = f"{view_type} 照片本地技术质检：{sanitized.quality.get('summary', sanitized.status)}"
            if sanitized.passed:
                met, missing_views, passed_count = _requirements_met(list(analysis.photos), rt)
                if old_state == AnalysisState.READY:
                    target = AnalysisState.READY
                elif met and analysis.questionnaire is not None:
                    # 问卷已存在且照片重新满足要求：直接回到 ready
                    target = AnalysisState.READY
                elif met:
                    target = AnalysisState.PHOTOS_READY
                else:
                    target = AnalysisState.DRAFT
                _apply_transition(
                    session,
                    analysis,
                    StateEvent.PHOTO_ACCEPTED,
                    target,
                    f"{detail_prefix}；已通过 {passed_count} 张"
                    + (f"，仍缺少角度：{'、'.join(missing_views)}" if missing_views else ""),
                    now,
                )
            # 质检未通过：照片与质量报告保留供前端展示，但状态不变、不进入分析
    except Exception:
        rt.storage.delete(relative)
        raise
    rt.store.invalidate(analysis_id)
    return get_snapshot(rt.db, rt.cache, rt.settings, analysis_id)


def delete_photo(rt: "Runtime", analysis_id: str, photo_id: str, *, owner_verified: bool = False) -> dict[str, Any]:
    now = _now()
    relative: str | None = None
    with rt.db.session() as session:
        analysis = _load_for_update(session, analysis_id)
        from ..domain.state_machine import is_active
        if is_active(analysis.state) or (not owner_verified and not can_edit(analysis.state)):
            raise ConflictError("ANALYSIS_NOT_EDITABLE", "请先取消分析再删除照片")
        photo = next((p for p in analysis.photos if p.id == photo_id), None)
        if photo is None:
            raise NotFoundError("照片不存在")
        relative = photo.filename
        from ..models.ai_models import PhotoExpiry
        ticket = session.get(PhotoExpiry, photo.id)
        if ticket:
            ticket.due_at = now
        old_state = analysis.state
        session.delete(photo)
        analysis.photos.remove(photo)
        session.flush()
        met, _, passed_count = _requirements_met(list(analysis.photos), rt)
        if not can_edit(old_state):
            target = old_state
        elif old_state == AnalysisState.READY:
            target = AnalysisState.READY if met else AnalysisState.PHOTOS_READY
        elif old_state == AnalysisState.PHOTOS_READY:
            target = AnalysisState.PHOTOS_READY if met else AnalysisState.DRAFT
        else:
            target = AnalysisState.DRAFT
        _apply_transition(
            session,
            analysis,
            StateEvent.PHOTO_REMOVED,
            target,
            f"删除 {photo.view_type} 照片；剩余通过质检 {passed_count} 张",
            now,
        )
    if relative:
        if ticket:
            from .photo_retention import finish
            finish(rt, analysis_id, photo_id)
        else:
            rt.storage.delete(relative)
    rt.store.invalidate(analysis_id)
    return get_snapshot(rt.db, rt.cache, rt.settings, analysis_id)


def submit_questionnaire(rt: "Runtime", analysis_id: str, payload: Questionnaire) -> dict[str, Any]:
    now = _now()
    with rt.db.session() as session:
        analysis = _load_for_update(session, analysis_id)
        if not can_edit(analysis.state):
            raise ConflictError("ANALYSIS_NOT_EDITABLE", f"当前状态（{analysis.state}）不可修改问卷")
        old_state = analysis.state
        data = payload.model_dump(mode="json")
        if analysis.questionnaire is None:
            session.add(QuestionnaireRow(analysis_id=analysis_id, payload=data, created_at=now, updated_at=now))
        else:
            analysis.questionnaire.payload = data
            analysis.questionnaire.updated_at = now
        session.flush()
        met, missing_views, _ = _requirements_met(list(analysis.photos), rt)
        if old_state == AnalysisState.DRAFT:
            target = AnalysisState.READY if met else AnalysisState.DRAFT
        elif old_state == AnalysisState.PHOTOS_READY:
            target = AnalysisState.READY if met else AnalysisState.PHOTOS_READY
        else:
            target = AnalysisState.READY
        _apply_transition(
            session,
            analysis,
            StateEvent.QUESTIONNAIRE_SUBMITTED,
            target,
            "问卷已保存" + ("" if met else f"；照片尚未满足要求（缺少：{'、'.join(missing_views) or '数量不足'}）"),
            now,
        )
        # Phase 7: 提交问卷时填充创建检测时固定的已发布版本；若旧任务没有绑定记录，
        # 则补绑当前版本。已绑定任务的 template_id/version_tag 不随重新提交而改变。
        # 该记录是追加式联动：尚未初始化 ops 表的旧部署不阻断原有问卷保存。
        try:
            with session.begin_nested():
                version = session.execute(
                    text(
                        "SELECT id, version_tag FROM ops_questionnaire_versions "
                        "WHERE is_current = TRUE AND status = 'published' "
                        "ORDER BY published_at DESC NULLS LAST, id DESC LIMIT 1"
                    )
                ).mappings().first()
                if version:
                    session.execute(
                        text(
                            "INSERT INTO ops_analysis_questionnaire_links "
                            "(analysis_id, template_id, version_tag, submitted_payload, created_at) "
                            "VALUES (:aid, :tid, :tag, CAST(:payload AS jsonb), now()) "
                            "ON CONFLICT (analysis_id) DO UPDATE SET "
                            "submitted_payload = EXCLUDED.submitted_payload, created_at = now()"
                        ),
                        {
                            "aid": analysis_id,
                            "tid": version["id"],
                            "tag": version["version_tag"],
                            "payload": json.dumps({key: data[key] for key in (
                                "care_goals", "wash_frequency", "routine_preference",
                                "fragrance_preference", "budget_min_cny", "budget_max_cny"
                            ) if key in data}, ensure_ascii=False),
                        },
                    )
        except ProgrammingError as exc:
            if getattr(exc.orig, "sqlstate", "") != "42P01":
                raise
            # ops 表由第七阶段运维初始化；缺表时旧版本检测流程保持可用。
            pass
    rt.store.invalidate(analysis_id)
    return get_snapshot(rt.db, rt.cache, rt.settings, analysis_id)


def start_or_retry(rt: "Runtime", analysis_id: str, photo_consent: bool = False) -> dict[str, Any]:
    """启动/重试分析。不在此处调用任何模型；仅做状态迁移与配置就绪检查。"""
    now = _now()
    missing_block = rt.gateway.missing_services()
    degraded_now = rt.gateway.degraded_services()
    with rt.db.session() as session:
        analysis = _load_for_update(session, analysis_id)
        state = analysis.state
        if state == AnalysisState.READY:
            event = StateEvent.START
        elif state in (AnalysisState.BLOCKED_CONFIG, AnalysisState.FAILED):
            event = StateEvent.RETRY
        else:
            raise ConflictError(
                "ANALYSIS_STATE_CONFLICT",
                f"当前状态（{state}）不能启动或重试分析",
                {"state": state},
            )
        if any(not photo.quality_passed for photo in analysis.photos):
            raise ConflictError("PHOTO_INVALID", "请删除或重新上传不合格照片")
        if not analysis.photos and not (rt.settings.min_photos or rt.settings.required_views):
            missing_block = [m for m in missing_block if m != "vision"]
            degraded_now = [m for m in degraded_now if m != "vision"]
        elif analysis.photos and rt.settings.app_env.lower() in {"prod", "production"} and not photo_consent:
            from ..errors import ServiceError
            raise ServiceError("PHOTO_CONSENT_REQUIRED", "请单独同意向视觉模型发送照片", 403)
        if missing_block:
            target = AnalysisState.BLOCKED_CONFIG
            detail = "AI 模型服务待接入：" + "、".join(missing_block) + "；未调用任何模型"
            analysis.error_code = "MODEL_NOT_CONFIGURED"
            analysis.error_message = detail
            analysis.missing_services = list(missing_block)
            analysis.completed_at = None
        else:
            target = AnalysisState.QUEUED
            detail = "资料就绪，进入分析队列"
            if event == StateEvent.RETRY:
                detail = "重新检查配置通过，进入分析队列"
            analysis.error_code = None
            analysis.error_message = None
            analysis.missing_services = []
            analysis.completed_at = None
            analysis.started_at = now
            analysis.degraded_services = list(degraded_now)
        if analysis.photos and photo_consent:
            detail += "；已确认照片外部处理 external-v1"
        _apply_transition(session, analysis, event, target, detail, now)
    rt.store.invalidate(analysis_id)
    return get_snapshot(rt.db, rt.cache, rt.settings, analysis_id)
