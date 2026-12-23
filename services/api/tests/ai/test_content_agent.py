"""ContentAgent 测试：7 日结构契约、日志、失败处理与五智能体独立性。"""
from __future__ import annotations

import copy

import pytest
from pydantic import ValidationError

from app.ai.agents import (
    ContentAgent,
    HairProfileAgent,
    OrchestratorAgent,
    RecommendationAgent,
    VisionAgent,
)
from app.ai.contracts import ContentOutput
from app.ai.errors import AIUpstreamError
from app.config import PROMPTS_DIR
from app.services import telemetry
from tests.ai.factories import content_input, content_obj, seed_analysis

TEXT_MODEL = "deepseek-v4-flash"


def test_content_prompt_is_independent():
    text = (PROMPTS_DIR / "content.md").read_text(encoding="utf-8")
    assert "# ContentAgent" in text
    assert "seven_day_plan" in text and "恰好 7 项" in text
    assert ContentAgent.prompt_file == "content.md"


def test_five_agents_have_distinct_prompt_files_and_hashes():
    classes = [OrchestratorAgent, VisionAgent, HairProfileAgent, RecommendationAgent, ContentAgent]
    assert len({c.name for c in classes}) == 5
    assert len({c.prompt_file for c in classes}) == 5
    hashes = set()
    for cls in classes:
        path = PROMPTS_DIR / cls.prompt_file
        assert path.is_file()
        text = path.read_text(encoding="utf-8")
        assert f"# {cls.name}" in text[:120]
        assert "只返回一个 JSON 对象" in text
        hashes.add(text[:120])
    assert len(hashes) == 5


def test_content_contract_requires_exactly_days_one_to_seven():
    valid = content_obj().model_dump(mode="json")
    assert [d["day"] for d in valid["seven_day_plan"]] == [1, 2, 3, 4, 5, 6, 7]

    missing_day = copy.deepcopy(valid)
    missing_day["seven_day_plan"] = missing_day["seven_day_plan"][:6]
    with pytest.raises(ValidationError):
        ContentOutput.model_validate(missing_day)

    swapped = copy.deepcopy(valid)
    swapped["seven_day_plan"][0], swapped["seven_day_plan"][1] = (
        swapped["seven_day_plan"][1],
        swapped["seven_day_plan"][0],
    )
    with pytest.raises(ValidationError):
        ContentOutput.model_validate(swapped)

    too_many_myths = copy.deepcopy(valid)
    too_many_myths["myth_busters"] = too_many_myths["myth_busters"] * 3
    with pytest.raises(ValidationError):
        ContentOutput.model_validate(too_many_myths)

    with pytest.raises(ValidationError):
        ContentOutput.model_validate({**valid, "extra_key": "not allowed"})


async def test_content_success_logs_and_uses_text_model(runtime):
    aid = seed_analysis(runtime)
    out, meta = await runtime.content.run(aid, content_input())
    assert isinstance(out, ContentOutput)
    assert len(out.seven_day_plan) == 7 and [d.day for d in out.seven_day_plan] == list(range(1, 8))
    assert 2 <= len(out.myth_busters) <= 4 and 3 <= len(out.key_takeaways) <= 5
    assert meta.provider == "deepseek" and meta.model == TEXT_MODEL
    runs = telemetry.list_runs(runtime.db, aid)
    assert len(runs) == 1
    run = runs[0]
    assert run["agent"] == "ContentAgent" and run["step"] == "content_generating"
    assert run["status"] == "success"
    assert run["input"]["routine_preference"] == "moderate"
    assert run["output"]["headline"] == out.headline
    calls = telemetry.list_ai_calls(runtime.db, aid)
    assert len(calls) == 1 and calls[0]["agent"] == "ContentAgent" and calls[0]["status"] == "success"


async def test_content_failure_is_logged(runtime, stub):
    aid = seed_analysis(runtime)
    stub.fail_http[TEXT_MODEL] = 10
    with pytest.raises(AIUpstreamError):
        await runtime.content.run(aid, content_input())
    runs = telemetry.list_runs(runtime.db, aid)
    assert len(runs) == 1 and runs[0]["agent"] == "ContentAgent" and runs[0]["status"] == "failed"
    assert runs[0]["error_code"] == "AI_UPSTREAM_ERROR"
    assert runs[0]["output"] is None
