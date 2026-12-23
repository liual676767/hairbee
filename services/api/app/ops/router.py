"""FastAPI router for the phase-7 operations console (``/api/v1/ops``)."""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Body, Depends, HTTPException, Query, Request, status
from sqlalchemy import text

from ..api.deps import get_current_admin
from ..models.account import AdminUser
from .catalog import NAV_ORDER, RESOURCES
from .insights import InsightsService
from .service import OpsService

router = APIRouter(prefix="/ops", tags=["OPC 运营管理后台"])

_state: dict[str, Any] = {}


def configure(service: OpsService, insights: InsightsService) -> None:
    _state["service"] = service
    _state["insights"] = insights


def _svc() -> OpsService:
    if "service" not in _state:
        raise HTTPException(status_code=503, detail={"code": "OPS_NOT_READY", "message": "运营后台尚未初始化"})
    return _state["service"]


def _ins() -> InsightsService:
    if "insights" not in _state:
        raise HTTPException(status_code=503, detail={"code": "OPS_NOT_READY", "message": "运营助手尚未初始化"})
    return _state["insights"]


def _admin(admin: AdminUser) -> dict[str, Any]:
    role = getattr(admin, "role", None)
    perms = [p.code for p in getattr(role, "permissions", [])] if role else []
    return {
        "id": str(admin.id), "username": admin.username, "display_name": getattr(admin, "display_name", admin.username),
        "role_code": getattr(role, "code", ""), "permissions": perms,
    }


def _require(admin: AdminUser, *codes: str) -> dict[str, Any]:
    info = _admin(admin)
    if info["role_code"] == "super_admin":
        return info
    if not set(codes) & set(info["permissions"]):
        raise HTTPException(status_code=403, detail={"code": "OPS_FORBIDDEN", "message": f"缺少操作权限：{' / '.join(codes)}"})
    return info


def _can_view(info: dict[str, Any], resource: str) -> bool:
    if info["role_code"] == "super_admin":
        return True
    perms = set(info["permissions"])
    if resource in ("overview", "cost", "assistant", "monitor"):
        return "dashboard:view" in perms
    if resource in ("users", "analyses", "reports", "care", "feedback"):
        return bool({"users:view", "users:manage"} & perms)
    if resource in ("products", "brands", "ingredients", "partners"):
        return bool({"products:view", "products:manage", "commerce:manage"} & perms)
    if resource == "knowledge":
        return bool({"knowledge:view", "knowledge:manage"} & perms)
    if resource == "agents":
        return "agents:manage" in perms
    if resource in ("models", "settings"):
        return "settings:manage" in perms
    if resource == "reco":
        return bool({"recommendation:manage", "settings:manage"} & perms)
    if resource == "questionnaires":
        return bool({"content:manage", "agents:manage"} & perms)
    if resource in ("points", "memberships", "coupons"):
        return "membership:manage" in perms
    if resource == "content":
        return "content:manage" in perms
    if resource == "audit":
        return "audit:view" in perms
    return False


def _can_operate(info: dict[str, Any], resource: str, action: str) -> bool:
    """Server-side capability projection shared by navigation and catalog.

    The UI uses these flags to hide actions it cannot perform; ``OpsService``
    still enforces every write.  ``action`` is create / edit / delete / adjust.
    """
    cfg = RESOURCES.get(resource)
    if not cfg or not _can_view(info, resource):
        return False
    if cfg.get("readonly"):
        return False
    if action == "create" and cfg.get("create") is False:
        return False
    if action == "delete" and cfg.get("delete") is False:
        return False
    if action == "adjust":
        if resource != "points":
            return False
    elif action == "edit" and resource == "points":
        # Points are adjusted atomically through their dedicated endpoint.
        return False
    if action not in ("create", "edit", "delete", "adjust"):
        return False
    needed = cfg.get("delete_perm") if action == "delete" and cfg.get("delete_perm") else cfg.get("write_perm")
    if info["role_code"] == "super_admin":
        return True
    return bool(set(needed or []) & set(info.get("permissions") or []))


def _capabilities(info: dict[str, Any], resource: str) -> dict[str, bool]:
    return {
        "can_create": _can_operate(info, resource, "create"),
        "can_edit": _can_operate(info, resource, "edit"),
        "can_delete": _can_operate(info, resource, "delete"),
        "can_adjust": _can_operate(info, resource, "adjust"),
    }


def _request_id(request: Request) -> str | None:
    return request.headers.get("x-request-id") or None


def _nav_for(info: dict[str, Any]) -> list[dict[str, Any]]:
    labels = {
        "overview": ("运营数据总览", "01"), "users": ("用户管理", "02"), "analyses": ("发质检测管理", "03"),
        "reports": ("发质报告管理", "04"), "products": ("商品管理", "05"), "brands": ("商品品牌管理", "06"),
        "ingredients": ("成分数据库管理", "07"), "knowledge": ("四大专业知识库管理", "08"), "agents": ("智能体管理", "09"),
        "models": ("AI 模型配置", "10"), "reco": ("推荐算法配置", "11"), "questionnaires": ("问卷管理", "12"),
        "care": ("养护计划管理", "13"), "points": ("蜜豆积分管理", "14"), "memberships": ("会员管理", "15"),
        "coupons": ("优惠券管理", "16"), "partners": ("商业合作管理", "17"), "content": ("内容运营管理", "18"),
        "feedback": ("用户反馈管理", "19"), "settings": ("系统设置", "20"), "audit": ("操作审计", "21"),
        "cost": ("AI 成本管理", "22"), "assistant": ("小蜜运营助手", "OPC"), "monitor": ("智能体实时监控", "LIVE"),
    }
    return [
        {"key": key, "label": labels[key][0], "index": labels[key][1],
         "editable": (any(_can_operate(info, key, op) for op in ("create", "edit", "delete", "adjust")) if key in RESOURCES else key == "assistant")}
        for key in NAV_ORDER if _can_view(info, key)
    ]


def _view(resource: str, admin: AdminUser) -> dict[str, Any]:
    info = _admin(admin)
    if not _can_view(info, resource):
        raise HTTPException(status_code=403, detail={"code": "OPS_FORBIDDEN", "message": "当前角色无权查看该模块"})
    return info


# --------------------------------------------------------------- static routes
@router.get("/nav")
def ops_nav(admin: AdminUser = Depends(get_current_admin)) -> dict[str, Any]:
    info = _admin(admin)
    return {"admin": {"username": info["username"], "display_name": info["display_name"], "role_code": info["role_code"], "permissions": info["permissions"]}, "nav": _nav_for(info)}


@router.get("/catalog")
def ops_catalog(admin: AdminUser = Depends(get_current_admin)) -> dict[str, Any]:
    info = _admin(admin)
    return {
        "resources": {
            key: {
                "label": cfg["label"], "description": cfg.get("description", ""), "fields": cfg["fields"],
                "search": cfg.get("search", []), "filters": cfg.get("filters", []), "default_sort": cfg.get("default_sort"),
                "readonly": bool(cfg.get("readonly")), "create": cfg.get("create", not cfg.get("readonly", False)),
                "delete": cfg.get("delete", not cfg.get("readonly", False)),
                "single": bool(cfg.get("single")), "custom_write": bool(cfg.get("custom_write")),
                **_capabilities(info, key),
            }
            for key, cfg in RESOURCES.items() if _can_view(info, key)
        },
        "nav": _nav_for(info),
    }


@router.get("/overview")
def ops_overview(admin: AdminUser = Depends(get_current_admin)) -> dict[str, Any]:
    _view("overview", admin)
    return _ins().overview()


@router.get("/cost")
def ops_cost(admin: AdminUser = Depends(get_current_admin)) -> dict[str, Any]:
    _view("cost", admin)
    return _ins().cost()


@router.get("/assistant")
def ops_assistant(admin: AdminUser = Depends(get_current_admin)) -> dict[str, Any]:
    _view("assistant", admin)
    return _ins().assistant_overview()


@router.post("/assistant/generate")
def ops_assistant_generate(request: Request, payload: dict[str, Any] = Body(...), admin: AdminUser = Depends(get_current_admin)) -> dict[str, Any]:
    info = _view("assistant", admin)
    kind = str(payload.get("kind") or "weekly")
    if kind not in ("daily", "weekly", "marketing", "feedback_analysis"):
        raise HTTPException(status_code=400, detail={"code": "OPS_VALIDATION", "message": "不支持的生成类型"})
    if info["role_code"] != "super_admin" and not ({"content:manage", "settings:manage", "agents:manage"} & set(info["permissions"])):
        raise HTTPException(status_code=403, detail={"code": "OPS_FORBIDDEN", "message": "当前角色无权让运营助手生成草稿"})
    try:
        return _ins().generate(kind, info["id"], _request_id(request))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail={"code": "OPS_VALIDATION", "message": str(exc)}) from exc


@router.get("/monitor")
def ops_monitor(admin: AdminUser = Depends(get_current_admin)) -> dict[str, Any]:
    _view("monitor", admin)
    return _ins().monitor()


@router.get("/monitor/tasks/{analysis_id}")
def ops_monitor_task(analysis_id: str, admin: AdminUser = Depends(get_current_admin)) -> dict[str, Any]:
    _view("monitor", admin)
    try:
        return _ins().task_trace(analysis_id)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail={"code": "OPS_NOT_FOUND", "message": "分析任务不存在"}) from exc


@router.get("/points/{user_id}/ledger")
def ops_point_ledger(user_id: str, page: int = Query(1, ge=1), page_size: int = Query(20, ge=1, le=100), admin: AdminUser = Depends(get_current_admin)) -> dict[str, Any]:
    _view("points", admin)
    out = _svc().point_ledger(user_id, limit=page_size, offset=(page - 1) * page_size)
    return {**out, "page": page, "page_size": page_size}


# --------------------------------------------------------- explicit write actions
@router.post("/knowledge/{rid}/revectorize")
def ops_knowledge_revectorize(rid: int, request: Request, admin: AdminUser = Depends(get_current_admin)) -> dict[str, Any]:
    _view("knowledge", admin)
    info = _require(admin, "knowledge:manage")
    try:
        return _svc().revectorize_knowledge_document(rid, info, _request_id(request))
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=502, detail={"code": "OPS_VECTORIZE_FAILED", "message": f"重新向量化失败：{exc}"}) from exc


@router.post("/questionnaires/{rid}/publish")
def ops_questionnaire_publish(rid: int, request: Request, admin: AdminUser = Depends(get_current_admin)) -> dict[str, Any]:
    info = _view("questionnaires", admin)
    return _svc().publish_questionnaire(rid, info, _request_id(request))


@router.post("/questionnaires/{rid}/clone", status_code=status.HTTP_201_CREATED)
def ops_questionnaire_clone(rid: int, request: Request, admin: AdminUser = Depends(get_current_admin)) -> dict[str, Any]:
    info = _view("questionnaires", admin)
    return _svc().clone_questionnaire(rid, info, _request_id(request))


@router.post("/points/{rid}/adjust")
def ops_points_adjust(rid: str, request: Request, payload: dict[str, Any] = Body(...), admin: AdminUser = Depends(get_current_admin)) -> dict[str, Any]:
    info = _view("points", admin)
    return _svc().adjust_points(rid, payload, info, _request_id(request))


@router.post("/content/{rid}/review")
def ops_content_review(rid: str, request: Request, payload: dict[str, Any] = Body(...), admin: AdminUser = Depends(get_current_admin)) -> dict[str, Any]:
    info = _view("content", admin)
    return _svc().review_content(rid, str(payload.get("action") or ""), payload, info, _request_id(request))


# ------------------------------------------------------------ resource CRUD
def _check_resource(resource: str) -> None:
    if resource not in RESOURCES:
        raise HTTPException(status_code=404, detail={"code": "OPS_NOT_FOUND", "message": "运营模块不存在"})


@router.get("/{resource}")
def ops_list(
    resource: str, request: Request, page: int = Query(1, ge=1), page_size: int = Query(20, ge=1, le=100),
    q: str | None = None, sort: str | None = None, admin: AdminUser = Depends(get_current_admin),
) -> dict[str, Any]:
    _check_resource(resource)
    _view(resource, admin)
    filters: dict[str, Any] = {}
    for key in request.query_params.keys():
        if key not in ("page", "page_size", "q", "sort"):
            filters[key] = request.query_params[key]
    return _svc().list(resource, page=page, page_size=page_size, q=q or "", sort=sort or "", filters=filters)


@router.get("/{resource}/{rid}")
def ops_get(resource: str, rid: str, admin: AdminUser = Depends(get_current_admin)) -> dict[str, Any]:
    _check_resource(resource)
    _view(resource, admin)
    return _svc().get(resource, rid)


@router.post("/{resource}", status_code=status.HTTP_201_CREATED)
def ops_create(resource: str, request: Request, payload: dict[str, Any] = Body(...), admin: AdminUser = Depends(get_current_admin)) -> dict[str, Any]:
    _check_resource(resource)
    _view(resource, admin)
    return _svc().create(resource, payload, _admin(admin), _request_id(request))


@router.put("/{resource}/{rid}")
def ops_update(resource: str, rid: str, request: Request, payload: dict[str, Any] = Body(...), admin: AdminUser = Depends(get_current_admin)) -> dict[str, Any]:
    _check_resource(resource)
    _view(resource, admin)
    return _svc().update(resource, rid, payload, _admin(admin), _request_id(request))


@router.delete("/{resource}/{rid}")
def ops_delete(resource: str, rid: str, request: Request, admin: AdminUser = Depends(get_current_admin)) -> dict[str, Any]:
    _check_resource(resource)
    _view(resource, admin)
    return _svc().delete(resource, rid, _admin(admin), _request_id(request))
