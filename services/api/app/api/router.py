"""/api/v1 路由：照片上传、质检、问卷、启动/重试、快照、报告、日志与统计。

身份认证说明：第三阶段尚未接入第五阶段用户中心，以下接口当前为匿名会话模式——
资源使用不可枚举 UUID，不校验 Authorization；正式登录鉴权与用户归属校验由第五阶段接入后启用。
请勿在未接入鉴权前直接暴露到公网。
"""
from __future__ import annotations

from typing import Any, Literal

from fastapi import APIRouter, Depends, File, Query, Request, UploadFile
from fastapi.responses import JSONResponse, Response
from sqlalchemy import select
from starlette.concurrency import run_in_threadpool

from ..domain.schemas import (
    AICallOut,
    AIStatsOut,
    AIStatusOut,
    AnalysisCreate,
    AnalysisSnapshot,
    EventOut,
    Questionnaire,
    ReportOut,
    RunOut,
)
from ..errors import ConflictError, NotFoundError, ServiceError
from ..models import AICall, Analysis, Photo
from ..services import telemetry
from ..services.analysis_service import (
    ALLOWED_VIEWS,
    create_analysis,
    delete_photo,
    start_or_retry,
    submit_questionnaire,
    upload_photo,
)
from ..services.reports import get_report_payload
from ..services.snapshots import get_snapshot
from .phase10 import router as phase10_router
from ..integration.ai_access import unified_ai_guard

# 第十一阶段：统一入口下通过 app.state.ai_require_auth 开启认证与归属校验；
# 单模块 AI 模式保持原匿名契约不变（见 integration/ai_access.py）。
router = APIRouter(prefix="/api/v1", dependencies=[Depends(unified_ai_guard)])

# 第十阶段：模型版本管理 / 商品推荐反馈 / AI 评测 / 训练样本治理
router.include_router(phase10_router)

AUTH_NOTE = "当前阶段匿名会话（UUID 资源、无登录鉴权）；第五阶段用户中心接入后启用正式鉴权。"


def _rt(request: Request):
    return request.app.state.runtime


def _ensure_analysis(rt, analysis_id: str) -> Analysis:
    with rt.db.session() as session:
        analysis = session.get(Analysis, analysis_id)
        if analysis is None:
            raise NotFoundError("分析任务不存在")
        return analysis


# --------------------------------------------------------------------------- system
@router.get("/health", tags=["system"], summary="健康检查（数据库 / Redis / AI 就绪概览）")
def health(request: Request) -> dict[str, Any]:
    rt = _rt(request)
    infra = rt.health()
    ai = rt.gateway.status_dict()
    return {
        "status": "ok" if infra["database"] == "ok" else "error",
        "service": rt.settings.app_name,
        "version": rt.settings.app_version,
        "database": infra["database"],
        "cache": infra["cache"],
        "ai": {
            "ready": ai["ready"],
            "fully_configured": ai["fully_configured"],
            "missing_services": ai["missing_services"],
        },
        "auth_mode": "anonymous_session_pending_phase5",
    }


@router.get("/ai/status", response_model=AIStatusOut, tags=["ai"], summary="AI 服务接入状态（不泄露密钥）")
def ai_status(request: Request) -> dict[str, Any]:
    rt = _rt(request)
    data = rt.gateway.status_dict()
    infra = rt.health()
    data["infrastructure"] = infra
    return data


@router.get("/ai/stats", response_model=AIStatsOut, tags=["ai"], summary="模型调用日志聚合与费用统计")
def ai_stats(request: Request, analysis_id: str | None = Query(default=None)) -> dict[str, Any]:
    rt = _rt(request)
    if analysis_id:
        _ensure_analysis(rt, analysis_id)
    return telemetry.get_ai_stats(rt.db, analysis_id)


@router.get("/ai/calls", tags=["ai"], summary="最近模型调用明细（脱敏，不含提示词正文 / 密钥）")
def ai_calls(
    request: Request,
    analysis_id: str | None = Query(default=None),
    limit: int = Query(default=100, ge=1, le=300),
) -> dict[str, Any]:
    rt = _rt(request)
    if analysis_id:
        _ensure_analysis(rt, analysis_id)
    calls = telemetry.list_ai_calls(rt.db, analysis_id, limit)
    # 用 schema 做一次契约校验
    validated = [AICallOut.model_validate(c).model_dump(mode="json") for c in calls]
    return {"items": validated, "count": len(validated)}


# --------------------------------------------------------------------------- analyses
@router.post(
    "/analyses",
    response_model=AnalysisSnapshot,
    status_code=201,
    tags=["analyses"],
    summary="创建分析任务（初始状态 draft）",
)
def create(payload: AnalysisCreate, request: Request) -> dict[str, Any]:
    snapshot = create_analysis(_rt(request), payload.nickname)
    identity = getattr(request.state, "ai_identity", None)
    if identity:
        # 统一入口：把新任务归属到当前登录用户，供后续资源访问校验使用
        from ..integration.ai_access import link_analysis

        link_analysis(snapshot["id"], str(identity["id"]))
    return snapshot


@router.get(
    "/analyses/{analysis_id}",
    response_model=AnalysisSnapshot,
    tags=["analyses"],
    summary="获取分析快照（真实状态机进度，供前端轮询）",
)
def get_analysis(analysis_id: str, request: Request) -> dict[str, Any]:
    rt = _rt(request)
    return get_snapshot(rt.db, rt.cache, rt.settings, analysis_id)


@router.post(
    "/analyses/{analysis_id}/photos",
    response_model=AnalysisSnapshot,
    status_code=201,
    tags=["photos"],
    summary="上传单张照片并执行本地技术质检（multipart: file + view_type）",
)
async def upload(
    analysis_id: str,
    request: Request,
    view_type: str = Query(..., description="top=头顶/发缝；hairline=前额发际线；side=侧面/整体；other=其他"),
    file: UploadFile = File(...),
) -> dict[str, Any]:
    rt = _rt(request)
    if view_type not in ALLOWED_VIEWS:
        raise ServiceError("PHOTO_VIEW_INVALID", f"不支持的拍摄角度：{view_type}", 422)
    if rt.settings.app_env.lower() in {"prod", "production"} and request.headers.get("x-photo-consent") != "external-v1":
        raise ServiceError("PHOTO_CONSENT_REQUIRED", "请先单独确认照片处理授权", 403)
    raw = await file.read(rt.settings.max_photo_bytes + 1)
    if len(raw) > rt.settings.max_photo_bytes:
        raise ServiceError(
            "PHOTO_TOO_LARGE",
            f"单张照片不能超过 {rt.settings.max_photo_bytes // (1024 * 1024)}MB",
            413,
        )
    return await run_in_threadpool(
        upload_photo, rt, analysis_id, view_type, file.filename or "", file.content_type, raw
    )


@router.delete(
    "/analyses/{analysis_id}/photos/{photo_id}",
    response_model=AnalysisSnapshot,
    tags=["photos"],
    summary="删除照片（仅分析开始前；状态机会重算照片就绪状态）",
)
def remove_photo(analysis_id: str, photo_id: str, request: Request) -> dict[str, Any]:
    return delete_photo(_rt(request), analysis_id, photo_id, owner_verified=bool(getattr(request.state, "ai_identity", None)))


@router.get("/analyses/{analysis_id}/photos/{photo_id}/file", tags=["photos"], summary="读取已重编码的照片文件")
def photo_file(analysis_id: str, photo_id: str, request: Request) -> Response:
    rt = _rt(request)
    with rt.db.session() as session:
        photo = session.scalars(
            select(Photo).where(Photo.analysis_id == analysis_id, Photo.id == photo_id)
        ).first()
        if photo is None:
            raise NotFoundError("照片不存在")
        filename = photo.filename
    if not rt.storage.exists(filename):
        raise NotFoundError("照片文件不存在")
    return Response(
        content=rt.storage.read(filename),
        media_type="image/jpeg",
        headers={"Cache-Control": "private, max-age=300"},
    )


@router.put(
    "/analyses/{analysis_id}/questionnaire",
    response_model=AnalysisSnapshot,
    tags=["questionnaire"],
    summary="提交 / 更新问卷（照片齐全时状态自动进入 ready）",
)
def put_questionnaire(analysis_id: str, payload: Questionnaire, request: Request) -> dict[str, Any]:
    return submit_questionnaire(_rt(request), analysis_id, payload)


@router.post(
    "/analyses/{analysis_id}/start",
    response_model=AnalysisSnapshot,
    status_code=202,
    tags=["analyses"],
    summary="开始多智能体分析（先检查模型配置；缺失时进入 blocked_config，绝不伪造结果）",
)
async def start(analysis_id: str, request: Request) -> dict[str, Any]:
    rt = _rt(request)
    snapshot = await run_in_threadpool(start_or_retry, rt, analysis_id, request.headers.get("x-photo-consent") == "external-v1")
    if snapshot["state"] == "queued":
        rt.engine.submit(analysis_id)
    return snapshot


@router.post(
    "/analyses/{analysis_id}/retry",
    response_model=AnalysisSnapshot,
    status_code=202,
    tags=["analyses"],
    summary="重试失败任务或重新检查模型配置（blocked_config / failed）",
)
async def retry(analysis_id: str, request: Request) -> dict[str, Any]:
    rt = _rt(request)
    snapshot = await run_in_threadpool(start_or_retry, rt, analysis_id, request.headers.get("x-photo-consent") == "external-v1")
    if snapshot["state"] == "queued":
        rt.engine.submit(analysis_id)
    return snapshot


# --------------------------------------------------------------------------- report
@router.get("/analyses/{analysis_id}/report", response_model=ReportOut, tags=["report"], summary="获取已保存的报告")
def analysis_report(analysis_id: str, request: Request) -> dict[str, Any]:
    rt = _rt(request)
    _ensure_analysis(rt, analysis_id)
    with rt.db.session() as session:
        analysis = session.get(Analysis, analysis_id)
        if analysis is None or analysis.report is None:
            raise ConflictError(
                "REPORT_NOT_READY",
                f"报告尚未生成（当前状态：{analysis.state if analysis else 'unknown'}）",
                {"state": analysis.state if analysis else None},
            )
    return get_report_payload(rt.db, analysis_id=analysis_id)


@router.get("/reports/{report_id}", response_model=ReportOut, tags=["report"], summary="按报告 ID 获取报告")
def report_by_id(report_id: str, request: Request) -> dict[str, Any]:
    return get_report_payload(_rt(request).db, report_id=report_id)


@router.get("/analyses/{analysis_id}/report/export", tags=["report"], summary="导出报告（md 或 json 附件）")
def export_report(
    analysis_id: str,
    request: Request,
    format: Literal["md", "json"] = Query(default="md"),
) -> Response:
    rt = _rt(request)
    _ensure_analysis(rt, analysis_id)
    with rt.db.session() as session:
        analysis = session.get(Analysis, analysis_id)
        if analysis is None or analysis.report is None:
            raise ConflictError("REPORT_NOT_READY", "报告尚未生成，无法导出", {"state": analysis.state if analysis else None})
    payload = get_report_payload(rt.db, analysis_id=analysis_id)
    filename = f"hairbee-report-{analysis_id[:8]}.{format}"
    if format == "json":
        return JSONResponse(
            content=payload, headers={"Content-Disposition": f'attachment; filename="{filename}"'}
        )
    return Response(
        content=payload["markdown"],
        media_type="text/markdown; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


# --------------------------------------------------------------------------- traces
@router.get("/analyses/{analysis_id}/runs", tags=["traces"], summary="智能体运行日志（输入 / 输出 / 耗时 / 错误）")
def analysis_runs(analysis_id: str, request: Request) -> dict[str, Any]:
    rt = _rt(request)
    _ensure_analysis(rt, analysis_id)
    runs = [RunOut.model_validate(r).model_dump(mode="json") for r in telemetry.list_runs(rt.db, analysis_id)]
    return {"analysis_id": analysis_id, "runs": runs}


@router.get("/analyses/{analysis_id}/events", tags=["traces"], summary="显式状态机迁移审计事件")
def analysis_events(analysis_id: str, request: Request) -> dict[str, Any]:
    rt = _rt(request)
    _ensure_analysis(rt, analysis_id)
    events = [EventOut.model_validate(e).model_dump(mode="json") for e in telemetry.list_events(rt.db, analysis_id)]
    return {"analysis_id": analysis_id, "events": events}


@router.get("/analyses/{analysis_id}/ai-calls", tags=["traces"], summary="该分析的模型调用明细（含失败 / 重试 / 降级 / 费用）")
def analysis_calls(analysis_id: str, request: Request, limit: int = Query(default=200, ge=1, le=300)) -> dict[str, Any]:
    rt = _rt(request)
    _ensure_analysis(rt, analysis_id)
    calls = [AICallOut.model_validate(c).model_dump(mode="json") for c in telemetry.list_ai_calls(rt.db, analysis_id, limit)]
    return {"analysis_id": analysis_id, "items": calls, "count": len(calls)}
