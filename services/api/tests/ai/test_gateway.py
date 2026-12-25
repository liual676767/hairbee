"""AI Gateway：未配置保护、结构化校验修复、重试、超时、鉴权、备用端点、费用日志。"""
from __future__ import annotations

import secrets

import pytest

from app.ai.errors import (
    AIAuthError,
    AIEmbeddingError,
    AIInvalidOutputError,
    AITimeoutError,
    AIUpstreamError,
    ModelNotConfiguredError,
)
from app.services import telemetry

TEXT_MODEL = "deepseek-v4-flash"


def text_messages() -> list[dict[str, str]]:
    return [
        {"role": "system", "content": "# OrchestratorAgent\n你是测试用规划智能体。"},
        {"role": "user", "content": "{}"},
    ]


def accept_any(data):
    return data


def require_case_summary(data):
    if not isinstance(data, dict) or "case_summary" not in data:
        raise ValueError("缺少 case_summary")
    return data


async def test_unconfigured_models_do_not_call_provider_and_log_unconfigured(runtime_factory, settings_factory, stub):
    rt = runtime_factory(settings_factory(), stub)
    with pytest.raises(ModelNotConfiguredError) as exc_info:
        await rt.gateway.complete_text_json(text_messages(), accept_any)
    assert exc_info.value.code == "MODEL_NOT_CONFIGURED"
    assert "DEEPSEEK_API_KEY" in exc_info.value.message
    with pytest.raises(ModelNotConfiguredError):
        await rt.gateway.embed(["头皮护理"])
    assert stub.requests == []  # 绝不向不存在的服务发请求，更不伪造响应
    calls = telemetry.list_ai_calls(rt.db)
    assert len(calls) == 2
    assert {c["status"] for c in calls} == {"unconfigured"}
    assert all(c["cost_cny"] == 0 and c["total_tokens"] is None for c in calls)
    assert rt.gateway.status_dict()["modes"]["text"] == "unconfigured"


async def test_configured_text_call_logs_usage_and_cost(runtime, stub):
    data, meta = await runtime.gateway.complete_text_json(text_messages(), accept_any)
    assert isinstance(data, dict) and "case_summary" in data
    assert meta.provider == "deepseek" and meta.model == TEXT_MODEL
    assert meta.prompt_tokens == 180 and meta.completion_tokens == 160 and meta.total_tokens == 340
    assert meta.cost_cny > 0 and meta.pricing_configured is True
    assert stub.requests[-1]["auth"] == "Bearer test-text-key"
    calls = telemetry.list_ai_calls(runtime.db)
    assert len(calls) == 1
    call = calls[0]
    assert call["status"] == "success" and call["agent"] is None
    assert call["total_tokens"] == 340 and call["cost_cny"] == pytest.approx(meta.cost_cny)
    # 600k prompt? 180/1e6*2 + 160/1e6*8 = 0.00036 + 0.00128 = 0.00164
    assert meta.cost_cny == pytest.approx(0.00164, abs=1e-9)
    assert "test-text-key" not in str(call)


async def test_503_is_retried_with_backoff_then_succeeds(runtime, stub):
    stub.fail_http[TEXT_MODEL] = 1
    stub.fail_status[TEXT_MODEL] = 503
    data, meta = await runtime.gateway.complete_text_json(text_messages(), accept_any)
    assert "case_summary" in data
    stats = telemetry.get_ai_stats(runtime.db)
    assert stats["totals"]["calls"] == 2
    assert stats["totals"]["success_calls"] == 1
    assert stats["totals"]["error_calls"] == 1
    assert stats["totals"]["avg_latency_ms"] >= 0
    calls = telemetry.list_ai_calls(runtime.db)
    assert {c["status"] for c in calls} == {"success", "error"}
    assert {c["attempt"] for c in calls} == {1, 2}
    assert all(c["error_code"] == "AI_UPSTREAM_ERROR" for c in calls if c["status"] == "error")


async def test_timeout_exhausts_retries_and_logs_each_attempt(runtime_factory, configured_settings, stub):
    cfg = configured_settings.model_copy(update={"text_max_retries": 1})
    rt = runtime_factory(cfg, stub)
    stub.raise_timeout[TEXT_MODEL] = 5
    with pytest.raises(AITimeoutError) as exc_info:
        await rt.gateway.complete_text_json(text_messages(), accept_any)
    assert exc_info.value.code == "AI_TIMEOUT"
    calls = telemetry.list_ai_calls(rt.db)
    assert len(calls) == 2
    assert all(c["status"] == "timeout" and c["error_code"] == "AI_TIMEOUT" for c in calls)
    assert len(stub.requests) == 2


async def test_auth_error_is_not_retried(runtime, stub):
    stub.fail_http[TEXT_MODEL] = 5
    stub.fail_status[TEXT_MODEL] = 401
    with pytest.raises(AIAuthError) as exc_info:
        await runtime.gateway.complete_text_json(text_messages(), accept_any)
    assert exc_info.value.code == "AI_AUTH_FAILED"
    assert len(stub.requests) == 1
    calls = telemetry.list_ai_calls(runtime.db)
    assert len(calls) == 1 and calls[0]["status"] == "auth_error"


async def test_fallback_endpoint_serves_after_primary_exhausted(runtime_factory, configured_settings, stub):
    # 备用端点密钥运行时随机生成（不写入源码），断言时用同一个变量比对
    fallback_key = "fb-" + secrets.token_hex(6)
    cfg = configured_settings.model_copy(
        update={
            "text_max_retries": 1,
            "text_fallback_model": "deepseek-chat",
            "text_fallback_base_url": "https://stub-fallback.local/v1",
            "text_fallback_api_key": fallback_key,
        }
    )
    rt = runtime_factory(cfg, stub)
    status = rt.gateway.status_dict()
    text_status = next(p for p in status["providers"] if p["modality"] == "text")
    assert text_status["fallback_configured"] is True and text_status["fallback_model"] == "deepseek-chat"
    stub.fail_http[TEXT_MODEL] = 10
    data, meta = await rt.gateway.complete_text_json(text_messages(), accept_any)
    assert "case_summary" in data
    assert meta.provider == "text-fallback" and meta.model == "deepseek-chat" and meta.is_fallback is True
    assert [r["model"] for r in stub.requests] == [TEXT_MODEL, TEXT_MODEL, "deepseek-chat"]
    assert stub.requests[-1]["auth"] == f"Bearer {fallback_key}"
    stats = telemetry.get_ai_stats(rt.db)["totals"]
    assert stats["calls"] == 3 and stats["fallback_calls"] == 1 and stats["success_calls"] == 1


async def test_invalid_json_is_repaired_once_and_both_calls_are_billed(runtime, stub):
    stub.bad_schema_first["orchestrator"] = 1
    data, meta = await runtime.gateway.complete_text_json(text_messages(), require_case_summary)
    assert "case_summary" in data
    assert meta.repairs == 1
    calls = telemetry.list_ai_calls(runtime.db)
    assert len(calls) == 2
    assert {c["status"] for c in calls} == {"invalid_output", "success"}
    assert sorted(c["total_tokens"] for c in calls) == [110, 340]
    assert all(c["cost_cny"] > 0 for c in calls)
    # 第十阶段：CompletionMeta 聚合本次结构化补全内全部尝试（含校验失败后的修复重试）的用量与费用
    assert meta.cost_cny == pytest.approx(0.00192, abs=1e-9)
    assert meta.total_tokens == 450
    stats = telemetry.get_ai_stats(runtime.db)["totals"]
    assert stats["calls"] == 2 and stats["success_calls"] == 1 and stats["invalid_output_calls"] == 1
    assert stats["total_tokens"] == 450
    # 110 tokens：100/1e6*2 + 10/1e6*8 = 0.00028；两次合计 0.00192
    assert stats["cost_cny"] == pytest.approx(0.00192, abs=1e-8)


async def test_invalid_output_exhausts_repair_budget(runtime, stub):
    stub.always_invalid.add("orchestrator")
    with pytest.raises(AIInvalidOutputError) as exc_info:
        await runtime.gateway.complete_text_json(text_messages(), require_case_summary)
    assert exc_info.value.code == "AI_INVALID_OUTPUT"
    # validation_max_retries=1 -> 首次 + 1 次修复 = 2 次真实调用
    assert len(stub.requests) == 2
    calls = telemetry.list_ai_calls(runtime.db)
    assert len(calls) == 2 and all(c["status"] == "invalid_output" for c in calls)
    assert all(c["total_tokens"] == 140 for c in calls)  # stub invalid content: 120 + 20


async def test_5xx_exhausts_retries_and_raises_upstream_error(runtime, stub):
    stub.fail_http[TEXT_MODEL] = 10
    stub.fail_status[TEXT_MODEL] = 502
    with pytest.raises(AIUpstreamError) as exc_info:
        await runtime.gateway.complete_text_json(text_messages(), accept_any)
    assert exc_info.value.code == "AI_UPSTREAM_ERROR"
    assert len(stub.requests) == 3  # 1 + max_retries(2)
    stats = telemetry.get_ai_stats(runtime.db)["totals"]
    assert stats["success_calls"] == 0 and stats["error_calls"] == 3


async def test_embedding_success_and_invalid_vector_logging(runtime, stub):
    result = await runtime.gateway.embed(["头皮出油怎么办", "头屑瘙痒护理"])
    assert len(result.vectors) == 2 and len(result.vectors[0]) == 12
    assert result.meta.provider == "embedding" and result.meta.total_tokens == 24
    assert result.meta.cost_cny > 0
    assert stub.requests[-1]["path"] == "/v1/embeddings"

    stub.embed_invalid = True
    with pytest.raises(AIEmbeddingError) as exc_info:
        await runtime.gateway.embed(["测试"])
    assert exc_info.value.code == "AI_EMBEDDING_INVALID"
    calls = telemetry.list_ai_calls(runtime.db)
    invalid = [c for c in calls if c["status"] == "invalid_response"]
    assert len(invalid) == 1 and invalid[0]["modality"] == "embedding"


async def test_unpriced_model_records_zero_cost_and_flag(runtime_factory, configured_settings, stub):
    cfg = configured_settings.model_copy(update={"text_model": "custom-unpriced-model"})
    rt = runtime_factory(cfg, stub)
    _data, meta = await rt.gateway.complete_text_json(text_messages(), accept_any)
    assert meta.model == "custom-unpriced-model"
    assert meta.cost_cny == 0.0 and meta.pricing_configured is False
    stats = telemetry.get_ai_stats(rt.db)["totals"]
    assert stats["calls"] == 1 and stats["priced_calls"] == 0 and stats["usage_reported_calls"] == 1
