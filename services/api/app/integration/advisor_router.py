"""AI 顾问对话端点（冻结契约 §2.2-1）。

接口
----
- ``GET  /api/v1/advisor/messages``  读取最近会话（最多 20 条）+ 默认追问建议；匿名可用。
- ``POST /api/v1/advisor/messages``  body ``{"text": str}``（可选 ``available_products`` 白名单）；
  空文本 400、限流 429、成功 ``{"reply": ChatMessage}``。

核心决策（与冻结契约、任务书对齐）
----------------------------------
1. **可选 Bearer**：携带合法第一阶段 access token 时以 ``user_id`` 作为会话键（TTL 24h）；
   匿名时用 ``X-Advisor-Session``（前端生成的 uuid）或客户端 IP 作为会话键（TTL 30min）。
   凭证无效时**不报 401**，按匿名继续（契约要求匿名可用，避免 token 过期后连匿名咨询都不可用）。
2. **限流 10/min/IP**：仅 POST 生效，Redis 固定窗口，键 ``{prefix}:rl:advisor:{ip}``
   （与 ``app/core/rate_limit.py`` 的 ``hairbee:rl:{scope}:{ip}`` 约定一致，scope=advisor）。
   Redis 不可用时按项目既有策略**降级放行**并记日志，不因限流组件故障阻断对话。
3. **双形态错误信封**：空文本 / 限流使用 ``app.integration.envelope.merged_error`` 直接生成
   ``{code, message, data, request_id, error{code,message,details,request_id}}``，
   数值码沿用冻结表（42200 VALIDATION_ERROR / 42900 RATE_LIMITED），在统一入口与单模块入口下一致。
4. **真实模型优先，失败降级**：网关取 ``app.state.runtime.gateway``（第三阶段装配）。未配置文本模型 /
   调用失败 / 输出不合法 / 单会话每日配额（``ADVISOR_MODEL_DAILY_QUOTA``）超限 → ``app.ai.advisor_rules``
   规则回复，带 ``disclaimer: true`` 并在正文注明本次未调用在线大模型（绝不伪造模型输出）。
5. **不建新表**：历史存 Redis JSON 列表（最近 20 条），不查商品库、不写业务表；
   真实调用的模型日志由 AIGateway 落 ``ai_calls``（``agent=AdvisorAgent``、``step=advisor_reply``，
   无 analysis_id）。
6. **消息增补字段**：除契约字段外，每条消息附带 ``id`` / ``createdAt``——Web 端 ``ChatMessage``
   类型要求两者必填，服务端补齐后前端无需自行合成；对只读契约字段的调用方是无害附加信息。
7. 主控挂载：在统一入口 ``app/main.py`` 中 ``from app.integration.advisor_router import register``
   然后 ``register(app)`` 即可（本文件不改 main.py；``register`` 会自动把路由插到 SPA catch-all 之前）。
"""

from __future__ import annotations

import asyncio
import json
import logging
import re
import uuid
from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, Depends, Request, HTTPException
from app.ai.production_policy import production
from fastapi.responses import JSONResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, ConfigDict, Field
from starlette.concurrency import run_in_threadpool

from app.ai.advisor import MAX_TEXT_LENGTH, build_reply, gateway_ready
from app.ai.advisor_rules import ADVISOR_SUGGESTIONS
from app.integration.envelope import merged_error

logger = logging.getLogger("hairbee.integration.advisor")

ADVISOR_RATE_LIMIT_PER_MINUTE = 10
# 单个会话 24 小时内最多调用真实模型的次数（超出后规则降级，避免单会话打爆费用）
ADVISOR_MODEL_DAILY_QUOTA = 200
DAY_SECONDS = 24 * 60 * 60
ANON_HISTORY_TTL_SECONDS = 30 * 60
USER_HISTORY_TTL_SECONDS = DAY_SECONDS
MAX_HISTORY_MESSAGES = 20
_SESSION_RE = re.compile(r"^[A-Za-z0-9_-]{8,64}$")

router = APIRouter(prefix="/api/v1/advisor", tags=["AI 顾问"])
_bearer = HTTPBearer(auto_error=False)


# --------------------------------------------------------------------------- schemas
class AdvisorMessageIn(BaseModel):
    """POST 请求体。

    ``text`` 声明为可空：契约要求空文本返回 **400**（而不是参数校验的 422），
    因此在处理器里显式校验。``available_products`` 是契约的**可选增量字段**
    （冻结契约 §2.2-1 只定义 text；任务书要求商品白名单由调用方传入，默认空）。
    未知字段按 ``extra="ignore"`` 容忍：前端/小程序可能附带自己的上下文键（如 sessionId），
    契约语义仍以 ``text`` 为准，不因为多余键把整轮对话打成 422。
    """

    model_config = ConfigDict(extra="ignore")

    text: str | None = Field(default=None, description="用户消息文本")
    available_products: list[dict[str, Any]] = Field(
        default_factory=list,
        max_length=12,
        description="可选：允许模型引用的商品白名单（模型只能引用其中的 id）",
    )


# --------------------------------------------------------------------------- helpers
def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _client_ip(request: Request) -> str:
    """限流用客户端 IP：复用第一阶段的 ``client_ip``（尊重 TRUSTED_PROXY_HOPS 配置）。"""
    try:
        from app.core.rate_limit import client_ip as foundation_client_ip

        return foundation_client_ip(request)
    except Exception:  # pragma: no cover - 第一阶段配置不可导入时回落到对端地址
        return request.client.host if request.client else "unknown"


def _session_id(request: Request) -> str | None:
    raw = (request.headers.get("x-advisor-session") or "").strip()
    if raw and _SESSION_RE.match(raw):
        return raw
    if raw:
        logger.info("忽略不合法的 X-Advisor-Session 头（长度或字符集不符合要求）")
    return None


def session_key(user_id: str | None, session_id: str | None, ip: str) -> tuple[str, int]:
    """返回 (Redis 相对键, TTL 秒)。登录用户优先，其次前端会话 id，最后按 IP。"""
    if user_id:
        return f"advisor:user:{user_id}", USER_HISTORY_TTL_SECONDS
    if session_id:
        return f"advisor:anon:{session_id}", ANON_HISTORY_TTL_SECONDS
    return f"advisor:anon:ip:{ip}", ANON_HISTORY_TTL_SECONDS


def _error_response(
    request: Request,
    *,
    status_code: int,
    numeric_code: int,
    error_code: str,
    message: str,
    details: dict[str, Any] | None = None,
    headers: dict[str, str] | None = None,
) -> JSONResponse:
    """按冻结错误表生成双形态信封（统一入口与单模块入口一致）。"""
    request_id = getattr(request.state, "request_id", None)
    if not request_id:
        try:
            from app.core.response import get_request_id

            request_id = get_request_id()
        except Exception:  # pragma: no cover - 第一阶段未启用时
            request_id = None
    return merged_error(
        status_code=status_code,
        numeric_code=numeric_code,
        message=message,
        request_id=request_id,
        error_code=error_code,
        error_details=details or {},
        headers=headers,
    )


class _RedisBridge:
    """基于第三阶段 ``CacheService``（同步 redis 客户端）的薄封装。

    所有阻塞调用都放到线程池（1.5s 有界），避免占用事件循环；Redis 故障一律降级。
    """

    def __init__(self, client: Any, prefix: str):
        self.client = client
        self.prefix = (prefix or "hairbee").rstrip(":")

    def _key(self, relative: str) -> str:
        return f"{self.prefix}:{relative.lstrip(':')}"

    def _incr_window_sync(self, key: str, window: int) -> tuple[int, int]:
        current = int(self.client.incr(key))
        if current == 1:
            self.client.expire(key, window)
        ttl = int(self.client.ttl(key) or 0)
        return current, ttl

    async def hit(self, relative: str, limit: int, window: int) -> tuple[bool, int]:
        """固定窗口计数；返回 (是否超限, retry_after 秒)。"""
        try:
            current, ttl = await asyncio.wait_for(
                run_in_threadpool(self._incr_window_sync, self._key(relative), window),
                timeout=1.5,
            )
        except Exception as exc:  # noqa: BLE001 - 限流组件不可用时放行
            if production():
                raise HTTPException(503, "顾问会话服务不可用") from None
            logger.warning("顾问限流组件不可用，本次请求放行：%s", exc)
            return False, 0
        if current > limit:
            return True, max(ttl, 1)
        return False, 0

    def _get_sync(self, key: str) -> list[dict[str, Any]]:
        raw = self.client.get(key)
        if not raw:
            return []
        try:
            data = json.loads(raw)
        except json.JSONDecodeError:
            return []
        return [item for item in data if isinstance(item, dict)] if isinstance(data, list) else []

    async def get_history(self, relative: str) -> list[dict[str, Any]]:
        try:
            return await asyncio.wait_for(run_in_threadpool(self._get_sync, self._key(relative)), timeout=1.5)
        except Exception as exc:  # noqa: BLE001 - 历史读失败不影响本轮对话
            if production():
                raise HTTPException(503, "顾问会话服务不可用") from None
            logger.warning("顾问会话历史读取失败 key=%s err=%s", relative, exc)
            return []

    def _set_sync(self, key: str, items: list[dict[str, Any]], ttl: int) -> None:
        self.client.set(key, json.dumps(items, ensure_ascii=False), ex=ttl)

    def _count_sync(self, key: str, ttl: int) -> int:
        current = int(self.client.incr(key))
        if current == 1:
            self.client.expire(key, ttl)
        return current

    async def append_history(self, relative: str, items: list[dict[str, Any]], ttl: int) -> None:
        try:
            history = await self.get_history(relative)
            history.extend(items)
            await asyncio.wait_for(
                run_in_threadpool(self._set_sync, self._key(relative), history[-MAX_HISTORY_MESSAGES:], ttl),
                timeout=1.5,
            )
        except Exception as exc:  # noqa: BLE001 - 写失败只丢历史，不影响回复
            if production():
                raise HTTPException(503, "顾问会话服务不可用") from None
            logger.warning("顾问会话历史写入失败 key=%s err=%s", relative, exc)

    def ttl_sync(self, relative: str) -> int:
        return int(self.client.ttl(self._key(relative)) or 0)

    async def consume_daily_quota(self, relative: str, ttl: int, limit: int) -> tuple[bool, int]:
        """真实模型调用的每日配额（按会话维度）；返回 (是否超限, 已用次数)。

        超限后**不阻断对话**，而是由调用方降级到规则回复（任务书：预算超限降级）。
        """
        try:
            used = await asyncio.wait_for(
                run_in_threadpool(self._count_sync, self._key(relative), ttl), timeout=1.5
            )
        except Exception as exc:  # noqa: BLE001 - 配额组件不可用时按未超限处理
            if production():
                raise HTTPException(503, "顾问会话服务不可用") from None
            logger.warning("顾问每日配额计数失败，本次放行：%s", exc)
            return False, 0
        return used > limit, int(used)


def _bridge(request: Request) -> _RedisBridge | None:
    """Redis 桥：复用第三阶段 ``Runtime.cache``（顾问端点仅在 AI 模块启用时挂载）。"""
    runtime = getattr(request.app.state, "runtime", None)
    cache = getattr(runtime, "cache", None) if runtime is not None else None
    client = getattr(cache, "client", None) if cache is not None else None
    if client is None:
        if production():
            raise HTTPException(503, "会话服务不可用")
        return None
    prefix = getattr(cache, "prefix", None) or "hairbee"
    return _RedisBridge(client, prefix)


def _gateway(request: Request) -> Any | None:
    runtime = getattr(request.app.state, "runtime", None)
    return getattr(runtime, "gateway", None) if runtime is not None else None


def _rate_limit_enabled() -> bool:
    try:
        from app.core.config import settings as foundation_settings

        return bool(getattr(foundation_settings, "RATE_LIMIT_ENABLED", True))
    except Exception:  # pragma: no cover - 第一阶段配置不可导入时按启用处理
        return True


async def _read_identity(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
) -> str | None:
    """可选 Bearer：合法则返回 user_id，缺失/无效一律按匿名处理。"""
    if credentials is None or credentials.scheme.lower() != "bearer" or not credentials.credentials.strip():
        return None
    token = credentials.credentials.strip()
    try:
        from app.integration.auth_bridge import resolve_foundation_user

        identity = await run_in_threadpool(resolve_foundation_user, token)
    except Exception as exc:  # noqa: BLE001 - 匿名可用，凭证无效不阻断
        logger.info("顾问端点的 Bearer 凭证不可用，按匿名处理：%s", exc.__class__.__name__)
        return None
    user_id = str(identity.get("id") or "").strip()
    return user_id or None


async def _optional_identity(user_id: str | None = Depends(_read_identity)) -> str | None:
    if production() and not user_id:
        raise HTTPException(401, "请先登录")
    return user_id


def _make_message(role: str, payload: dict[str, Any]) -> dict[str, Any]:
    """构造一条会话消息（冻结契约字段 + 前端 ChatMessage 需要的 id/createdAt）。

    ``id`` / ``createdAt`` 是契约之外的**增补字段**：Web 端 ``ChatMessage`` 类型里两者为必填，
    服务端补齐后前端无需自行合成；对只读契约字段的调用方是无害的附加信息。
    """
    message: dict[str, Any] = {
        "id": uuid.uuid4().hex,
        "role": role,
        "text": payload.get("text", ""),
        "createdAt": _now_iso(),
    }
    if role == "assistant":
        for key in ("productIds", "ingredientIds", "suggestions"):
            if key in payload:
                message[key] = list(payload.get(key) or [])
        for key in ("disclaimer", "link"):
            value = payload.get(key)
            if value:
                message[key] = value
    return message


# --------------------------------------------------------------------------- endpoints
def _thread(request):
    sid = _session_id(request)
    if not sid and request.headers.get("x-advisor-session"):
        raise HTTPException(422, "会话编号不合法")
    return sid or "default0"


@router.get("/sessions", summary="查看本人已保存的顾问会话")
async def sessions(request: Request, page: int = 1, user_id: str | None = Depends(_optional_identity)):
    from app.user_center import advisor_history
    if not user_id:
        raise HTTPException(401, "请先登录")
    if not 1 <= page <= 10000:
        raise HTTPException(422, "页码无效")
    if not production():
        return {"items": [], "more": False}
    return await run_in_threadpool(advisor_history.page, request.app.state.db, user_id, page)


@router.delete("/messages", summary="清除本人当前会话")
async def delete_messages(request: Request, user_id: str | None = Depends(_optional_identity)):
    if not user_id:
        raise HTTPException(401, "请先登录")
    if production():
        from app.user_center import advisor_history
        return await run_in_threadpool(advisor_history.remove, request.app.state.db, user_id, _thread(request))
    bridge = _bridge(request)
    if not bridge:
        raise HTTPException(503, "会话服务不可用")
    relative, _ = session_key(user_id, None, "")
    try:
        await run_in_threadpool(bridge.client.delete, bridge._key(relative))
    except Exception:
        raise HTTPException(503, "会话清除失败") from None
    return {"deleted": True}


@router.get("/messages", summary="读取顾问会话历史与默认追问建议")
async def list_messages(
    request: Request,
    user_id: str | None = Depends(_optional_identity),
) -> dict[str, Any]:
    relative, _ttl = session_key(user_id, _session_id(request), _client_ip(request))
    bridge = _bridge(request)
    history: list[dict[str, Any]] = []
    if production():
        from app.user_center import advisor_history
        history = await run_in_threadpool(advisor_history.read, request.app.state.db, user_id, _thread(request))
    elif bridge is not None:
        history = (await bridge.get_history(relative))[-MAX_HISTORY_MESSAGES:]
    return {"messages": history, "suggestions": list(ADVISOR_SUGGESTIONS)}


@router.post("/messages", summary="向顾问发送一条消息（真实模型优先，失败降级规则回复）")
async def post_message(
    request: Request,
    payload: AdvisorMessageIn,
    user_id: str | None = Depends(_optional_identity),
) -> Any:
    if production():
        from app.integration.ai_access import assert_sensitive_consent
        await run_in_threadpool(assert_sensitive_consent, user_id)
    text = (payload.text or "").strip()
    if not text:
        return _error_response(
            request,
            status_code=400,
            numeric_code=42200,
            error_code="VALIDATION_ERROR",
            message="和小蜜说点什么吧",
            details={"field": "text", "reason": "empty_text"},
        )
    if len(text) > MAX_TEXT_LENGTH:
        return _error_response(
            request,
            status_code=400,
            numeric_code=42200,
            error_code="VALIDATION_ERROR",
            message=f"一次说重点就好，小蜜一次最多读 {MAX_TEXT_LENGTH} 字",
            details={"field": "text", "reason": "too_long", "max_length": MAX_TEXT_LENGTH},
        )

    ip = _client_ip(request)
    relative, ttl = session_key(user_id, _session_id(request), ip)
    bridge = _bridge(request)

    if _rate_limit_enabled() and bridge is not None:
        limited, retry_after = await bridge.hit(f"rl:advisor:{ip}", ADVISOR_RATE_LIMIT_PER_MINUTE, 60)
        if limited:
            return _error_response(
                request,
                status_code=429,
                numeric_code=42900,
                error_code="RATE_LIMITED",
                message=f"小蜜被问得有点快，请 {retry_after} 秒后再试",
                details={"retry_after": retry_after, "limit_per_minute": ADVISOR_RATE_LIMIT_PER_MINUTE},
                headers={"Retry-After": str(retry_after)},
            )

    if production():
        from app.user_center import advisor_history
        history = await run_in_threadpool(advisor_history.read, request.app.state.db, user_id, _thread(request))
    else:
        history = (await bridge.get_history(relative)) if bridge is not None else []

    # 真实模型调用的每日配额（按会话维度）：超限即降级规则回复，不伪造、不返回 5xx。
    gateway = _gateway(request)
    model_allowed = True
    if bridge is not None and gateway_ready(gateway):
        exceeded, used = await bridge.consume_daily_quota(
            f"quota:{relative}", DAY_SECONDS, ADVISOR_MODEL_DAILY_QUOTA
        )
        if exceeded:
            model_allowed = False
            logger.info(
                "顾问真实模型调用达到每日配额（used=%s limit=%s），本次降级规则回复 key=%s",
                used,
                ADVISOR_MODEL_DAILY_QUOTA,
                relative,
            )
    if not model_allowed:
        gateway = None

    reply = await build_reply(
        text,
        history[-MAX_HISTORY_MESSAGES:],
        gateway,
        available_products=[] if production() else payload.available_products,
        user_id=user_id,
    )
    assistant_message = _make_message("assistant", reply)

    if production():
        await run_in_threadpool(assert_sensitive_consent, user_id)
        await run_in_threadpool(advisor_history.append, request.app.state.db, user_id, _thread(request),
                                history, [_make_message("user", {"text": text}), assistant_message])
    elif bridge is not None:
        await bridge.append_history(
            relative,
            [_make_message("user", {"text": text}), assistant_message],
            ttl,
        )

    return {"reply": assistant_message}


# --------------------------------------------------------------------------- mount
def _is_static_mount(route: Any) -> bool:
    """识别挂在前端静态站点上的 ``Mount``（``StaticFiles``）。

    主控合并期实测（Round 2）：``app/main_ai.py`` 在检测到 ``apps/web/dist`` 时会执行
    ``app.mount("/", StaticFiles(...))``，产生的 ``Mount.path`` 是 **空字符串 `""`**，
    而不是 ``/{full_path:path}``。原 ``_is_catchall`` 只看字符串参数化路由，
    识别不到这种挂载，于是顾问路由被追加到 Mount 之后 —— Starlette 顺序匹配下
    ``Mount`` 先命中：GET 落到静态文件返回 404，POST 因 StaticFiles 只允许 GET/HEAD 返回 405。
    统一入口 ``app/main.py`` 因为把 ``register_advisor`` 放在根 SPA 之前而幸免，
    但 ``HAIRBEE_MODULES=ai`` 的单模块部署会整体失效。
    """
    from starlette.routing import Mount

    if not isinstance(route, Mount):
        return False
    return (getattr(route, "path", None) or "") in ("", "/")


def _is_catchall(route: Any) -> bool:
    """识别前端 SPA 的 catch-all 路由（``/{full_path:path}``，含子路径前缀挂载与静态 Mount）。"""
    if _is_static_mount(route):
        return True
    path = getattr(route, "path", "") or ""
    return "{full_path" in path or path in ("/{path:path}", "/{full_path:path}")


def _is_root_catchall(route: Any) -> bool:
    """只匹配根级 SPA catch-all（``/{full_path:path}`` 或根静态 Mount），不含 ``/user-center/...`` 前缀挂载。"""
    if _is_static_mount(route):
        return True
    return (getattr(route, "path", "") or "") in ("/{full_path:path}", "/{path:path}")


def _already_mounted(app: Any) -> bool:
    """幂等检查：兼容 FastAPI 新版把 include_router 包成 ``_IncludedRouter`` 的实现。"""
    if getattr(app.state, "_advisor_router_mounted", False):
        return True
    for route in getattr(app.router, "routes", []):
        if getattr(route, "path", None) == "/api/v1/advisor/messages":
            return True
        if getattr(route, "original_router", None) is router or getattr(route, "router", None) is router:
            return True
    return False


def register(app: Any) -> None:
    """供主控在统一入口挂载（幂等）：``register(app)``。

    顺序鲁棒性：统一入口 ``app/main.py`` 末尾会注册前端 SPA 的 catch-all
    （``GET /{full_path:path}``）。若主控在 ``create_app()`` 之后再调用本函数，
    按注册顺序 catch-all 会先匹配 ``GET /api/v1/advisor/messages``，导致 GET 端点被遮蔽。
    因此挂载后把顾问路由**前移到 catch-all 之前**（不改 main.py，也不依赖调用时机）。
    """
    if _already_mounted(app):
        logger.info("advisor_router 已挂载，跳过重复注册")
        return
    before = len(app.router.routes)
    app.include_router(router)
    added = list(app.router.routes[before:])
    if not added:
        logger.warning("advisor_router 未产生任何路由，请检查 APIRouter 定义")
        return
    base_routes = list(app.router.routes[:before])
    # 优先前移到根级 SPA catch-all 之前；没有根级 catch-all 时退回任意 catch-all 之前。
    insert_at = next((i for i, route in enumerate(base_routes) if _is_root_catchall(route)), None)
    if insert_at is None:
        insert_at = next((i for i, route in enumerate(base_routes) if _is_catchall(route)), None)
    if insert_at is not None:
        app.router.routes = base_routes[:insert_at] + added + base_routes[insert_at:]
        logger.info("advisor_router 已挂载到 SPA catch-all 之前（避免 GET 被前端通配路由遮蔽）")
    else:
        app.router.routes = base_routes + added
    app.state._advisor_router_mounted = True
    logger.info("advisor_router 已挂载：GET/POST /api/v1/advisor/messages")


__all__ = [
    "router",
    "register",
    "AdvisorMessageIn",
    "session_key",
    "ADVISOR_RATE_LIMIT_PER_MINUTE",
    "ADVISOR_MODEL_DAILY_QUOTA",
    "MAX_HISTORY_MESSAGES",
]
