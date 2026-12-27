"""第十一阶段：统一入口下 AI 分析接口的访问控制（纵深防御）。

背景
----
第三阶段 ``/api/v1/analyses/*`` 原本按匿名会话设计（UUID 不可枚举）。
统一入口把 ``api.router`` 原样挂载后，这条匿名通道成为旁路：
任何知道或枚举到 analysis_id 的人都能读取照片、报告与调用日志。

策略
----
- 仅当统一入口在 ``app.state.ai_require_auth = True`` 时启用（单模块 AI 模式保持匿名语义不变，
  其契约由第三阶段测试锁定）；
- 公开端点：``/api/v1/health``、``/api/v1/ai/status``；
- 受保护端点：``/api/v1/analyses*``、``/api/v1/reports/*``、``/api/v1/ai/calls``、``/api/v1/ai/stats``：
  必须携带第一阶段用户 access token（Bearer），且资源归属当前用户
  （``integration_analysis_links``）；不归属或不存在统一返回 404，避免泄露资源是否存在；
- 其它路由（第十阶段管理/推荐路由、用户中心等）不在本守卫范围，保持各自既有鉴权；
- 归属查询失败一律拒绝（fail-closed）。
"""

from __future__ import annotations

import logging
from app.ai.production_policy import production
from typing import Any

from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from starlette.concurrency import run_in_threadpool

from app.errors import NotFoundError, ServiceError

logger = logging.getLogger("hairbee.integration.ai_access")

_bearer = HTTPBearer(auto_error=False)

_PUBLIC_PATHS = {"/api/v1/health", "/api/v1/ai/status"}
_PROTECTED_PREFIXES = ("/api/v1/analyses", "/api/v1/reports")
_PROTECTED_EXACT = {"/api/v1/ai/calls", "/api/v1/ai/stats"}


def _is_protected(path: str) -> bool:
    return path in _PROTECTED_EXACT or path.startswith(_PROTECTED_PREFIXES)


def link_analysis(analysis_id: str, user_id: str) -> None:
    """在统一入口下把新建的分析任务绑定到当前登录用户。"""
    from app.integration.analysis_router import _link

    _link(analysis_id, user_id)


def _owned_or_404(analysis_id: str, user_id: str) -> None:
    from app.integration.analysis_router import _owned

    try:
        _owned(analysis_id, user_id)
    except NotFoundError:
        raise
    except Exception as exc:  # noqa: BLE001 - 归属查询异常时 fail-closed
        logger.warning("分析任务归属校验失败 analysis_id=%s err=%s", analysis_id, exc)
        raise NotFoundError("分析任务不存在或无权访问") from exc


def sensitive_consent_revoked(user_id: str) -> bool:
    """用户是否明确撤回了「敏感个人信息处理授权」。

    第十一阶段：撤回后不再处理其照片（拦截上传/发起分析）。对从未显式开通过该
    可选授权的历史账号仅开发环境兼容，生产必须明确授权且可核验。
    """
    from sqlalchemy import text

    try:
        from app.integration.analysis_router import _engine

        with _engine().connect() as conn:
            row = conn.execute(
                text(
                    "SELECT granted, version FROM uc_privacy_consents "
                    "WHERE user_id = :u AND consent_type = 'sensitive_personal_info'"
                ),
                {"u": user_id},
            ).fetchone()
    except Exception as exc:  # noqa: BLE001
        logger.warning("敏感授权状态查询失败 %s", type(exc).__name__)
        return production()
    from app.user_center.privacy_service import CONSENT_MAP
    if row is None:
        return production()
    return not bool(row[0]) or (production() and row[1] != CONSENT_MAP["sensitive_personal_info"]["version"])


def assert_sensitive_consent(user_id: str) -> None:
    if sensitive_consent_revoked(user_id):
        raise ServiceError(
            "SENSITIVE_CONSENT_REVOKED",
            "请先在个人中心确认敏感个人信息处理授权",
            403,
        )


def _analysis_id_of_report(request: Request, report_id: str) -> str | None:
    runtime = getattr(request.app.state, "runtime", None)
    if runtime is None:
        return None
    from sqlalchemy import select

    from app.models import Report

    try:
        with runtime.db.session() as session:
            row = session.execute(select(Report.analysis_id).where(Report.id == report_id)).first()
            return str(row[0]) if row and row[0] else None
    except Exception as exc:  # noqa: BLE001 - fail-closed
        logger.warning("报告归属查询失败 report_id=%s err=%s", report_id, exc)
        return None


async def unified_ai_guard(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
) -> None:
    """统一入口下的路由器级依赖：认证 + 资源归属校验。"""
    if not getattr(request.app.state, "ai_require_auth", False):
        return
    path = request.url.path.rstrip("/") or "/"
    if path in _PUBLIC_PATHS or not _is_protected(path):
        return

    if credentials is None or credentials.scheme.lower() != "bearer" or not credentials.credentials.strip():
        raise ServiceError("AUTH_REQUIRED", "请先登录后再操作", 401, {"www_authenticate": "Bearer"})

    from app.core.exceptions import ForbiddenError, UnauthorizedError
    from app.integration.auth_bridge import resolve_foundation_user

    try:
        identity: dict[str, Any] = await run_in_threadpool(resolve_foundation_user, credentials.credentials.strip())
    except UnauthorizedError as exc:
        code = "TOKEN_EXPIRED" if getattr(exc, "code", None) == 40101 else "TOKEN_INVALID"
        raise ServiceError(code, getattr(exc, "message", "登录凭证无效"), 401) from exc
    except ForbiddenError as exc:
        raise ServiceError("ACCOUNT_DISABLED", getattr(exc, "message", "账号已被停用或注销"), 403) from exc
    except ServiceError:
        raise
    except Exception as exc:  # noqa: BLE001 - 无法验证的凭证一律拒绝
        logger.warning("AI 接口凭证校验失败 err=%s", exc)
        raise ServiceError("TOKEN_INVALID", "登录凭证无效", 401) from exc

    user_id = str(identity["id"])
    request.state.ai_identity = identity

    # 第十一阶段：撤回敏感个人信息授权后停止处理其照片（写操作一律拒绝；读取既有结果不受影响）
    if request.method in ("POST", "PUT", "PATCH") and path.startswith("/api/v1/analyses"):
        await run_in_threadpool(assert_sensitive_consent, user_id)

    # 归属校验
    analysis_id = request.path_params.get("analysis_id")
    if not analysis_id and path.startswith("/api/v1/reports/"):
        report_id = request.path_params.get("report_id")
        if not report_id:
            raise NotFoundError("报告不存在或无权访问")
        analysis_id = await run_in_threadpool(_analysis_id_of_report, request, str(report_id))
        if not analysis_id:
            raise NotFoundError("报告不存在或无权访问")
    if not analysis_id and path in _PROTECTED_EXACT:
        analysis_id = request.query_params.get("analysis_id")
        if not analysis_id:
            raise ServiceError("ANALYSIS_REQUIRED", "请指定本人分析任务", 403)
    if analysis_id:
        await run_in_threadpool(_owned_or_404, str(analysis_id), user_id)


__all__ = ["link_analysis", "unified_ai_guard", "_is_protected", "sensitive_consent_revoked", "assert_sensitive_consent"]
