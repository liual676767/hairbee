"""生产模型调用前的授权复核、预算预留与生成内容约束。"""
from __future__ import annotations

import os
import json
import re
from datetime import datetime, timezone
from decimal import Decimal, ROUND_CEILING

from .errors import AIBudgetExceededError, AIAuthError, AIRateLimitError


def production() -> bool:
    return os.getenv("APP_ENV", "").strip().lower() in {"prod", "production"}


def validate_claims(data, *, text_only=False):
    body = json.dumps(data, ensure_ascii=False)
    if re.search(r"(?:含水率|毛囊数量|皮脂|激素水平|毛囊活性|脱发等级).{0,8}[0-9一二三四五六七八九十]|确诊为|保证治愈|百分百有效", body):
        raise ValueError("输出含无依据的测量结果或医疗断言")
    if text_only and re.search(r"(?:图片|照片|图像|视觉).{0,6}(?:显示|可见|证实|观察到)|从图中|根据照片判断", body):
        raise ValueError("没有视觉证据，禁止输出照片判断")


# 按每次 HTTP 尝试预留单次上限。超时、取消和重试均不释放，避免未知账单被误报为零。
_RESERVE = """
local spent = tonumber(redis.call('get', KEYS[1]) or '0')
local used = tonumber(redis.call('get', KEYS[2]) or '0')
if spent + tonumber(ARGV[1]) > tonumber(ARGV[2]) then return -1 end
if used >= tonumber(ARGV[3]) then return -2 end
redis.call('incrby', KEYS[1], ARGV[1])
redis.call('expire', KEYS[1], 172800)
redis.call('incr', KEYS[2])
redis.call('expire', KEYS[2], 172800)
return 1
"""


def reserve(settings, client, context, endpoint):
    from sqlalchemy import select
    from app.integration.ai_access import assert_sensitive_consent
    from app.integration.analysis_router import _engine
    from app.integration.models import AnalysisLink

    if not endpoint.base_url.lower().startswith("https://"):
        raise AIAuthError("正式模型端点必须使用 HTTPS")
    try:
        limit = int(Decimal(os.getenv("AI_DAILY_BUDGET_CNY", "0")) * 1000000)
        unit = int((Decimal(str(settings.ai_budget_per_call_cny)) * 1000000).to_integral_value(rounding=ROUND_CEILING))
        calls = int(os.getenv("AI_DAILY_USER_CALLS", "25"))
        if unit <= 0 or limit < unit or calls <= 0:
            raise AIBudgetExceededError("每日预算或用户配额未开启")
        if endpoint.model not in settings.pricing:
            raise AIBudgetExceededError("请先配置模型单价")
        owner = context.user_id
        if context.analysis_id:
            with _engine().connect() as conn:
                owner = conn.scalar(select(AnalysisLink.user_id).where(AnalysisLink.analysis_id == context.analysis_id))
        if not owner:
            raise AIAuthError("无法确认模型请求归属")
        assert_sensitive_consent(owner)
        day = datetime.now(timezone.utc).date().isoformat()
        key = f"{settings.redis_key_prefix}:ai:budget:{day}"
        result = client.eval(_RESERVE, 2, key, f"{key}:user:{owner}", unit, limit, calls)
    except (AIAuthError, AIBudgetExceededError):
        raise
    except Exception:
        raise AIAuthError("授权或预算校验不可用，已停止模型请求") from None
    if result == -2:
        raise AIRateLimitError("用户每日模型请求次数已达上限")
    if result != 1:
        raise AIBudgetExceededError("每日模型预算已用完")
