"""AI 顾问的生成逻辑：真实 LLM（AIGateway）优先，失败或未配置时规则降级。

诚实性约束（冻结契约 §2.2-1 与任务书）
--------------------------------------
- 未配置文本模型 / 调用失败 / 输出不合法时，生产环境返回 503，其他环境走 ``app.ai.advisor_rules`` 的规则回复，
  并在 reply 中带 ``disclaimer: true``，正文注明「本次为内置规则建议，未调用在线大模型」；
- 不伪造 model / provider：reply 不携带任何模型标识，真实调用由 AIGateway 落库 ``ai_calls``；
- 商品与站内链接白名单：模型只能引用调用方传入的 ``available_products`` 中的 ID 与
  固定站内路由，越界内容在服务端被丢弃（不是信任提示词，而是输出侧强约束）；
- 后端不直接查商品库（冻结契约要求由调用方传入白名单），白名单为空时 ``productIds`` 为空。
"""

from __future__ import annotations

import json
import logging
import os

from fastapi import HTTPException
from pathlib import Path
from typing import Any, Iterable, Sequence

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator, model_validator

from .advisor_rules import (
    ADVISOR_SUGGESTIONS,
    ALLOWED_LINKS,
    INGREDIENT_IDS,
    build_rule_reply,
)
from .gateway import AIGateway, CallContext

logger = logging.getLogger("hairbee.ai.advisor")

PROMPTS_DIR = Path(__file__).resolve().parent / "prompts"
ADVISOR_PROMPT_FILE = "advisor.md"
ADVISOR_AGENT_NAME = "AdvisorAgent"
ADVISOR_STEP = "advisor_reply"

MAX_TEXT_LENGTH = 1000
MAX_HISTORY_FOR_MODEL = 8
MAX_SUGGESTIONS = 3


class AdvisorOutput(BaseModel):
    """模型输出的结构契约。

    ``extra="ignore"``：模型偶尔会多返回 ``disclaimer`` / ``model`` 之类的键，
    为这些无害增量触发一次修复重试只会增加费用与延迟；未知键被丢弃并记录日志，
    真正影响安全的商品 / 成分 / 链接仍由 ``finalise_model_output`` 白名单收敛。
    """

    model_config = ConfigDict(extra="ignore")

    text: str = Field(min_length=20, max_length=2000)
    productIds: list[str] = Field(default_factory=list, max_length=3)
    ingredientIds: list[str] = Field(default_factory=list, max_length=5)
    suggestions: list[str] = Field(default_factory=list, max_length=MAX_SUGGESTIONS)
    link: dict[str, str] | None = None

    @model_validator(mode="before")
    @classmethod
    def _warn_unknown_fields(cls, data: Any) -> Any:
        if isinstance(data, dict):
            unknown = set(data) - set(cls.model_fields)
            if unknown:
                logger.warning("顾问模型输出含 schema 之外的字段，已丢弃：%s", sorted(unknown))
        return data

    @field_validator("text")
    @classmethod
    def _text_not_blank(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("text 不能为空")
        return cleaned

    @field_validator("suggestions")
    @classmethod
    def _suggestion_lengths(cls, value: list[str]) -> list[str]:
        cleaned: list[str] = []
        for item in value:
            if not isinstance(item, str):
                raise ValueError("suggestions 必须为字符串数组")
            text = item.strip()
            if not text:
                continue
            if len(text) > 40:
                raise ValueError("单条追问建议不能超过 40 字")
            cleaned.append(text)
        return cleaned[:MAX_SUGGESTIONS]

    @field_validator("link")
    @classmethod
    def _link_shape(cls, value: dict[str, str] | None) -> dict[str, str] | None:
        if value is None:
            return None
        label = str(value.get("label") or "").strip()
        target = str(value.get("to") or "").strip()
        if not label or not target:
            raise ValueError("link 必须同时包含 label 与 to")
        if len(label) > 20:
            raise ValueError("link.label 不能超过 20 字")
        return {"label": label, "to": target}


def load_system_prompt(prompts_dir: Path | None = None) -> str:
    path = (prompts_dir or PROMPTS_DIR) / ADVISOR_PROMPT_FILE
    return path.read_text(encoding="utf-8").strip()


_SYSTEM_PROMPT_CACHE: str | None = None


def system_prompt() -> str:
    global _SYSTEM_PROMPT_CACHE
    if _SYSTEM_PROMPT_CACHE is None:
        _SYSTEM_PROMPT_CACHE = load_system_prompt()
    return _SYSTEM_PROMPT_CACHE


def _normalise_history(history: Sequence[dict[str, Any]] | None) -> list[dict[str, str]]:
    out: list[dict[str, str]] = []
    for item in history or []:
        if not isinstance(item, dict):
            continue
        role = item.get("role")
        text = item.get("text")
        if role not in ("user", "assistant") or not isinstance(text, str) or not text.strip():
            continue
        out.append({"role": role, "text": text.strip()})
    return out


def _trim(value: str, limit: int = 320) -> str:
    return value if len(value) <= limit else value[: limit - 1] + "…"


def build_model_messages(
    text: str,
    history: Sequence[dict[str, Any]] | None,
    available_products: Iterable[Any] | None,
) -> list[dict[str, Any]]:
    """构造发往文本模型的消息：系统提示词 + 最近若干轮上下文 + 本轮结构化输入。"""
    products: list[dict[str, Any]] = []
    for product in available_products or []:
        if not isinstance(product, dict):
            continue
        pid = product.get("id")
        if not isinstance(pid, str) or not pid.strip():
            continue
        entry: dict[str, Any] = {"id": pid}
        for key in ("name", "brand", "category", "descriptor", "price"):
            if product.get(key) is not None:
                entry[key] = product[key]
        if isinstance(product.get("tags"), list):
            entry["tags"] = [str(t) for t in product["tags"][:6]]
        products.append(entry)

    payload = {
        "question": text,
        "available_products": products[:12],
        "allowed_ingredient_ids": sorted(INGREDIENT_IDS),
        "allowed_links": sorted(ALLOWED_LINKS),
    }
    instruction = (
        "请依据系统提示词回答下面的 JSON 输入，并只返回符合输出 schema 的 JSON 对象；"
        "商品与链接只能引用输入白名单内的值。"
    )
    messages: list[dict[str, Any]] = [{"role": "system", "content": system_prompt()}]
    for item in _normalise_history(history)[-MAX_HISTORY_FOR_MODEL:]:
        messages.append({"role": item["role"], "content": item["text"]})
    messages.append({"role": "user", "content": f"{instruction}\n{json.dumps(payload, ensure_ascii=False)}"})
    return messages


def _gateway_ready(gateway: Any) -> bool:
    """没有文本模型配置时不发起调用（避免伪造/无意义的失败调用）。"""
    if gateway is None:
        return False
    probe = getattr(gateway, "is_available", None)
    if callable(probe):
        try:
            return bool(probe("text"))
        except Exception:  # noqa: BLE001 - 自定义网关没有该语义时按可用处理
            logger.warning("顾问网关 is_available 探测失败，按可用处理", exc_info=True)
            return True
    return hasattr(gateway, "complete_text_json")


def gateway_ready(gateway: Any) -> bool:
    """对外暴露的可用性探测（路由层据此决定是否消耗每日配额）。"""
    return _gateway_ready(gateway)


def _allowed_product_ids(available_products: Iterable[Any] | None) -> set[str]:
    ids: set[str] = set()
    for product in available_products or []:
        if isinstance(product, dict) and isinstance(product.get("id"), str):
            pid = str(product["id"]).strip()
            if pid:
                ids.add(pid)
    return ids


def finalise_model_output(
    parsed: AdvisorOutput | dict[str, Any],
    available_products: Iterable[Any] | None,
) -> dict[str, Any]:
    """把模型输出收敛成冻结契约的 ChatMessage，并强制白名单。"""
    output = parsed if isinstance(parsed, AdvisorOutput) else AdvisorOutput.model_validate(parsed)

    allowed_products = _allowed_product_ids(available_products)
    product_ids: list[str] = []
    for pid in output.productIds:
        pid = str(pid).strip()
        if not pid or pid in product_ids:
            continue
        if pid in allowed_products:
            product_ids.append(pid)
        else:
            logger.warning("顾问输出引用了白名单之外的商品 ID，已丢弃：%s", pid)

    ingredient_ids: list[str] = []
    for iid in output.ingredientIds:
        iid = str(iid).strip()
        if iid and iid in INGREDIENT_IDS and iid not in ingredient_ids:
            ingredient_ids.append(iid)

    link: dict[str, str] | None = None
    if output.link:
        target = output.link.get("to", "").strip()
        if target in ALLOWED_LINKS:
            link = {"label": output.link["label"].strip(), "to": target}
        else:
            logger.warning("顾问输出引用了站外或未知链接，已丢弃：%s", target)

    suggestions = output.suggestions or list(ADVISOR_SUGGESTIONS[:3])
    reply: dict[str, Any] = {
        "role": "assistant",
        "text": output.text,
        "productIds": product_ids,
        "ingredientIds": ingredient_ids,
        "suggestions": suggestions,
    }
    if link:
        reply["link"] = link
    return reply


async def build_reply(
    text: str,
    history: Sequence[dict[str, Any]] | None = None,
    gateway: Any | None = None,
    *,
    available_products: Iterable[Any] | None = None,
    user_id: str | None = None,
) -> dict[str, Any]:
    """生成本轮顾问回复（纯函数语义，不读写 Redis、不查库）。

    - ``gateway`` 为 ``AIGateway`` 且文本模型已配置时走真实调用；
    - 其余情况（未配置 / 调用失败 / 输出不合法 / 预算超限）生产环境返回 503，其他环境规则降级，reply 带 ``disclaimer: true``。
    """
    text = (text or "").strip()
    if not text:
        raise ValueError("消息内容不能为空")
    if len(text) > MAX_TEXT_LENGTH:
        raise ValueError(f"单条消息不能超过 {MAX_TEXT_LENGTH} 字")

    if _gateway_ready(gateway):
        messages = build_model_messages(text, history, available_products)
        ctx = CallContext(agent=ADVISOR_AGENT_NAME, step=ADVISOR_STEP, user_id=user_id)
        try:
            parsed, meta = await gateway.complete_text_json(messages, AdvisorOutput.model_validate, ctx)
            reply = finalise_model_output(parsed, available_products)
            logger.info(
                "顾问真实模型回复成功 user_id=%s provider=%s model=%s latency_ms=%s tokens=%s",
                user_id or "anonymous",
                getattr(meta, "provider", None),
                getattr(meta, "model", None),
                getattr(meta, "latency_ms", None),
                getattr(meta, "total_tokens", None),
            )
            return reply
        except Exception as exc:  # noqa: BLE001 - 任何模型侧失败都必须降级而不是 500
            if isinstance(exc, (ValidationError, ValueError)):
                logger.warning("顾问模型输出未通过校验，尝试降级：%s", exc.__class__.__name__)
            else:
                logger.warning(
                    "顾问模型调用失败，尝试降级 code=%s message=%s",
                    getattr(exc, "code", exc.__class__.__name__),
                    exc.__class__.__name__,
                )

    if os.getenv("APP_ENV", "").lower() in {"prod", "production"}:
        raise HTTPException(status_code=503, detail="AI 顾问服务暂不可用，请稍后再试")
    reply = build_rule_reply(text, available_products)
    logger.info(
        "顾问规则降级回复 user_id=%s intent_suggestions=%s",
        user_id or "anonymous",
        reply.get("suggestions"),
    )
    return reply


__all__ = [
    "ADVISOR_AGENT_NAME",
    "ADVISOR_STEP",
    "AdvisorOutput",
    "MAX_TEXT_LENGTH",
    "build_reply",
    "build_model_messages",
    "finalise_model_output",
    "gateway_ready",
    "load_system_prompt",
    "system_prompt",
    "AIGateway",
]
