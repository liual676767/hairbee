"""RecommendationAgent 测试：知识引用约束、流程顺序契约、日志与失败处理。"""
from __future__ import annotations

import copy

import pytest
from pydantic import ValidationError

from app.ai.agents import RecommendationAgent
from app.ai.contracts import RecommendationOutput
from app.ai.errors import AIUpstreamError
from app.config import PROMPTS_DIR
from app.services import telemetry
from tests.ai.factories import rec_input, rec_obj, seed_analysis

TEXT_MODEL = "deepseek-v4-flash"


def test_recommendation_prompt_is_independent():
    text = (PROMPTS_DIR / "recommendation.md").read_text(encoding="utf-8")
    assert "# RecommendationAgent" in text
    assert "knowledge_used" in text and "不得编造知识 id" in text
    assert "不推荐处方药" in text


def test_validator_rejects_unknown_or_duplicate_knowledge_ids_and_bad_order():
    inp = rec_input()
    validate = RecommendationAgent.make_validator(inp)
    valid = rec_obj().model_dump(mode="json")
    allowed = {k.id for k in inp.knowledge_context}
    assert set(valid["knowledge_used"]) <= allowed

    unknown = copy.deepcopy(valid)
    unknown["knowledge_used"] = ["fabricated-doc-id"]
    with pytest.raises(ValueError, match="未提供的知识 id"):
        validate(unknown)

    duplicate = copy.deepcopy(valid)
    duplicate["knowledge_used"] = [valid["knowledge_used"][0], valid["knowledge_used"][0]]
    with pytest.raises(ValueError, match="不得重复"):
        validate(duplicate)

    with pytest.raises(ValidationError):
        RecommendationOutput.model_validate({**valid, "knowledge_used": []})
    bad_order = copy.deepcopy(valid)
    bad_order["routine"][0]["order"] = 2
    bad_order["routine"][1]["order"] = 2
    with pytest.raises(ValidationError):
        RecommendationOutput.model_validate(bad_order)


async def test_recommendation_success_logs_prompt_input_and_call(runtime):
    aid = seed_analysis(runtime)
    inp = rec_input()
    out, meta = await runtime.recommendation.run(aid, inp)
    assert isinstance(out, RecommendationOutput)
    assert 4 <= len(out.routine) <= 8
    assert [s.order for s in out.routine] == list(range(1, len(out.routine) + 1))
    assert set(out.knowledge_used) <= {k.id for k in inp.knowledge_context}
    assert meta.model == TEXT_MODEL and meta.provider == "deepseek"
    runs = telemetry.list_runs(runtime.db, aid)
    assert len(runs) == 1
    run = runs[0]
    assert run["agent"] == "RecommendationAgent" and run["step"] == "recommending"
    assert run["status"] == "success"
    assert [k["id"] for k in run["input"]["knowledge_context"]] == [k.id for k in inp.knowledge_context]
    assert run["input"]["vision_summary"]["overall_usable"] is True
    assert run["output"]["strategy_summary"] == out.strategy_summary
    calls = telemetry.list_ai_calls(runtime.db, aid)
    assert len(calls) == 1 and calls[0]["agent"] == "RecommendationAgent" and calls[0]["status"] == "success"


async def test_recommendation_failure_is_logged(runtime, stub):
    aid = seed_analysis(runtime)
    stub.fail_http[TEXT_MODEL] = 10
    with pytest.raises(AIUpstreamError):
        await runtime.recommendation.run(aid, rec_input())
    runs = telemetry.list_runs(runtime.db, aid)
    assert len(runs) == 1 and runs[0]["agent"] == "RecommendationAgent" and runs[0]["status"] == "failed"
    assert runs[0]["error_code"] == "AI_UPSTREAM_ERROR"
