"""第十阶段 API：统一模型版本管理、商品推荐反馈、AI 评测与训练样本治理。

管理端接口统一要求请求头 ``X-Admin-Token``，与 Settings.admin_token（环境变量
``ADMIN_TOKEN``）比较；未配置时 fail-closed 返回 503，避免管理操作无鉴权暴露。
本模块不执行任何真实模型微调，也不会生成或调用未公开的模型权重。
"""
from __future__ import annotations

import secrets
import uuid
from datetime import datetime, timezone
from typing import Any, Literal

from fastapi import APIRouter, Depends, Header, Query, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import select

from ..ai.contracts import VisionOutput
from ..domain.schemas import Questionnaire
from ..errors import ConflictError, NotFoundError, ServiceError
from ..models import Analysis, EvalRun, EvalSample, ProductFeedback
from ..products.catalog import load_catalog

# 挂载到既有 /api/v1 主路由下（router.include_router(phase10_router)），此处不再重复加前缀。
router = APIRouter()

_bearer = HTTPBearer(auto_error=False)


async def _feedback_actor(
    request: Request, credentials: HTTPAuthorizationCredentials | None
) -> str | None:
    """第十一阶段：统一入口下商品反馈接口必须登录（匿名 AI 单模块模式保持原契约）。"""
    if not getattr(request.app.state, "ai_require_auth", False):
        return None
    from ..core.exceptions import ForbiddenError
    from ..integration.auth_bridge import resolve_foundation_user

    if credentials is None or credentials.scheme.lower() != "bearer" or not credentials.credentials.strip():
        raise ServiceError("AUTH_REQUIRED", "请先登录后再操作", 401, {"www_authenticate": "Bearer"})
    try:
        identity = await run_in_threadpool(resolve_foundation_user, credentials.credentials.strip())
    except ForbiddenError as exc:
        raise ServiceError("ACCOUNT_DISABLED", "账号已被停用或注销", 403) from exc
    except Exception as exc:  # noqa: BLE001 - 无法验证的凭证一律拒绝
        if getattr(exc, "code", None) == 40101:
            raise ServiceError("TOKEN_EXPIRED", "登录已过期，请重新登录", 401) from exc
        raise ServiceError("TOKEN_INVALID", "登录凭证无效", 401) from exc
    return str(identity["id"])


def _owned_analysis_ids(user_id: str) -> set[str]:
    from ..integration.analysis_router import AnalysisLink, _engine

    with _engine().connect() as conn:
        rows = conn.execute(select(AnalysisLink.analysis_id).where(AnalysisLink.user_id == user_id)).all()
    return {str(r[0]) for r in rows if r[0]}

Modality = Literal["text", "vision", "embedding"]
FeedbackAction = Literal[
    "like", "dislike", "not_suitable", "irritation", "purchased", "would_repurchase", "neutral"
]
TaskType = Literal["orchestrator", "vision", "hair_profile", "recommendation", "content", "cross_validation"]


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", protected_namespaces=())


def _rt(request: Request):
    return request.app.state.runtime


def _iso(dt: datetime | None) -> str | None:
    return dt.isoformat() if dt else None


def require_admin(
    request: Request,
    x_admin_token: str | None = Header(default=None, alias="X-Admin-Token"),
) -> None:
    """管理端鉴权：fail-closed。未配置 ADMIN_TOKEN 时直接 503。"""
    settings = _rt(request).settings
    expected = str(getattr(settings, "admin_token", "") or "").strip()
    if not expected:
        raise ServiceError(
            "ADMIN_TOKEN_NOT_CONFIGURED",
            "管理端接口未配置 ADMIN_TOKEN（请求头 X-Admin-Token），已按 fail-closed 原则拒绝访问",
            503,
        )
    if not x_admin_token or not secrets.compare_digest(str(x_admin_token), expected):
        raise ServiceError("ADMIN_UNAUTHORIZED", "缺少或错误的 X-Admin-Token", 401)


def _bad(exc: Exception) -> ServiceError:
    return ServiceError("PHASE10_BAD_REQUEST", str(exc), 400)


def _labels_payload(value: dict[str, Any] | list[str] | None) -> dict[str, Any] | None:
    if value is None:
        return None
    if isinstance(value, dict):
        return value
    return {"tags": [str(x) for x in value]}


# ---------------------------------------------------------------------------
# 请求体 Schema
# ---------------------------------------------------------------------------


class ModelRegisterIn(StrictModel):
    modality: Modality
    provider: str = Field(min_length=1, max_length=64)
    model: str = Field(min_length=1, max_length=120)
    version_label: str = Field(min_length=1, max_length=64)
    notes: str = Field(default="", max_length=500)

    @field_validator("provider", "model", "version_label")
    @classmethod
    def _strip(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("不能为空")
        return v


class ProductFeedbackIn(StrictModel):
    analysis_id: str | None = Field(default=None, max_length=36)
    product_uid: str = Field(min_length=1, max_length=64)
    action: FeedbackAction
    rating: int | None = Field(default=None, ge=1, le=5)
    comment: str = Field(default="", max_length=500)

    @field_validator("product_uid")
    @classmethod
    def _uid(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("product_uid 不能为空")
        return v


class EvalSampleIn(StrictModel):
    id: str | None = Field(default=None, pattern=r"^[A-Za-z0-9][A-Za-z0-9._-]{2,63}$")
    version: str = Field(default="v1", pattern=r"^[A-Za-z0-9][A-Za-z0-9._-]{0,23}$")
    category: str = Field(min_length=1, max_length=40)
    title: str = Field(min_length=1, max_length=120)
    payload: dict[str, Any]
    active: bool = True

    @field_validator("payload")
    @classmethod
    def _payload(cls, v: dict[str, Any]) -> dict[str, Any]:
        for key in ("questionnaire", "vision", "expectations"):
            if key not in v:
                raise ValueError(f"payload 缺少必填键：{key}")
        Questionnaire.model_validate(v["questionnaire"])
        VisionOutput.model_validate(v["vision"])
        if not isinstance(v["expectations"], dict) or "overall" not in v["expectations"]:
            raise ValueError("payload.expectations 必须是包含 overall 的对象")
        return v


class EvalSamplePatchIn(StrictModel):
    active: bool | None = None
    title: str | None = Field(default=None, min_length=1, max_length=120)
    category: str | None = Field(default=None, min_length=1, max_length=40)


class EvalRunIn(StrictModel):
    execution_mode: Literal["stub", "live"] = "stub"
    sample_version: str = Field(default="v1", max_length=24)
    timeout_s: float = Field(default=90.0, ge=5.0, le=600.0)


class TuningIngestIn(StrictModel):
    task_type: TaskType
    input_data: dict[str, Any]
    output_data: dict[str, Any]
    authorization_ref: str = Field(min_length=1, max_length=200)
    authorized_by: str = Field(min_length=1, max_length=120)
    consent_personal_data: bool
    source_analysis_id: str | None = Field(default=None, max_length=36)
    labels: dict[str, Any] | list[str] | None = None
    notes: str = Field(default="", max_length=500)


class TuningReviewIn(StrictModel):
    decision: Literal["approve", "reject"]
    reviewer: str = Field(min_length=1, max_length=120)
    labels: dict[str, Any] | list[str] | None = None
    note: str = Field(default="", max_length=500)


class TuningDatasetIn(StrictModel):
    version: str = Field(pattern=r"^[A-Za-z0-9][A-Za-z0-9._-]{0,59}$")
    name: str = Field(default="", max_length=120)
    seed: int = 42
    train_ratio: float = Field(default=0.8, gt=0.5, lt=1.0)
    task_types: list[TaskType] | None = None
    notes: str = Field(default="", max_length=500)


class TuningCompareIn(StrictModel):
    comparison: dict[str, Any]

    @field_validator("comparison")
    @classmethod
    def _not_trained(cls, v: dict[str, Any]) -> dict[str, Any]:
        if v.get("trained") is True or v.get("fine_tuned") is True:
            raise ValueError("当前未接入供应商权重与训练执行器，不得声明 trained=true；仅可记录基线/候选方案的评测结果对比")
        return v


# ---------------------------------------------------------------------------
# 模型版本管理（只读列表公开；登记/切换/停用需管理员）
# ---------------------------------------------------------------------------


@router.get("/models/versions", tags=["phase10-models"], summary="模型版本登记列表（只读，不含密钥）")
def list_model_versions(
    request: Request, modality: Modality | None = Query(default=None)
) -> dict[str, Any]:
    rt = _rt(request)
    items = rt.registry.list_versions(modality)
    return {
        "items": items,
        "count": len(items),
        "note": "文本（DeepSeek 优先）、视觉、Embedding 独立登记/切换；切换即时生效于网关的新调用；版本只登记元数据，不保存任何 API Key。",
    }


@router.post(
    "/admin/models/versions",
    status_code=201,
    tags=["phase10-models"],
    summary="登记模型版本（候选）",
    dependencies=[Depends(require_admin)],
)
def register_model_version(request: Request, payload: ModelRegisterIn) -> dict[str, Any]:
    rt = _rt(request)
    try:
        item = rt.registry.register(**payload.model_dump())
    except ValueError as exc:
        raise _bad(exc) from exc
    return {"item": item}


@router.post(
    "/admin/models/versions/{version_id}/activate",
    tags=["phase10-models"],
    summary="把指定版本设为该模态当前默认版本（即时生效）",
    dependencies=[Depends(require_admin)],
)
def activate_model_version(request: Request, version_id: str) -> dict[str, Any]:
    rt = _rt(request)
    try:
        return rt.registry.activate(version_id)
    except ValueError as exc:
        msg = str(exc)
        if "不存在" in msg:
            raise NotFoundError(msg) from exc
        raise ServiceError("MODEL_VERSION_CONFLICT", msg, 409) from exc


@router.post(
    "/admin/models/versions/{version_id}/retire",
    tags=["phase10-models"],
    summary="停用模型版本（当前默认版本不可停用）",
    dependencies=[Depends(require_admin)],
)
def retire_model_version(request: Request, version_id: str) -> dict[str, Any]:
    rt = _rt(request)
    try:
        item = rt.registry.retire(version_id)
    except ValueError as exc:
        msg = str(exc)
        if "不存在" in msg:
            raise NotFoundError(msg) from exc
        raise ServiceError("MODEL_VERSION_CONFLICT", msg, 409) from exc
    return {"item": item}


# ---------------------------------------------------------------------------
# 商品推荐反馈（公开；写入 product_feedback，供后续推荐排序作为反馈信号）
# ---------------------------------------------------------------------------


def _feedback_public(row: ProductFeedback) -> dict[str, Any]:
    return {
        "id": row.id,
        "analysis_id": row.analysis_id,
        "product_uid": row.product_uid,
        "action": row.action,
        "rating": row.rating,
        "comment": row.comment,
        "created_at": _iso(row.created_at),
    }


@router.post(
    "/product-feedback",
    status_code=201,
    tags=["phase10-feedback"],
    summary="提交商品推荐反馈（喜欢/不适合/刺激/购买等），写入推荐反馈表",
)
async def create_product_feedback(
    request: Request,
    payload: ProductFeedbackIn,
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
) -> dict[str, Any]:
    uid = await _feedback_actor(request, credentials)
    rt = _rt(request)
    catalog = load_catalog()
    if payload.product_uid not in catalog.by_uid():
        raise ServiceError(
            "FEEDBACK_PRODUCT_NOT_FOUND", f"商品不存在于当前商品目录：{payload.product_uid}", 404
        )
    if uid is not None:
        # 统一入口：必须绑定自己的分析任务，防止匿名伪造他人 analysis_id 写入反馈
        if not payload.analysis_id:
            raise ServiceError("ANALYSIS_REQUIRED", "请先完成一次分析后再提交反馈", 400)
        if payload.analysis_id not in await run_in_threadpool(_owned_analysis_ids, uid):
            raise NotFoundError("分析任务不存在或无权访问")
    if payload.analysis_id:
        with rt.db.session_factory() as session:
            if session.get(Analysis, payload.analysis_id) is None:
                raise NotFoundError("分析任务不存在")
    row = ProductFeedback(
        id=uuid.uuid4().hex,
        analysis_id=payload.analysis_id,
        product_uid=payload.product_uid,
        action=payload.action,
        rating=payload.rating,
        comment=payload.comment.strip(),
        created_at=datetime.now(timezone.utc),
    )
    with rt.db.session_factory() as session:
        session.add(row)
        session.commit()
        session.refresh(row)
        item = _feedback_public(row)
    return {
        "item": item,
        "policy": "反馈仅包含商品 UID 与结构化动作/评分；负面动作（dislike/not_suitable/irritation）会在后续推荐迭代中排除对应商品，不会伪造为真实购买记录。",
    }


@router.get("/product-feedback", tags=["phase10-feedback"], summary="查询商品推荐反馈列表")
async def list_product_feedback(
    request: Request,
    product_uid: str | None = Query(default=None, max_length=64),
    limit: int = Query(default=50, ge=1, le=200),
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
) -> dict[str, Any]:
    uid = await _feedback_actor(request, credentials)
    rt = _rt(request)
    stmt = select(ProductFeedback).order_by(ProductFeedback.created_at.desc())
    if product_uid:
        stmt = stmt.where(ProductFeedback.product_uid == product_uid)
    with rt.db.session_factory() as session:
        rows = list(session.execute(stmt.limit(limit)).scalars().all())
        if uid is not None:
            owned = await run_in_threadpool(_owned_analysis_ids, uid)
            rows = [r for r in rows if r.analysis_id in owned]
        items = [_feedback_public(r) for r in rows]
    return {"items": items, "count": len(items)}


# ---------------------------------------------------------------------------
# 评测样本管理（独立于开发测试夹具；存 ai_eval_samples）
# ---------------------------------------------------------------------------


@router.post(
    "/admin/eval/samples/seed",
    tags=["phase10-eval"],
    summary="幂等写入内置评测样本（不覆盖已有样本）",
    dependencies=[Depends(require_admin)],
)
def seed_eval_samples(request: Request) -> dict[str, Any]:
    rt = _rt(request)
    from ..evaluation import ensure_samples
    from ..evaluation.samples import SAMPLE_VERSION

    created = ensure_samples(rt.db)
    return {"created": created, "version": SAMPLE_VERSION}


@router.get(
    "/admin/eval/samples",
    tags=["phase10-eval"],
    summary="列出评测样本（含完整 payload，便于审核）",
    dependencies=[Depends(require_admin)],
)
def list_eval_samples(
    request: Request,
    include_inactive: bool = Query(default=False),
    version: str | None = Query(default=None, max_length=24),
) -> dict[str, Any]:
    rt = _rt(request)
    stmt = select(EvalSample).order_by(EvalSample.id.asc())
    if not include_inactive:
        stmt = stmt.where(EvalSample.active.is_(True))
    if version:
        stmt = stmt.where(EvalSample.version == version)
    with rt.db.session_factory() as session:
        rows = list(session.execute(stmt).scalars().all())
        items = [
            {
                "id": r.id,
                "version": r.version,
                "category": r.category,
                "title": r.title,
                "active": r.active,
                "payload": r.payload,
                "created_at": _iso(r.created_at),
            }
            for r in rows
        ]
    return {"items": items, "count": len(items)}


@router.post(
    "/admin/eval/samples",
    status_code=201,
    tags=["phase10-eval"],
    summary="新增评测样本（校验问卷与视觉 schema）",
    dependencies=[Depends(require_admin)],
)
def create_eval_sample(request: Request, payload: EvalSampleIn) -> dict[str, Any]:
    rt = _rt(request)
    sid = payload.id or f"custom-{uuid.uuid4().hex[:16]}"
    with rt.db.session_factory() as session:
        if session.get(EvalSample, sid) is not None:
            raise ConflictError("EVAL_SAMPLE_EXISTS", f"评测样本已存在：{sid}", None)
        row = EvalSample(
            id=sid,
            version=payload.version,
            category=payload.category,
            title=payload.title,
            payload=payload.payload,
            active=payload.active,
            created_at=datetime.now(timezone.utc),
        )
        session.add(row)
        session.commit()
        session.refresh(row)
        item = {
            "id": row.id,
            "version": row.version,
            "category": row.category,
            "title": row.title,
            "active": row.active,
            "created_at": _iso(row.created_at),
        }
    return {"item": item}


@router.patch(
    "/admin/eval/samples/{sample_id}",
    tags=["phase10-eval"],
    summary="启停/改名评测样本",
    dependencies=[Depends(require_admin)],
)
def patch_eval_sample(request: Request, sample_id: str, payload: EvalSamplePatchIn) -> dict[str, Any]:
    rt = _rt(request)
    with rt.db.session_factory() as session:
        row = session.get(EvalSample, sample_id)
        if row is None:
            raise NotFoundError(f"评测样本不存在：{sample_id}")
        if payload.active is not None:
            row.active = payload.active
        if payload.title is not None:
            row.title = payload.title
        if payload.category is not None:
            row.category = payload.category
        session.commit()
        session.refresh(row)
        item = {
            "id": row.id,
            "version": row.version,
            "category": row.category,
            "title": row.title,
            "active": row.active,
            "created_at": _iso(row.created_at),
        }
    return {"item": item}


# ---------------------------------------------------------------------------
# 评测执行与结果查询（真实执行；stub 模式仅测管线与规则，不代表真实模型能力）
# ---------------------------------------------------------------------------


@router.post(
    "/admin/eval/runs",
    status_code=201,
    tags=["phase10-eval"],
    summary="执行一轮评测并落库（需已配置文本+视觉模型才允许 live 模式）",
    dependencies=[Depends(require_admin)],
)
async def run_evaluation(request: Request, payload: EvalRunIn) -> dict[str, Any]:
    rt = _rt(request)
    if payload.execution_mode == "live":
        if not (rt.gateway.is_available("text") and rt.gateway.is_available("vision")):
            raise ServiceError(
                "LIVE_MODE_NOT_CONFIGURED",
                "live 评测模式需要同时配置文本与视觉模型；当前模型网关不满足，已按 fail-closed 拒绝，不会用 stub 冒充 live",
                503,
            )
    try:
        result = await rt.evaluator.run(
            execution_mode=payload.execution_mode,
            sample_version=payload.sample_version,
            timeout_s=payload.timeout_s,
        )
    except ValueError as exc:
        raise _bad(exc) from exc
    except RuntimeError as exc:
        raise ServiceError("EVAL_EXECUTION_FAILED", str(exc), 503) from exc
    return result


def _eval_run_summary(row: EvalRun) -> dict[str, Any]:
    return {
        "id": row.id,
        "execution_mode": row.execution_mode,
        "sample_version": row.sample_version,
        "sample_count": row.sample_count,
        "metrics": row.metrics,
        "provenance": row.provenance,
        "created_at": _iso(row.created_at),
    }


@router.get(
    "/admin/eval/runs",
    tags=["phase10-eval"],
    summary="查询历史评测运行（摘要）",
    dependencies=[Depends(require_admin)],
)
def list_eval_runs(request: Request, limit: int = Query(default=20, ge=1, le=100)) -> dict[str, Any]:
    rt = _rt(request)
    stmt = select(EvalRun).order_by(EvalRun.created_at.desc()).limit(limit)
    with rt.db.session_factory() as session:
        rows = list(session.execute(stmt).scalars().all())
        items = [_eval_run_summary(r) for r in rows]
    return {"items": items, "count": len(items)}


@router.get(
    "/admin/eval/runs/{run_id}",
    tags=["phase10-eval"],
    summary="获取单次评测运行完整结果（含 11 项指标、差距与明细）",
    dependencies=[Depends(require_admin)],
)
def get_eval_run(request: Request, run_id: str) -> dict[str, Any]:
    rt = _rt(request)
    with rt.db.session_factory() as session:
        row = session.get(EvalRun, run_id)
        if row is None:
            raise NotFoundError(f"评测运行不存在：{run_id}")
        return {
            "id": row.id,
            "execution_mode": row.execution_mode,
            "sample_version": row.sample_version,
            "sample_count": row.sample_count,
            "metrics": row.metrics,
            "details": row.details,
            "provenance": row.provenance,
            "created_at": _iso(row.created_at),
        }


# ---------------------------------------------------------------------------
# 训练样本治理 / 数据集划分 / JSONL 导出 / 评测对比（仅预留，不执行真实训练）
# ---------------------------------------------------------------------------


@router.post(
    "/admin/tuning/samples",
    status_code=201,
    tags=["phase10-tuning"],
    summary="导入经授权、脱敏、质检的训练样本（进入 pending 审核）",
    dependencies=[Depends(require_admin)],
)
def ingest_tuning_sample(request: Request, payload: TuningIngestIn) -> dict[str, Any]:
    rt = _rt(request)
    try:
        data = payload.model_dump()
        data["labels"] = _labels_payload(data.get("labels"))
        return {"item": rt.tuning.ingest(**data)}
    except ValueError as exc:
        raise _bad(exc) from exc


@router.get(
    "/admin/tuning/samples",
    tags=["phase10-tuning"],
    summary="列出训练样本（可按审核状态/任务类型/数据集版本过滤）",
    dependencies=[Depends(require_admin)],
)
def list_tuning_samples(
    request: Request,
    status: str | None = Query(default=None),
    task_type: str | None = Query(default=None),
    dataset_version: str | None = Query(default=None),
) -> dict[str, Any]:
    rt = _rt(request)
    items = rt.tuning.list_samples(status=status, task_type=task_type, dataset_version=dataset_version)
    return {"items": items, "count": len(items)}


@router.post(
    "/admin/tuning/samples/{sample_id}/review",
    tags=["phase10-tuning"],
    summary="审核训练样本（approve/reject；approve 要求质检通过且脱敏后无 PII）",
    dependencies=[Depends(require_admin)],
)
def review_tuning_sample(request: Request, sample_id: str, payload: TuningReviewIn) -> dict[str, Any]:
    rt = _rt(request)
    try:
        data = payload.model_dump()
        data["labels"] = _labels_payload(data.get("labels"))
        return {"item": rt.tuning.review(sample_id, **data)}
    except ValueError as exc:
        msg = str(exc)
        if "不存在" in msg:
            raise NotFoundError(msg) from exc
        raise ServiceError("TUNING_REVIEW_REJECTED", msg, 409) from exc


@router.post(
    "/admin/tuning/datasets",
    status_code=201,
    tags=["phase10-tuning"],
    summary="划分训练集/验证集并固化数据集版本（仅用已审核样本）",
    dependencies=[Depends(require_admin)],
)
def build_tuning_dataset(request: Request, payload: TuningDatasetIn) -> dict[str, Any]:
    rt = _rt(request)
    try:
        return {"item": rt.tuning.build_dataset(**payload.model_dump())}
    except ValueError as exc:
        raise _bad(exc) from exc


@router.get(
    "/admin/tuning/datasets",
    tags=["phase10-tuning"],
    summary="列出数据集版本",
    dependencies=[Depends(require_admin)],
)
def list_tuning_datasets(request: Request) -> dict[str, Any]:
    rt = _rt(request)
    items = rt.tuning.list_datasets()
    return {"items": items, "count": len(items)}


@router.post(
    "/admin/tuning/datasets/{version}/export",
    tags=["phase10-tuning"],
    summary="导出 JSONL（train/validation + manifest），并记录导出时间",
    dependencies=[Depends(require_admin)],
)
def export_tuning_dataset(request: Request, version: str) -> dict[str, Any]:
    rt = _rt(request)
    try:
        return rt.tuning.export_jsonl(version)
    except ValueError as exc:
        msg = str(exc)
        if "不存在" in msg:
            raise NotFoundError(msg) from exc
        raise _bad(exc) from exc


@router.post(
    "/admin/tuning/datasets/{version}/comparison",
    tags=["phase10-tuning"],
    summary="记录评测结果对比（仅记录；未真实训练不得声明 trained=true）",
    dependencies=[Depends(require_admin)],
)
def record_tuning_comparison(request: Request, version: str, payload: TuningCompareIn) -> dict[str, Any]:
    rt = _rt(request)
    try:
        return rt.tuning.record_evaluation_comparison(version, payload.comparison)
    except ValueError as exc:
        msg = str(exc)
        if "不存在" in msg:
            raise NotFoundError(msg) from exc
        raise _bad(exc) from exc
