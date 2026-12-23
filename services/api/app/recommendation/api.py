"""第四阶段推荐域 FastAPI 路由（统一前缀 /api/v1）。

响应结构对齐项目基础域约定：
  成功：{"code": 0, "message": "ok", "data": ..., "request_id": "..."}
  失败：{"code": <业务码 431xx/439xx>, "message": "...", "data": null, "request_id": "...", "detail": {...}}
身份认证：用户端接口本阶段匿名可用（user_key 由请求体/查询参数提供，合并后接入基础域 JWT）；
          管理端接口统一依赖 X-Admin-Token 请求头（独立开发模式，见 deps.require_admin）。
"""
from __future__ import annotations

import uuid
from typing import Any

from fastapi import APIRouter, Depends, Query, Request, status
from fastapi.concurrency import run_in_threadpool
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from . import deps
from .config import get_reco_settings
from .constants import DEMO_DATASET_BANNER, KB_CODES
from .errors import RecoNotFoundError, RecoValidationError
from .explainer import public_product
from .pipeline import resolve_sources
from .schemas import (
    ActorRequest,
    ApplySuggestionsRequest,
    CompareRequest,
    FeedbackCreate,
    ImportDatasetRequest,
    RecommendationRequest,
    ReviewDecisionRequest,
)

router = APIRouter(prefix="/api/v1")

_bearer = HTTPBearer(auto_error=False)


async def _actor_key(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None,
    claimed: str | None = None,
) -> str | None:
    """第十一阶段：统一入口下推荐/反馈接口必须登录，且只能操作自己的数据。

    单模块推荐部署（无 foundation）返回 None，保持第四阶段匿名契约。
    """
    if not getattr(request.app.state, "reco_require_identity", False):
        return None
    from app.core.exceptions import ForbiddenError
    from app.errors import ServiceError
    from app.integration.auth_bridge import resolve_foundation_user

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
    uid = str(identity["id"])
    if claimed and claimed not in ("anonymous", uid):
        raise ServiceError("FORBIDDEN", "无权访问其他用户的数据", 403)
    return uid


def _rid(request: Request) -> str:
    return getattr(request.state, "request_id", None) or uuid.uuid4().hex


def ok(request: Request, data: Any = None, message: str = "ok") -> dict[str, Any]:
    return {"code": 0, "message": message, "data": data, "request_id": _rid(request)}


# ============================================================================
# 元信息 / 健康检查
# ============================================================================
@router.get("/recommendation/meta/status", tags=["recommendation-meta"], summary="推荐引擎与数据集状态")
def recommendation_status(request: Request, engine: Any = Depends(deps.get_engine)) -> dict[str, Any]:
    return ok(request, engine.status())


@router.get("/recommendation/meta/dimensions", tags=["recommendation-meta"], summary="评分维度与默认权重")
def recommendation_dimensions(request: Request, engine: Any = Depends(deps.get_engine)) -> dict[str, Any]:
    status = engine.status()
    return ok(
        request,
        {
            "dimensions": status["dimensions"],
            "formula": "final_score = Σ weight_i × score_i（权重归一化到 1.0）",
            "diversity": {
                "max_per_brand_default": engine.settings.default_max_per_brand,
                "max_per_category_default": engine.settings.default_max_per_category,
                "similarity_threshold_default": engine.settings.diversity_similarity_threshold,
            },
        },
    )


# ============================================================================
# 推荐
# ============================================================================
@router.post("/recommendations", status_code=status.HTTP_201_CREATED, tags=["recommendation"], summary="生成个性化商品推荐（含完整匹配过程）")
async def create_recommendation(
    request: Request,
    payload: RecommendationRequest,
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
    engine: Any = Depends(deps.get_engine),
) -> dict[str, Any]:
    uid = await _actor_key(request, credentials, payload.user_key)
    if uid:
        payload = payload.model_copy(update={"user_key": uid})
    result = engine.recommend(payload)
    return ok(request, result)


@router.get("/recommendations", tags=["recommendation"], summary="查询历史推荐记录")
async def list_recommendations(
    request: Request,
    user_key: str | None = Query(default=None, max_length=80),
    limit: int = Query(default=20, ge=1, le=100),
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
    engine: Any = Depends(deps.get_engine),
) -> dict[str, Any]:
    uid = await _actor_key(request, credentials, user_key)
    items = engine.list_recommendations(user_key=uid or user_key, limit=limit)
    return ok(request, {"items": items, "total": len(items)})


@router.get("/recommendations/{recommendation_id}", tags=["recommendation"], summary="按 ID 获取推荐快照")
async def get_recommendation(
    request: Request,
    recommendation_id: str,
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
    engine: Any = Depends(deps.get_engine),
) -> dict[str, Any]:
    uid = await _actor_key(request, credentials)
    data = engine.get_recommendation(recommendation_id)
    if uid and str(data.get("user_key")) != uid:
        raise RecoNotFoundError(f"推荐记录不存在：{recommendation_id}", "RECO_RECOMMENDATION_NOT_FOUND")
    return ok(request, data)


# ============================================================================
# 商品库（仅当前已发布版本 + 审核通过）
# ============================================================================
@router.get("/products", tags=["products"], summary="商品列表（分页 + 基础筛选，仅审核通过商品）")
def list_products(
    request: Request,
    category: str | None = Query(default=None),
    brand_code: str | None = Query(default=None),
    efficacy: str | None = Query(default=None, description="功效标签，如 oil_control"),
    free_from: str | None = Query(default=None, description="无添加标签，如 fragrance"),
    min_price: float | None = Query(default=None, ge=0, description="最低价（元）"),
    max_price: float | None = Query(default=None, ge=0, description="最高价（元）"),
    keyword: str | None = Query(default=None, max_length=60),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    engine: Any = Depends(deps.get_engine),
) -> dict[str, Any]:
    current = engine.repo.get_current_version("product")
    if not current:
        return ok(request, {"items": [], "page": page, "page_size": page_size, "total": 0, "dataset": None, "demo_notice": None, "note": "商品数据库尚未发布任何版本"})
    products = engine.repo.load_products(current["id"], approved_only=True)
    if category:
        products = [p for p in products if p["category"] == category]
    if brand_code:
        products = [p for p in products if p["brand_code"] == brand_code]
    if efficacy:
        products = [p for p in products if efficacy in p["efficacy_tags"]]
    if free_from:
        products = [p for p in products if free_from in p["free_from"]]
    if min_price is not None:
        products = [p for p in products if p["price_cents"] >= round(min_price * 100)]
    if max_price is not None:
        products = [p for p in products if p["price_cents"] <= round(max_price * 100)]
    if keyword:
        kw = keyword.strip().lower()
        products = [p for p in products if kw in (p["name"] + p["brand"] + p["search_text"]).lower()]
    total = len(products)
    start = (page - 1) * page_size
    page_items = products[start : start + page_size]
    all_demo = bool(products) and all(p["is_demo"] for p in products)
    return ok(
        request,
        {
            "items": [public_product(p, include_ingredients=False) for p in page_items],
            "page": page,
            "page_size": page_size,
            "total": total,
            "has_more": start + page_size < total,
            "dataset": {"product_version_id": current["id"], "version_tag": current["version_tag"], "is_demo_dataset": all_demo},
            "demo_notice": DEMO_DATASET_BANNER if all_demo else None,
            "data_policy": {"approved_only": True, "source": "reco_products（当前已发布版本）", "demo_products_purchase_url": None},
        },
    )


@router.post("/products/compare", tags=["products"], summary="商品对比（2–4 款，可选按画像加权）")
async def compare_products(
    request: Request,
    payload: CompareRequest,
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
    engine: Any = Depends(deps.get_engine),
) -> dict[str, Any]:
    uid = await _actor_key(request, credentials, payload.user_key)
    if uid:
        payload = payload.model_copy(update={"user_key": uid})
    result = engine.compare(payload.product_ids, profile=payload.profile, user_key=payload.user_key)
    return ok(request, result)


@router.get("/products/{product_id}", tags=["products"], summary="商品详情（UUID 或 product_uid）")
def get_product(request: Request, product_id: str, engine: Any = Depends(deps.get_engine)) -> dict[str, Any]:
    current = engine.repo.get_current_version("product")
    if not current:
        raise RecoNotFoundError("商品数据库尚未发布任何版本", "RECO_PRODUCT_NOT_FOUND")
    product = None
    try:
        uuid.UUID(product_id)
        product = engine.repo.get_product(product_id, version_id=current["id"])
    except (ValueError, AttributeError, TypeError):
        product = None
    if product is None:
        product = engine.repo.get_product_by_uid(product_id, version_id=current["id"])
    if product is None or product.get("review_status") != "approved" or not product.get("is_active"):
        raise RecoNotFoundError(f"商品不存在或未在当前已发布版本中：{product_id}", "RECO_PRODUCT_NOT_FOUND")
    view = public_product(product)
    all_demo = bool(product["is_demo"])
    return ok(
        request,
        {
            "product": view,
            "dataset": {"product_version_id": current["id"], "version_tag": current["version_tag"], "is_demo_dataset": all_demo},
            "demo_notice": DEMO_DATASET_BANNER if all_demo else None,
        },
    )


# ============================================================================
# 用户反馈
# ============================================================================
@router.post("/feedback", status_code=status.HTTP_201_CREATED, tags=["feedback"], summary="记录用户反馈（喜欢/不适合/刺激/购买等）")
async def create_feedback(
    request: Request,
    payload: FeedbackCreate,
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
    engine: Any = Depends(deps.get_engine),
) -> dict[str, Any]:
    uid = await _actor_key(request, credentials, payload.user_key)
    if uid:
        payload = payload.model_copy(update={"user_key": uid})
    return ok(request, engine.record_feedback(payload))


@router.get("/feedback", tags=["feedback"], summary="查询用户反馈列表与统计")
async def list_feedback(
    request: Request,
    user_key: str | None = Query(default=None, max_length=80),
    limit: int = Query(default=50, ge=1, le=200),
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
    engine: Any = Depends(deps.get_engine),
) -> dict[str, Any]:
    uid = await _actor_key(request, credentials, user_key)
    effective = uid or user_key
    items = engine.list_feedback(user_key=effective, limit=limit)
    return ok(request, {"items": items, "total": len(items), "stats": engine.feedback_stats(user_key=effective)})


# ============================================================================
# 四大专业知识库检索
# ============================================================================
@router.get("/knowledge/bases", tags=["knowledge"], summary="四大专业知识库概览")
def knowledge_bases(request: Request, engine: Any = Depends(deps.get_engine)) -> dict[str, Any]:
    return ok(request, engine.knowledge_bases())


@router.get("/knowledge/search", tags=["knowledge"], summary="知识库混合检索（pgvector 向量 + 词法 RRF）")
def knowledge_search(
    request: Request,
    q: str = Query(min_length=2, max_length=200, description="检索问题/关键词"),
    kb_code: str | None = Query(default=None, description=f"限定知识库：{' / '.join(KB_CODES)}"),
    top_k: int = Query(default=6, ge=1, le=20),
    engine: Any = Depends(deps.get_engine),
) -> dict[str, Any]:
    return ok(request, engine.knowledge_search(q, kb_code=kb_code, top_k=top_k))


# ============================================================================
# 管理端：数据管道 / 审核 / 版本 / 索引（X-Admin-Token）
# ============================================================================
admin_router = APIRouter(
    prefix="/admin/recommendation",
    tags=["recommendation-admin"],
    dependencies=[Depends(deps.require_admin)],
    responses={401: {"description": "缺少或错误的 X-Admin-Token"}, 503: {"description": "RECO_ADMIN_TOKEN 未配置（fail-closed）"}},
)


@admin_router.post("/datasets/import", status_code=status.HTTP_201_CREATED, summary="导入数据集（清洗→分块→向量化→自动审核建议）")
def admin_import_dataset(
    request: Request,
    payload: ImportDatasetRequest,
    pipeline: Any = Depends(deps.get_pipeline),
) -> dict[str, Any]:
    settings = get_reco_settings()
    if payload.sources:
        sources: list[Any] = list(payload.sources)
    elif payload.dataset_type == "product":
        sources = [settings.demo_dataset_dir / "products.v1.jsonl"]
    else:
        sources = [settings.knowledge_dataset_dir]
    try:
        if payload.dataset_type == "product":
            result = pipeline.import_products(sources, payload.version_tag, actor="admin", notes=payload.notes)
        else:
            result = pipeline.import_knowledge(sources, payload.version_tag, actor="admin", notes=payload.notes)
    except RecoValidationError as exc:
        if exc.error_key == "RECO_SOURCE_NOT_FOUND":
            raise
        raise
    return ok(request, result)


@admin_router.get("/datasets", summary="数据集版本列表")
def admin_list_datasets(
    request: Request,
    dataset_type: str | None = Query(default=None, pattern="^(product|knowledge)$"),
    pipeline: Any = Depends(deps.get_pipeline),
) -> dict[str, Any]:
    versions = pipeline.list_versions(dataset_type)
    return ok(request, {"items": versions, "total": len(versions)})


@admin_router.get("/datasets/{version_id}", summary="数据集版本详情（统计/审核汇总/索引）")
def admin_get_dataset(request: Request, version_id: int, pipeline: Any = Depends(deps.get_pipeline)) -> dict[str, Any]:
    return ok(request, pipeline.version_detail(version_id))


@admin_router.get("/datasets/{version_id}/reviews", summary="审核队列（含自动检查问题与建议）")
def admin_review_queue(
    request: Request,
    version_id: int,
    decision: str | None = Query(default=None, pattern="^(pending|approved|rejected|needs_changes)$"),
    pipeline: Any = Depends(deps.get_pipeline),
) -> dict[str, Any]:
    return ok(request, pipeline.review_queue(version_id, decision))


@admin_router.post("/reviews/{record_id}/decision", summary="单条审核决策（approved / rejected / needs_changes）")
def admin_review_decide(
    request: Request,
    record_id: int,
    payload: ReviewDecisionRequest,
    pipeline: Any = Depends(deps.get_pipeline),
) -> dict[str, Any]:
    return ok(request, pipeline.decide(record_id, payload.decision, payload.reviewer, payload.note))


@admin_router.post("/datasets/{version_id}/reviews/apply-suggestions", summary="按自动审核建议批量确认（记录审核人）")
def admin_apply_suggestions(
    request: Request,
    version_id: int,
    payload: ApplySuggestionsRequest,
    pipeline: Any = Depends(deps.get_pipeline),
) -> dict[str, Any]:
    return ok(request, pipeline.apply_suggestions(version_id, payload.reviewer, payload.note))


@admin_router.post("/datasets/{version_id}/publish", summary="发布版本（全部已审核 + 索引重建在同一事务）")
def admin_publish(
    request: Request,
    version_id: int,
    payload: ActorRequest = ActorRequest(),
    pipeline: Any = Depends(deps.get_pipeline),
) -> dict[str, Any]:
    return ok(request, pipeline.publish(version_id, actor=payload.actor))


@admin_router.post("/datasets/{version_id}/rollback", summary="回滚到曾发布过的版本（不删除任何数据）")
def admin_rollback(
    request: Request,
    version_id: int,
    payload: ActorRequest = ActorRequest(),
    pipeline: Any = Depends(deps.get_pipeline),
) -> dict[str, Any]:
    version = pipeline.repo.get_version(version_id)
    if not version:
        raise RecoNotFoundError(f"数据集版本不存在：{version_id}", "RECO_DATASET_NOT_FOUND")
    return ok(request, pipeline.rollback(version["dataset_type"], version_id, actor=payload.actor))


@admin_router.post("/indexes/rebuild", summary="重建当前已发布版本的检索索引")
def admin_rebuild_indexes(
    request: Request,
    dataset_type: str = Query(pattern="^(product|knowledge)$"),
    actor: str = Query(default="admin", max_length=80),
    pipeline: Any = Depends(deps.get_pipeline),
) -> dict[str, Any]:
    current = pipeline.repo.get_current_version(dataset_type)
    if not current:
        raise RecoNotFoundError(f"{dataset_type} 尚无已发布版本", "RECO_DATASET_NOT_FOUND")
    result = pipeline.indexer.rebuild(dataset_type, current["id"], actor=actor)
    return ok(request, result)


@admin_router.get("/pipeline-runs", summary="数据管道运行记录")
def admin_pipeline_runs(
    request: Request,
    dataset_type: str | None = Query(default=None, pattern="^(product|knowledge)$"),
    limit: int = Query(default=20, ge=1, le=100),
    pipeline: Any = Depends(deps.get_pipeline),
) -> dict[str, Any]:
    runs = pipeline.list_runs(dataset_type=dataset_type, limit=limit)
    return ok(request, {"items": runs, "total": len(runs)})


router.include_router(admin_router)
