"""第六阶段集成：统一错误信封。

冲突 C-06：五个阶段各自定义了错误信封
------------------------------------------------
- 第一阶段 / 第四阶段：``{"code": <int>, "message", "data", "request_id"[, "detail"]}``
- 第三阶段：``{"error": {"code": <str>, "message", "details", "request_id"}}``
- 第五阶段：``{"error": {"code": <str>, "message", "details"}}``（无 request_id）

统一策略（只做加法，不破坏任何既有前端与测试）
------------------------------------------------
统一入口的**所有**错误响应都同时携带两套字段：

```json
{
  "code": 40400,                      // 第一/四阶段数值码
  "message": "资源不存在",
  "data": null,
  "request_id": "…",
  "detail": { … },                    // 第四阶段 detail / 第一阶段 detail
  "error": {                          // 第三/五阶段字符串码
    "code": "NOT_FOUND",
    "message": "资源不存在",
    "details": { … },
    "request_id": "…"
  }
}
```

因此：
- 旧的第一/四阶段前端继续读 ``code``/``message``/``data``；
- 旧的第三/五阶段前端继续读 ``error.code``/``error.message``；
- 第六阶段新前端只需读一套。

**成功响应不做统一包装**：各阶段成功体结构差异是业务契约的一部分
（第三阶段直接返回 AnalysisSnapshot，第五阶段返回 ``{message, ...}``，
第一/四阶段返回 ``{code,message,data,request_id}``），强行包一层会破坏已验证功能，
因此在 ``docs/UNIFIED_API.md`` 中以「按模块保留」的方式明确记录。
"""

from __future__ import annotations

import logging
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

logger = logging.getLogger("hairbee.integration.envelope")

# 第一阶段数值码 -> 第三/五阶段风格字符串码
FOUNDATION_CODE_MAP: dict[int, str] = {
    40100: "AUTH_REQUIRED",
    40101: "TOKEN_EXPIRED",
    40102: "TOKEN_INVALID",
    40300: "FORBIDDEN",
    40310: "DEMO_ONLY",
    40320: "ACCOUNT_DISABLED",
    40400: "NOT_FOUND",
    40900: "CONFLICT",
    42200: "VALIDATION_ERROR",
    42900: "RATE_LIMITED",
    50000: "INTERNAL_ERROR",
    50300: "SERVICE_UNAVAILABLE",
    50310: "PROVIDER_NOT_CONFIGURED",
}


def _request_id(request: Request) -> str | None:
    rid = getattr(request.state, "request_id", None)
    if rid:
        return rid
    try:
        from app.core.response import get_request_id

        return get_request_id()
    except Exception:  # pragma: no cover - 第一阶段模块未启用时
        return None


def merged_error(
    *,
    status_code: int,
    numeric_code: int,
    message: str,
    request_id: str | None,
    error_code: str,
    detail: Any = None,
    error_details: dict[str, Any] | None = None,
    headers: dict[str, str] | None = None,
) -> JSONResponse:
    payload: dict[str, Any] = {
        "code": numeric_code,
        "message": message,
        "data": None,
        "request_id": request_id,
        "error": {
            "code": error_code,
            "message": message,
            "details": error_details or {},
            "request_id": request_id,
        },
    }
    if detail is not None:
        payload["detail"] = detail
    return JSONResponse(status_code=status_code, content=payload, headers=headers or None)


def register_exception_handlers(app: FastAPI) -> None:
    """在统一入口注册一套覆盖五个阶段的异常处理器。"""

    # ---------------- 第一阶段 AppError ----------------
    try:
        from app.core.exceptions import AppError
    except Exception:  # pragma: no cover
        AppError = None  # type: ignore[assignment]

    if AppError is not None:

        @app.exception_handler(AppError)
        async def _handle_app_error(request: Request, exc: AppError) -> JSONResponse:  # type: ignore[valid-type]
            return merged_error(
                status_code=exc.status_code,
                numeric_code=exc.code,
                message=exc.message,
                request_id=_request_id(request),
                error_code=FOUNDATION_CODE_MAP.get(exc.code, f"HB_{exc.code}"),
                detail=exc.detail,
                error_details={"detail": exc.detail} if exc.detail is not None else {},
                headers=exc.headers or None,
            )

    # ---------------- 第三阶段 ServiceError ----------------
    try:
        from app.errors import ServiceError
    except Exception:  # pragma: no cover
        ServiceError = None  # type: ignore[assignment]

    if ServiceError is not None:

        @app.exception_handler(ServiceError)
        async def _handle_service_error(request: Request, exc: ServiceError) -> JSONResponse:  # type: ignore[valid-type]
            return merged_error(
                status_code=exc.status_code,
                numeric_code=exc.status_code * 100,
                message=exc.message,
                request_id=_request_id(request),
                error_code=exc.code,
                error_details=exc.details,
            )

    # ---------------- 第五阶段 UCError ----------------
    try:
        from app.user_center.errors import UCError
    except Exception:  # pragma: no cover
        UCError = None  # type: ignore[assignment]

    if UCError is not None:

        @app.exception_handler(UCError)
        async def _handle_uc_error(request: Request, exc: UCError) -> JSONResponse:  # type: ignore[valid-type]
            headers = {"WWW-Authenticate": "Bearer"} if exc.status_code == 401 else None
            return merged_error(
                status_code=exc.status_code,
                numeric_code=exc.status_code * 100,
                message=exc.message,
                request_id=_request_id(request),
                error_code=exc.code,
                error_details=exc.details,
                headers=headers,
            )

    # ---------------- 第四阶段 RecoError ----------------
    try:
        from app.recommendation.errors import RecoError
    except Exception:  # pragma: no cover
        RecoError = None  # type: ignore[assignment]

    if RecoError is not None:

        @app.exception_handler(RecoError)
        async def _handle_reco_error(request: Request, exc: RecoError) -> JSONResponse:  # type: ignore[valid-type]
            payload = exc.to_payload(_request_id(request))
            body = dict(payload)
            body["error"] = {
                "code": exc.error_key,
                "message": exc.message,
                "details": exc.detail,
                "request_id": payload.get("request_id"),
            }
            return JSONResponse(status_code=exc.status_code, content=body)

    # ---------------- 参数校验 ----------------
    @app.exception_handler(RequestValidationError)
    async def _handle_validation(request: Request, exc: RequestValidationError) -> JSONResponse:
        issues: list[dict[str, Any]] = []
        for err in exc.errors()[:20]:
            issues.append(
                {
                    "field": ".".join(str(p) for p in err.get("loc", []) if p not in ("body",)),
                    "message": str(err.get("msg", "参数不合法")).replace("Value error, ", ""),
                    "type": err.get("type", "value_error"),
                }
            )
        first = issues[0]["message"] if issues else "请求参数校验失败"
        return merged_error(
            status_code=422,
            numeric_code=42200,
            message=f"请求参数不合法：{first}",
            request_id=_request_id(request),
            error_code="VALIDATION_ERROR",
            detail=issues,
            error_details={"issues": issues},
        )

    # ---------------- HTTP 异常 ----------------
    # 404/405 文案沿用第一阶段既有映射（tests/foundation/test_health.py 已锁定），
    # 其余状态码回落到 Starlette 的 detail。
    HTTP_MESSAGES = {404: "接口不存在", 405: "请求方法不被支持"}

    @app.exception_handler(StarletteHTTPException)
    async def _handle_http(request: Request, exc: StarletteHTTPException) -> JSONResponse:
        raw_detail = exc.detail
        message = HTTP_MESSAGES.get(exc.status_code, raw_detail if isinstance(raw_detail, str) else "请求失败")
        numeric = 40400 if exc.status_code == 404 else exc.status_code * 100
        return merged_error(
            status_code=exc.status_code,
            numeric_code=numeric,
            message=message,
            request_id=_request_id(request),
            error_code=f"HTTP_{exc.status_code}",
            headers=getattr(exc, "headers", None),
        )

    # ---------------- 兜底 ----------------
    @app.exception_handler(Exception)
    async def _handle_unexpected(request: Request, exc: Exception) -> JSONResponse:
        logger.exception("未处理异常 request_id=%s", _request_id(request))
        return merged_error(
            status_code=500,
            numeric_code=50000,
            message="服务器开小差了，请稍后重试",
            request_id=_request_id(request),
            error_code="INTERNAL_ERROR",
        )
