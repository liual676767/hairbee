"""统一 AI Gateway。

职责：
- 接入 DeepSeek 文本、独立视觉模型、Embedding 模型（OpenAI 兼容协议）；
- 任务超时、指数退避重试、主/备端点故障切换；
- 结构化 JSON 解析 + Pydantic 校验 + 最多 N 次修复重试；
- 每次真实 HTTP 尝试落库（状态、耗时、tokens、费用、错误），绝不记录 API Key；
- 未配置密钥/模型时抛出 MODEL_NOT_CONFIGURED，禁止任何伪造模型输出。
"""
from __future__ import annotations

import asyncio
import json
import logging
import math
import os
from .production_policy import reserve, validate_claims
import time
import uuid
from dataclasses import dataclass, field, replace
from typing import Any, Callable

import httpx
from pydantic import ValidationError

from ..config import Settings
from .errors import (
    AIAuthError,
    AIBudgetExceededError,
    AIEmbeddingError,
    AIError,
    AIInvalidOutputError,
    AIRateLimitError,
    AITimeoutError,
    AIUpstreamError,
    MODALITY_LABELS,
    ModelNotConfiguredError,
)

logger = logging.getLogger("hairbee.ai.gateway")

REPAIR_PROMPT = (
    "你上一次的输出未通过结构化校验，问题如下：\n{issues}\n\n"
    "请只返回一个严格合法的 JSON 对象，修复上述全部问题；不要输出 Markdown 代码块、解释或多余文字。"
)


@dataclass(frozen=True)
class Endpoint:
    modality: str
    provider: str
    model: str
    base_url: str
    api_key: str = field(repr=False)
    timeout_seconds: float = 45.0
    max_retries: int = 2
    max_tokens: int = 3000
    temperature: float = 0.2
    is_fallback: bool = False

    @property
    def configured(self) -> bool:
        return bool(self.api_key.strip() and self.base_url.strip() and self.model.strip())

    def url(self, path: str) -> str:
        return self.base_url.rstrip("/") + "/" + path.lstrip("/")

    def public_dict(self) -> dict[str, Any]:
        return {"model": self.model, "base_url": self.base_url, "fallback": self.is_fallback}


@dataclass
class CallContext:
    analysis_id: str | None = None
    agent: str | None = None
    step: str | None = None
    user_id: str | None = field(default=None, repr=False)


@dataclass
class CompletionMeta:
    provider: str
    model: str
    latency_ms: int
    prompt_tokens: int | None
    completion_tokens: int | None
    total_tokens: int | None
    cost_cny: float
    pricing_configured: bool
    usage_reported: bool
    request_id: str
    is_fallback: bool
    repairs: int = 0

    def to_dict(self) -> dict[str, Any]:
        return {
            "provider": self.provider,
            "model": self.model,
            "latency_ms": self.latency_ms,
            "prompt_tokens": self.prompt_tokens,
            "completion_tokens": self.completion_tokens,
            "total_tokens": self.total_tokens,
            "cost_cny": self.cost_cny,
            "pricing_configured": self.pricing_configured,
            "usage_reported": self.usage_reported,
            "request_id": self.request_id,
            "is_fallback": self.is_fallback,
            "repairs": self.repairs,
        }


@dataclass
class EmbeddingResult:
    vectors: list[list[float]]
    meta: CompletionMeta


def _int_or_none(value: Any) -> int | None:
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, float) and value.is_integer():
        return int(value)
    return None


def _format_validation_error(exc: Exception) -> list[str]:
    if isinstance(exc, ValidationError):
        out: list[str] = []
        for item in exc.errors(include_url=False)[:12]:
            loc = ".".join(str(p) for p in item.get("loc", ())) or "(root)"
            out.append(f"{loc}: {item.get('msg', 'invalid')}")
        return out or [str(exc)]
    return [str(exc) or exc.__class__.__name__]


def parse_json_text(content: str) -> Any:
    """解析模型输出中的 JSON，容忍 ```json 围栏，但拒绝非 JSON 文本。"""
    if not isinstance(content, str):
        raise ValueError("模型输出不是文本")
    text = content.strip()
    if not text:
        raise ValueError("模型输出为空")
    if text.startswith("```"):
        lines = text.splitlines()
        if lines and lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip().startswith("```"):
            lines = lines[:-1]
        text = "\n".join(lines).strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        starts = [i for i in (text.find("{"), text.find("[")) if i >= 0]
        if not starts:
            raise ValueError("模型输出不是合法 JSON") from None
        start = min(starts)
        end = max(text.rfind("}"), text.rfind("]"))
        if end <= start:
            raise ValueError("模型输出不是合法 JSON") from None
        try:
            return json.loads(text[start : end + 1])
        except json.JSONDecodeError:
            raise ValueError("模型输出不是合法 JSON") from None


class AIGateway:
    def __init__(
        self,
        settings: Settings,
        recorder: Callable[[dict[str, Any]], None] | None = None,
        transport: httpx.AsyncBaseTransport | None = None,
    ):
        self.settings = settings
        self._production = settings.app_env.lower() in {"production", "prod"}
        self._quota_client = None
        self._slots = asyncio.Semaphore(max(1, min(4, int(os.getenv("AI_MAX_CONCURRENCY", "1")))))
        if self._production:
            import redis
            self._quota_client = redis.Redis.from_url(settings.redis_url, socket_timeout=1, socket_connect_timeout=1)
        self._recorder = recorder
        self._transport = transport
        self._client: httpx.AsyncClient | None = None
        self._client_lock: asyncio.Lock | None = None
        # 第十阶段：按分析维度的费用 / 调用次数预算护栏。进程内账本兜底，
        # 运行时可通过 set_budget_lookup 注入数据库累计查询（跨进程 / 重启后仍生效）。
        self._ledger: dict[str, dict[str, float]] = {}
        self._budget_lookup: Callable[[str], tuple[float, int]] | None = None
        self._all: dict[str, list[Endpoint]] = {
            "text": self._build_text_endpoints(),
            "vision": self._build_vision_endpoints(),
            "embedding": self._build_embedding_endpoints(),
        }

        for endpoints in self._all.values():
            for endpoint in endpoints:
                self._validate_flash_endpoint(endpoint)

    def _validate_flash_endpoint(self, endpoint: Endpoint) -> None:
        if not self._production or not endpoint.configured:
            return
        if endpoint.model.strip().lower() in {"deepseek-flash", "deepseek-v4-flash"}:
            if endpoint.base_url.rstrip("/") not in {"https://api.deepseek.com", "https://api.deepseek.com/v1"}:
                raise ValueError("DeepSeek Flash requires the official production API URL")

    # ------------------------------------------------------------------ endpoints
    def _fallback(
        self,
        modality: str,
        primary_base: str,
        primary_key: str,
        fk_key: str,
        fk_base: str,
        fk_model: str,
        *,
        timeout: float,
        retries: int,
        max_tokens: int,
        temperature: float,
    ) -> Endpoint | None:
        fk_model = fk_model.strip()
        if not fk_model:
            return None
        base = fk_base.strip() or primary_base.strip()
        key = fk_key.strip()
        if not key and base.rstrip("/") == primary_base.rstrip("/"):
            key = primary_key.strip()
        if not key or not base:
            return None
        return Endpoint(
            modality=modality,
            provider=f"{modality}-fallback",
            model=fk_model,
            base_url=base,
            api_key=key,
            timeout_seconds=timeout,
            max_retries=retries,
            max_tokens=max_tokens,
            temperature=temperature,
            is_fallback=True,
        )

    def _build_text_endpoints(self) -> list[Endpoint]:
        s = self.settings
        out = [
            Endpoint(
                modality="text",
                provider="deepseek",
                model=s.text_model,
                base_url=s.text_base_url,
                api_key=s.text_api_key,
                timeout_seconds=s.text_timeout_seconds,
                max_retries=s.text_max_retries,
                max_tokens=s.text_max_tokens,
                temperature=s.text_temperature,
            )
        ]
        fb = self._fallback(
            "text",
            s.text_base_url,
            s.text_api_key,
            s.text_fallback_api_key,
            s.text_fallback_base_url,
            s.text_fallback_model,
            timeout=s.text_timeout_seconds,
            retries=s.text_max_retries,
            max_tokens=s.text_max_tokens,
            temperature=s.text_temperature,
        )
        if fb:
            out.append(fb)
        return out

    def _build_vision_endpoints(self) -> list[Endpoint]:
        s = self.settings
        out = [
            Endpoint(
                modality="vision",
                provider="vision",
                model=s.vision_model,
                base_url=s.vision_base_url,
                api_key=s.vision_api_key,
                timeout_seconds=s.vision_timeout_seconds,
                max_retries=s.vision_max_retries,
                max_tokens=s.vision_max_tokens,
                temperature=s.vision_temperature,
            )
        ]
        fb = self._fallback(
            "vision",
            s.vision_base_url,
            s.vision_api_key,
            s.vision_fallback_api_key,
            s.vision_fallback_base_url,
            s.vision_fallback_model,
            timeout=s.vision_timeout_seconds,
            retries=s.vision_max_retries,
            max_tokens=s.vision_max_tokens,
            temperature=s.vision_temperature,
        )
        if fb:
            out.append(fb)
        return out

    def _build_embedding_endpoints(self) -> list[Endpoint]:
        s = self.settings
        out = [
            Endpoint(
                modality="embedding",
                provider="embedding",
                model=s.embedding_model,
                base_url=s.embedding_base_url,
                api_key=s.embedding_api_key,
                timeout_seconds=s.embedding_timeout_seconds,
                max_retries=s.embedding_max_retries,
                max_tokens=0,
                temperature=0.0,
            )
        ]
        fb = self._fallback(
            "embedding",
            s.embedding_base_url,
            s.embedding_api_key,
            s.embedding_fallback_api_key,
            s.embedding_fallback_base_url,
            s.embedding_fallback_model,
            timeout=s.embedding_timeout_seconds,
            retries=s.embedding_max_retries,
            max_tokens=0,
            temperature=0.0,
        )
        if fb:
            out.append(fb)
        return out

    def configured_endpoints(self, modality: str) -> list[Endpoint]:
        return [ep for ep in self._all[modality] if ep.configured]

    def apply_model_override(self, modality: str, provider: str, model: str) -> Endpoint:
        """模型版本切换：复用同一 provider 已配置的 base_url / api_key，仅替换模型 ID。

        返回新的主 Endpoint；原有降级 endpoint 保留。若该 provider 未配置则拒绝切换。
        """
        if modality not in self._all:
            raise ValueError(f"未知模型模态：{modality}")
        primary = next(
            (e for e in self._all[modality] if e.provider == provider and not e.is_fallback),
            None,
        )
        if primary is None or not primary.configured:
            raise ValueError(f"模型提供方 {provider} 未配置，无法切换到 {model}")
        if not model.strip():
            raise ValueError("模型 ID 不能为空")
        new_primary = replace(primary, model=model.strip())
        self._validate_flash_endpoint(new_primary)
        self._all[modality] = [new_primary, *[e for e in self._all[modality] if e.is_fallback]]
        return new_primary

    def is_available(self, modality: str) -> bool:
        return bool(self.configured_endpoints(modality))

    @property
    def ready(self) -> bool:
        """核心分析至少需要文本与视觉模型；Embedding 缺失时使用显式降级检索。"""
        return self.is_available("text") and self.is_available("vision")

    @property
    def fully_configured(self) -> bool:
        return all(self.is_available(m) for m in ("text", "vision", "embedding"))

    def missing_services(self) -> list[str]:
        """阻断分析启动的缺失服务（文本 / 视觉）。"""
        return [m for m in ("text", "vision") if not self.is_available(m)]

    def degraded_services(self) -> list[str]:
        """缺失后需要降级或待接入的服务（含 Embedding）。"""
        return [m for m in ("text", "vision", "embedding") if not self.is_available(m)]

    def status_dict(self) -> dict[str, Any]:
        providers: list[dict[str, Any]] = []
        for modality in ("text", "vision", "embedding"):
            eps = self._all[modality]
            primary = eps[0]
            fallback = next((e for e in eps if e.is_fallback), None)
            providers.append(
                {
                    "modality": modality,
                    "label": MODALITY_LABELS[modality],
                    "configured": primary.configured,
                    "model": primary.model,
                    "base_url": primary.base_url,
                    "fallback_configured": bool(fallback and fallback.configured),
                    "fallback_model": fallback.model if fallback and fallback.configured else None,
                }
            )
        modes = {m: ("live" if self.is_available(m) else "unconfigured") for m in ("text", "vision", "embedding")}
        if not self.is_available("embedding"):
            modes["embedding"] = "unconfigured_lexical_fallback"
        return {
            "ready": self.ready,
            "fully_configured": self.fully_configured,
            "missing_services": self.missing_services(),
            "degraded_services": self.degraded_services(),
            "providers": providers,
            "modes": modes,
            "budget": {
                "per_analysis_cny": self.settings.ai_budget_per_analysis_cny,
                "per_call_cny": self.settings.ai_budget_per_call_cny,
                "max_calls_per_analysis": self.settings.ai_max_calls_per_analysis,
            },
        }

    # ------------------------------------------------------------------ lifecycle
    async def aclose(self) -> None:
        if self._quota_client is not None:
            self._quota_client.close()
        if self._client is not None:
            await self._client.aclose()
            self._client = None

    def _http(self) -> httpx.AsyncClient:
        if self._client is None:
            self._client = httpx.AsyncClient(transport=self._transport, timeout=None)
        return self._client

    async def _get_http(self) -> httpx.AsyncClient:
        """第十一阶段：并发首调时用锁保证共享 AsyncClient 只创建一次，避免连接池泄漏。"""
        if self._client is not None:
            return self._client
        if self._client_lock is None:
            self._client_lock = asyncio.Lock()
        async with self._client_lock:
            if self._client is None:
                self._client = httpx.AsyncClient(transport=self._transport, timeout=None)
            return self._client

    # ------------------------------------------------------------------ pricing / logging
    def _cost(self, model: str, prompt: int | None, completion: int | None) -> tuple[float, bool]:
        price = self.settings.pricing.get(model)
        if not price:
            return 0.0, False
        if prompt is None or completion is None:
            return 0.0, True
        cost = (prompt / 1_000_000) * float(price.get("input_per_million", 0.0)) + (
            completion / 1_000_000
        ) * float(price.get("output_per_million", 0.0))
        return round(cost, 8), True

    def _emit(self, record: dict[str, Any]) -> None:
        if self._production and record.get("error_message"):
            record["error_message"] = record.get("error_code") or "AI_ERROR"
        analysis_id = record.get("analysis_id")
        status = record.get("status")
        attempt = int(record.get("attempt") or 0)
        # 第十一阶段：按真实 HTTP 尝试记账——超时/限流/5xx/无有效响应等失败尝试也计入调用次数，
        # 只把真正产生用量或可计费的记录累加到费用；预算拦截记录本身不计次。
        if analysis_id and attempt >= 1 and status not in ("budget_exceeded", "unconfigured"):
            bucket = self._ledger.setdefault(str(analysis_id), {"cost_cny": 0.0, "calls": 0})
            bucket["cost_cny"] = float(bucket["cost_cny"]) + float(record.get("cost_cny") or 0.0)
            bucket["calls"] = int(bucket["calls"]) + 1
        if not self._recorder:
            return
        try:
            self._recorder(record)
        except Exception:  # pragma: no cover - 日志失败不应中断已完成的模型调用
            logger.exception("AI 调用日志落库失败")

    def set_budget_lookup(self, lookup: Callable[[str], tuple[float, int]] | None) -> None:
        """注入 (analysis_id) -> (累计费用 CNY, 计费调用次数) 的持久化查询。"""
        self._budget_lookup = lookup

    def budget_usage(self, analysis_id: str) -> dict[str, float]:
        bucket = self._ledger.get(analysis_id, {"cost_cny": 0.0, "calls": 0})
        spent, calls = float(bucket["cost_cny"]), int(bucket["calls"])
        if self._budget_lookup is not None:
            try:
                db_spent, db_calls = self._budget_lookup(analysis_id)
                # 以数据库累计为准（包含其他进程 / 之前重启前的调用），取二者较大值防止重复低估。
                spent, calls = max(spent, float(db_spent)), max(calls, int(db_calls))
            except Exception:  # pragma: no cover - 查询失败不阻断主流程
                logger.exception("AI 预算累计查询失败，使用进程内账本")
        return {
            "cost_cny": round(spent, 8),
            "calls": calls,
            "budget_cny": float(self.settings.ai_budget_per_analysis_cny),
            "max_calls": int(self.settings.ai_max_calls_per_analysis),
        }

    def _assert_budget(self, ctx: CallContext, modality: str, request_id: str) -> None:
        if not ctx.analysis_id:
            return
        usage = self.budget_usage(ctx.analysis_id)
        exceeded = (
            usage["cost_cny"] >= usage["budget_cny"]
            or usage["calls"] >= usage["max_calls"]
        )
        if not exceeded:
            return
        err = AIBudgetExceededError(
            f"本次分析已达到预算上限（已用 {format(usage['cost_cny'], '.6f')} 元、{usage['calls']} 次调用；"
            f"上限 {format(usage['budget_cny'], '.4f')} 元 / {usage['max_calls']} 次），已停止后续模型调用"
        )
        self._emit(
            {
                "request_id": request_id,
                "analysis_id": ctx.analysis_id,
                "agent": ctx.agent,
                "step": ctx.step,
                "modality": modality,
                "provider": "gateway",
                "model": "budget-guard",
                "attempt": 0,
                "is_fallback": False,
                "status": "budget_exceeded",
                "latency_ms": 0,
                "error_code": err.code,
                "error_message": err.message,
            }
        )
        raise err

    @staticmethod
    def _short(text: str | None, limit: int = 400) -> str | None:
        if text is None:
            return None
        return text if len(text) <= limit else text[: limit - 1] + "…"

    def _usage_from_completion(self, data: dict[str, Any]) -> tuple[int | None, int | None, int | None, bool]:
        usage = data.get("usage")
        if not isinstance(usage, dict):
            return None, None, None, False
        prompt = _int_or_none(usage.get("prompt_tokens"))
        completion = _int_or_none(usage.get("completion_tokens"))
        total = _int_or_none(usage.get("total_tokens"))
        if total is None and prompt is not None and completion is not None:
            total = prompt + completion
        reported = any(v is not None for v in (prompt, completion, total))
        return prompt, completion, total, reported

    def _usage_from_embedding(self, data: dict[str, Any]) -> tuple[int | None, int | None, int | None, bool]:
        usage = data.get("usage")
        if not isinstance(usage, dict):
            return None, None, None, False
        prompt = _int_or_none(usage.get("prompt_tokens"))
        total = _int_or_none(usage.get("total_tokens"))
        if prompt is None and total is not None:
            prompt = total
        if total is None and prompt is not None:
            total = prompt
        reported = prompt is not None
        return prompt, 0 if prompt is not None else None, total, reported

    async def _backoff(self, attempt: int, retry_after: str | None = None) -> None:
        delay: float | None = None
        if retry_after:
            try:
                delay = max(0.0, float(retry_after))
            except ValueError:
                delay = None
        if delay is None:
            delay = self.settings.retry_backoff_base_seconds * (2 ** max(0, attempt - 1))
        delay = min(delay, self.settings.retry_backoff_max_seconds)
        if delay > 0:
            await asyncio.sleep(delay)

    # ------------------------------------------------------------------ HTTP attempt
    async def _post_with_retry(
        self,
        endpoint: Endpoint,
        path: str,
        payload: dict[str, Any],
        request_id: str,
        ctx: CallContext,
        modality: str,
    ) -> tuple[httpx.Response, int, int]:
        attempt = 0
        timeout = httpx.Timeout(
            endpoint.timeout_seconds, connect=min(10.0, endpoint.timeout_seconds), pool=endpoint.timeout_seconds
        )
        while True:
            attempt += 1
            # 第十一阶段：每次 HTTP 尝试（含重试）前都检查预算，防止重试与修复轮绕过预算护栏。
            self._assert_budget(ctx, modality, request_id)
            started = time.perf_counter()
            try:
                async with self._slots:
                    if self._production:
                        await asyncio.to_thread(reserve, self.settings, self._quota_client, ctx, endpoint)
                    client = await self._get_http()
                    response = await client.post(
                        endpoint.url(path),
                        headers={
                            "Authorization": f"Bearer {endpoint.api_key}",
                            "Content-Type": "application/json",
                        },
                        json=payload,
                        timeout=timeout,
                    )
            except httpx.TimeoutException as exc:
                latency_ms = int((time.perf_counter() - started) * 1000)
                message = f"请求 {endpoint.model} 超时（>{endpoint.timeout_seconds:g}s）"
                self._emit(
                    {
                        "request_id": request_id,
                        "analysis_id": ctx.analysis_id,
                        "agent": ctx.agent,
                        "step": ctx.step,
                        "modality": modality,
                        "provider": endpoint.provider,
                        "model": endpoint.model,
                        "attempt": attempt,
                        "is_fallback": endpoint.is_fallback,
                        "status": "timeout",
                        "latency_ms": latency_ms,
                        "error_code": "AI_TIMEOUT",
                        "error_message": message,
                    }
                )
                if attempt <= endpoint.max_retries:
                    await self._backoff(attempt)
                    continue
                raise AITimeoutError(message, provider=endpoint.provider, model=endpoint.model) from exc
            except httpx.HTTPError as exc:
                latency_ms = int((time.perf_counter() - started) * 1000)
                message = f"连接模型服务失败：{exc.__class__.__name__}"
                self._emit(
                    {
                        "request_id": request_id,
                        "analysis_id": ctx.analysis_id,
                        "agent": ctx.agent,
                        "step": ctx.step,
                        "modality": modality,
                        "provider": endpoint.provider,
                        "model": endpoint.model,
                        "attempt": attempt,
                        "is_fallback": endpoint.is_fallback,
                        "status": "error",
                        "latency_ms": latency_ms,
                        "error_code": "AI_UPSTREAM_ERROR",
                        "error_message": message,
                    }
                )
                if attempt <= endpoint.max_retries:
                    await self._backoff(attempt)
                    continue
                raise AIUpstreamError(message, provider=endpoint.provider, model=endpoint.model) from exc

            latency_ms = int((time.perf_counter() - started) * 1000)
            if response.status_code >= 400:
                body = "上游响应已隐藏"
                status = response.status_code
                if status in (401, 403):
                    err: AIError = AIAuthError(
                        f"模型服务鉴权失败（HTTP {status}），请检查 API Key 与模型权限",
                        provider=endpoint.provider,
                        model=endpoint.model,
                    )
                    call_status = "auth_error"
                elif status == 429:
                    err = AIRateLimitError(
                        f"模型服务限流（HTTP 429）", provider=endpoint.provider, model=endpoint.model
                    )
                    call_status = "rate_limited"
                elif status == 408:
                    err = AITimeoutError(
                        "模型服务请求超时（HTTP 408）", provider=endpoint.provider, model=endpoint.model
                    )
                    call_status = "timeout"
                elif status >= 500:
                    err = AIUpstreamError(
                        f"模型服务异常（HTTP {status}）", provider=endpoint.provider, model=endpoint.model
                    )
                    call_status = "error"
                else:
                    err = AIUpstreamError(
                        f"模型请求被拒绝（HTTP {status}）：{body}",
                        provider=endpoint.provider,
                        model=endpoint.model,
                        retryable=False,
                    )
                    call_status = "error"
                self._emit(
                    {
                        "request_id": request_id,
                        "analysis_id": ctx.analysis_id,
                        "agent": ctx.agent,
                        "step": ctx.step,
                        "modality": modality,
                        "provider": endpoint.provider,
                        "model": endpoint.model,
                        "attempt": attempt,
                        "is_fallback": endpoint.is_fallback,
                        "status": call_status,
                        "latency_ms": latency_ms,
                        "error_code": err.code,
                        "error_message": f"HTTP {status}: {body}",
                    }
                )
                if err.retryable and attempt <= endpoint.max_retries:
                    await self._backoff(attempt, response.headers.get("Retry-After"))
                    continue
                raise err
            return response, attempt, latency_ms

    # ------------------------------------------------------------------ completion
    async def _completion_once(
        self,
        modality: str,
        messages: list[dict[str, Any]],
        validator: Callable[[Any], Any],
        ctx: CallContext,
        request_id: str,
        *,
        response_format: dict[str, Any] | None,
        max_tokens: int | None,
        temperature: float | None,
    ) -> tuple[Any, CompletionMeta]:
        endpoints = self._all[modality]
        configured = [ep for ep in endpoints if ep.configured]
        if not configured:
            primary = endpoints[0]
            err = ModelNotConfiguredError(modality, provider=primary.provider, model=primary.model)
            self._emit(
                {
                    "request_id": request_id,
                    "analysis_id": ctx.analysis_id,
                    "agent": ctx.agent,
                    "step": ctx.step,
                    "modality": modality,
                    "provider": primary.provider,
                    "model": primary.model,
                    "attempt": 0,
                    "is_fallback": primary.is_fallback,
                    "status": "unconfigured",
                    "latency_ms": 0,
                    "error_code": err.code,
                    "error_message": err.message,
                }
            )
            raise err

        last_error: AIError | None = None
        for endpoint in configured:
            payload: dict[str, Any] = {
                "model": endpoint.model,
                "messages": messages,
                "max_tokens": max_tokens if max_tokens is not None else endpoint.max_tokens,
                "temperature": temperature if temperature is not None else endpoint.temperature,
                "stream": False,
            }
            # 思考开关属于服务商能力差异项，必须独立于模型/模态配置，不向不支持的服务商发送。
            if (
                modality == "text"
                and self.settings.text_disable_thinking
                and endpoint.model.lower().startswith("deepseek")
            ):
                payload["thinking"] = {"type": "disabled"}
            elif modality == "vision" and self.settings.vision_disable_thinking:
                payload["thinking"] = {"type": "disabled"}
            if response_format:
                payload["response_format"] = response_format
            try:
                response, attempt, latency_ms = await self._post_with_retry(
                    endpoint, "chat/completions", payload, request_id, ctx, modality
                )
            except AIError as exc:
                last_error = exc
                continue

            try:
                data = response.json()
            except ValueError:
                err = AIUpstreamError(
                    "模型服务返回了非 JSON 响应", provider=endpoint.provider, model=endpoint.model
                )
                self._emit(
                    {
                        "request_id": request_id,
                        "analysis_id": ctx.analysis_id,
                        "agent": ctx.agent,
                        "step": ctx.step,
                        "modality": modality,
                        "provider": endpoint.provider,
                        "model": endpoint.model,
                        "attempt": attempt,
                        "is_fallback": endpoint.is_fallback,
                        "status": "invalid_response",
                        "latency_ms": latency_ms,
                        "error_code": err.code,
                        "error_message": err.message,
                    }
                )
                last_error = err
                continue

            try:
                content = data["choices"][0]["message"]["content"]
                if not isinstance(content, str) or not content.strip():
                    raise ValueError("empty content")
            except (KeyError, IndexError, TypeError, ValueError):
                err = AIUpstreamError(
                    "模型响应缺少有效的 choices[0].message.content",
                    provider=endpoint.provider,
                    model=endpoint.model,
                )
                self._emit(
                    {
                        "request_id": request_id,
                        "analysis_id": ctx.analysis_id,
                        "agent": ctx.agent,
                        "step": ctx.step,
                        "modality": modality,
                        "provider": endpoint.provider,
                        "model": endpoint.model,
                        "attempt": attempt,
                        "is_fallback": endpoint.is_fallback,
                        "status": "invalid_response",
                        "latency_ms": latency_ms,
                        "error_code": "AI_INVALID_RESPONSE",
                        "error_message": err.message,
                    }
                )
                last_error = err
                continue

            prompt_t, completion_t, total_t, reported = self._usage_from_completion(data)
            cost, priced = self._cost(endpoint.model, prompt_t, completion_t)

            try:
                parsed_json = parse_json_text(content)
                if self._production:
                    validate_claims(parsed_json)
                parsed = validator(parsed_json)
            except Exception as exc:  # 结构/字段/业务约束失败 -> 进入修复重试
                issues = ["输出违反格式或安全要求，请重新生成"] if self._production else _format_validation_error(exc)
                detail = "；".join(issues[:6])
                self._emit(
                    {
                        "request_id": request_id,
                        "analysis_id": ctx.analysis_id,
                        "agent": ctx.agent,
                        "step": ctx.step,
                        "modality": modality,
                        "provider": endpoint.provider,
                        "model": endpoint.model,
                        "attempt": attempt,
                        "is_fallback": endpoint.is_fallback,
                        "status": "invalid_output",
                        "latency_ms": latency_ms,
                        "prompt_tokens": prompt_t,
                        "completion_tokens": completion_t,
                        "total_tokens": total_t,
                        "cost_cny": cost,
                        "usage_reported": reported,
                        "pricing_configured": priced,
                        "error_code": "AI_INVALID_OUTPUT",
                        "error_message": self._short("；".join(issues)),
                    }
                )
                invalid = AIInvalidOutputError(
                    f"模型输出未通过结构化校验：{detail}",
                    raw_content=content,
                    issues=issues,
                    provider=endpoint.provider,
                    model=endpoint.model,
                )
                # 记录本次失败尝试的真实用量，供 complete_json 汇总到最终 meta（不重复计费日志）。
                invalid.attempt_usage = {
                    "prompt_tokens": prompt_t,
                    "completion_tokens": completion_t,
                    "total_tokens": total_t,
                    "cost_cny": cost,
                    "pricing_configured": priced,
                    "usage_reported": reported,
                    "latency_ms": latency_ms,
                }
                raise invalid from exc

            self._emit(
                {
                    "request_id": request_id,
                    "analysis_id": ctx.analysis_id,
                    "agent": ctx.agent,
                    "step": ctx.step,
                    "modality": modality,
                    "provider": endpoint.provider,
                    "model": endpoint.model,
                    "attempt": attempt,
                    "is_fallback": endpoint.is_fallback,
                    "status": "success",
                    "latency_ms": latency_ms,
                    "prompt_tokens": prompt_t,
                    "completion_tokens": completion_t,
                    "total_tokens": total_t,
                    "cost_cny": cost,
                    "usage_reported": reported,
                    "pricing_configured": priced,
                }
            )
            meta = CompletionMeta(
                provider=endpoint.provider,
                model=endpoint.model,
                latency_ms=latency_ms,
                prompt_tokens=prompt_t,
                completion_tokens=completion_t,
                total_tokens=total_t,
                cost_cny=cost,
                pricing_configured=priced,
                usage_reported=reported,
                request_id=request_id,
                is_fallback=endpoint.is_fallback,
            )
            over_single = cost > 0 and cost > float(self.settings.ai_budget_per_call_cny)
            if over_single:
                raise AIBudgetExceededError(
                    f"单次模型调用费用 {cost:.6f} 元超过单次上限 {self.settings.ai_budget_per_call_cny:.4f} 元，已中止",
                    provider=endpoint.provider,
                    model=endpoint.model,
                    details={"cost_cny": cost},
                )
            return parsed, meta

        if last_error:
            raise last_error
        raise AIUpstreamError("模型服务不可用")  # pragma: no cover

    async def complete_json(
        self,
        modality: str,
        messages: list[dict[str, Any]],
        validator: Callable[[Any], Any],
        ctx: CallContext | None = None,
        *,
        response_format: dict[str, Any] | None = None,
        max_tokens: int | None = None,
        temperature: float | None = None,
    ) -> tuple[Any, CompletionMeta]:
        """调用模型并返回经 validator 校验的对象；校验失败自动请求模型修复（最多 N 次）。"""
        ctx = ctx or CallContext()
        request_id = str(uuid.uuid4())
        self._assert_budget(ctx, modality, request_id)
        base_messages = [dict(m) for m in messages]
        convo = base_messages
        repairs = 0
        acc = {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0, "cost_cny": 0.0, "latency_ms": 0}
        acc_known = {"prompt": True, "completion": True, "total": True, "usage": True, "priced": True}
        while True:
            try:
                parsed, meta = await self._completion_once(
                    modality,
                    convo,
                    validator,
                    ctx,
                    request_id,
                    response_format=response_format,
                    max_tokens=max_tokens,
                    temperature=temperature,
                )
                meta.repairs = repairs
                if repairs:
                    meta.prompt_tokens = (meta.prompt_tokens or 0) + acc["prompt_tokens"] if acc_known["prompt"] else None
                    meta.completion_tokens = (
                        (meta.completion_tokens or 0) + acc["completion_tokens"] if acc_known["completion"] else None
                    )
                    meta.total_tokens = (meta.total_tokens or 0) + acc["total_tokens"] if acc_known["total"] else None
                    meta.cost_cny = round(float(meta.cost_cny) + acc["cost_cny"], 8)
                    meta.latency_ms = int(meta.latency_ms) + acc["latency_ms"]
                    meta.usage_reported = bool(meta.usage_reported and acc_known["usage"])
                    meta.pricing_configured = bool(meta.pricing_configured and acc_known["priced"])
                return parsed, meta
            except AIInvalidOutputError as exc:
                if repairs >= self.settings.validation_max_retries:
                    raise
                used = getattr(exc, "attempt_usage", None) or {}
                acc["cost_cny"] += float(used.get("cost_cny") or 0.0)
                acc["latency_ms"] += int(used.get("latency_ms") or 0)
                if used.get("prompt_tokens") is None:
                    acc_known["prompt"] = False
                else:
                    acc["prompt_tokens"] += int(used["prompt_tokens"])
                if used.get("completion_tokens") is None:
                    acc_known["completion"] = False
                else:
                    acc["completion_tokens"] += int(used["completion_tokens"])
                if used.get("total_tokens") is None:
                    acc_known["total"] = False
                else:
                    acc["total_tokens"] += int(used["total_tokens"])
                acc_known["usage"] = bool(acc_known["usage"] and used.get("usage_reported"))
                acc_known["priced"] = bool(acc_known["priced"] and used.get("pricing_configured"))
                repairs += 1
                issues_text = "\n".join(f"- {i}" for i in (exc.issues or [exc.message]))[:2500]
                convo = base_messages + [
                    {"role": "assistant", "content": exc.raw_content[:6000]},
                    {"role": "user", "content": REPAIR_PROMPT.format(issues=issues_text)},
                ]

    async def complete_text_json(
        self, messages: list[dict[str, Any]], validator: Callable[[Any], Any], ctx: CallContext | None = None
    ) -> tuple[Any, CompletionMeta]:
        return await self.complete_json(
            "text", messages, validator, ctx, response_format={"type": "json_object"}
        )

    async def complete_vision_json(
        self, messages: list[dict[str, Any]], validator: Callable[[Any], Any], ctx: CallContext | None = None
    ) -> tuple[Any, CompletionMeta]:
        # 不强制 response_format，兼容部分视觉模型不支持 JSON mode 的情况；由校验+修复保证结构。
        return await self.complete_json("vision", messages, validator, ctx)

    # ------------------------------------------------------------------ embeddings
    async def embed(self, texts: list[str], ctx: CallContext | None = None) -> EmbeddingResult:
        ctx = ctx or CallContext()
        if not texts or any(not isinstance(t, str) or not t.strip() for t in texts):
            raise ValueError("embedding 输入必须是非空字符串列表")
        request_id = str(uuid.uuid4())
        self._assert_budget(ctx, "embedding", request_id)
        endpoints = self._all["embedding"]
        configured = [ep for ep in endpoints if ep.configured]
        if not configured:
            primary = endpoints[0]
            err = ModelNotConfiguredError("embedding", provider=primary.provider, model=primary.model)
            self._emit(
                {
                    "request_id": request_id,
                    "analysis_id": ctx.analysis_id,
                    "agent": ctx.agent,
                    "step": ctx.step,
                    "modality": "embedding",
                    "provider": primary.provider,
                    "model": primary.model,
                    "attempt": 0,
                    "is_fallback": False,
                    "status": "unconfigured",
                    "latency_ms": 0,
                    "error_code": err.code,
                    "error_message": err.message,
                }
            )
            raise err

        last_error: AIError | None = None
        for endpoint in configured:
            payload: dict[str, Any] = {
                "model": endpoint.model,
                "input": texts,
                "encoding_format": "float",
            }
            if self.settings.embedding_dimensions > 0:
                payload["dimensions"] = self.settings.embedding_dimensions
            try:
                response, attempt, latency_ms = await self._post_with_retry(
                    endpoint, "embeddings", payload, request_id, ctx, "embedding"
                )
            except AIError as exc:
                last_error = exc
                continue

            prompt_t: int | None = None
            completion_t: int | None = None
            total_t: int | None = None
            reported = False
            cost, priced = self._cost(endpoint.model, None, None)
            validity_error: str | None = None
            vectors: list[list[float]] = []
            try:
                data = response.json()
                prompt_t, completion_t, total_t, reported = self._usage_from_embedding(data)
                cost, priced = self._cost(endpoint.model, prompt_t, completion_t)
                items = data["data"]
                if not isinstance(items, list) or len(items) != len(texts):
                    raise ValueError("向量数量与输入文本数量不一致")
                ordered = sorted(items, key=lambda item: int(item.get("index", 0)))
                dim: int | None = None
                for item in ordered:
                    vec = item["embedding"]
                    if not isinstance(vec, list) or not vec:
                        raise ValueError("embedding 为空或格式错误")
                    if dim is None:
                        dim = len(vec)
                    elif len(vec) != dim:
                        raise ValueError("不同文本的向量维度不一致")
                    converted: list[float] = []
                    for v in vec:
                        if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(float(v)):
                            raise ValueError("向量包含非数值或 NaN/Infinity")
                        converted.append(float(v))
                    vectors.append(converted)
            except (ValueError, KeyError, TypeError) as exc:
                validity_error = str(exc)
                vectors = []

            if validity_error is not None:
                err = AIEmbeddingError(
                    f"Embedding 服务返回无效向量：{validity_error}",
                    provider=endpoint.provider,
                    model=endpoint.model,
                )
                self._emit(
                    {
                        "request_id": request_id,
                        "analysis_id": ctx.analysis_id,
                        "agent": ctx.agent,
                        "step": ctx.step,
                        "modality": "embedding",
                        "provider": endpoint.provider,
                        "model": endpoint.model,
                        "attempt": attempt,
                        "is_fallback": endpoint.is_fallback,
                        "status": "invalid_response",
                        "latency_ms": latency_ms,
                        "prompt_tokens": prompt_t,
                        "completion_tokens": completion_t,
                        "total_tokens": total_t,
                        "cost_cny": cost,
                        "usage_reported": reported,
                        "pricing_configured": priced,
                        "error_code": err.code,
                        "error_message": err.message,
                    }
                )
                last_error = err
                continue

            self._emit(
                {
                    "request_id": request_id,
                    "analysis_id": ctx.analysis_id,
                    "agent": ctx.agent,
                    "step": ctx.step,
                    "modality": "embedding",
                    "provider": endpoint.provider,
                    "model": endpoint.model,
                    "attempt": attempt,
                    "is_fallback": endpoint.is_fallback,
                    "status": "success",
                    "latency_ms": latency_ms,
                    "prompt_tokens": prompt_t,
                    "completion_tokens": completion_t,
                    "total_tokens": total_t,
                    "cost_cny": cost,
                    "usage_reported": reported,
                    "pricing_configured": priced,
                }
            )
            meta = CompletionMeta(
                provider=endpoint.provider,
                model=endpoint.model,
                latency_ms=latency_ms,
                prompt_tokens=prompt_t,
                completion_tokens=completion_t,
                total_tokens=total_t,
                cost_cny=cost,
                pricing_configured=priced,
                usage_reported=reported,
                request_id=request_id,
                is_fallback=endpoint.is_fallback,
            )
            return EmbeddingResult(vectors=vectors, meta=meta)

        if last_error:
            raise last_error
        raise AIEmbeddingError("Embedding 服务不可用")  # pragma: no cover
