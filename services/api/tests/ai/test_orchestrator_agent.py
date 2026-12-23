"""OrchestratorAgent 测试：独立提示词、输入输出契约、日志、失败处理。"""
from __future__ import annotations

from pathlib import Path

import pytest
from pydantic import ValidationError

from app.ai.agents import OrchestratorAgent
from app.ai.contracts import OrchestratorInput, OrchestratorOutput
from app.ai.errors import AIUpstreamError
from app.config import PROMPTS_DIR
from app.services import telemetry
from tests.ai.factories import default_questionnaire, orch_input, plan_obj, seed_analysis

TEXT_MODEL = "deepseek-v4-flash"


def test_prompt_file_is_independent_and_loaded():
    path = PROMPTS_DIR / "orchestrator.md"
    assert path.is_file()
    text = path.read_text(encoding="utf-8")
    assert "# OrchestratorAgent" in text and "stage_guidance" in text and "只返回一个 JSON 对象" in text
    assert OrchestratorAgent.prompt_file == "orchestrator.md"


def test_output_contract_requires_all_four_stages_once():
    valid = plan_obj().model_dump(mode="json")
    assert [s["key"] for s in valid["stage_guidance"]] == ["vision", "profile", "recommendation", "content"]
    duplicated = {**valid, "stage_guidance": [valid["stage_guidance"][0]] * 4}
    with pytest.raises(ValidationError):
        OrchestratorOutput.model_validate(duplicated)
    extra_field = {**valid, "unexpected": "x"}
    with pytest.raises(ValidationError):
        OrchestratorOutput.model_validate(extra_field)


async def test_orchestrator_success_writes_run_and_call_logs(runtime):
    aid = seed_analysis(runtime)
    inp = orch_input()
    out, meta = await runtime.orchestrator.run(aid, inp)
    assert isinstance(out, OrchestratorOutput)
    assert len(out.stage_guidance) == 4
    assert meta.model == TEXT_MODEL and meta.provider == "deepseek" and meta.repairs == 0
    runs = telemetry.list_runs(runtime.db, aid)
    assert len(runs) == 1
    run = runs[0]
    assert run["agent"] == "OrchestratorAgent" and run["step"] == "planning"
    assert run["status"] == "success" and run["attempt"] == 1
    assert run["prompt_version"] == "1.0.0" and len(run["prompt_hash"]) == 16
    assert run["provider"] == "deepseek" and run["model"] == TEXT_MODEL
    assert run["input"]["photos"][0]["view_type"] == "top"
    assert run["output"]["case_summary"] == out.case_summary
    calls = telemetry.list_ai_calls(runtime.db, aid)
    assert len(calls) == 1 and calls[0]["agent"] == "OrchestratorAgent" and calls[0]["step"] == "planning"
    assert calls[0]["status"] == "success" and calls[0]["modality"] == "text"


async def test_orchestrator_plan_reflects_warning_signs(runtime):
    aid = seed_analysis(runtime)
    q = default_questionnaire(
        warning_signs=["sudden_patchy_loss"],
        hair_loss="over_100",
        hair_loss_duration="under_3_months",
        thinning_areas=["crown"],
    )
    out, _ = await runtime.orchestrator.run(aid, orch_input(q))
    assert out.risk_alerts, "存在风险信号时计划必须包含 risk_alerts"
    assert any(("评估" in s or "就医" in s) for s in out.safety_notes)


async def test_orchestrator_failure_is_logged_and_raises(runtime, stub):
    aid = seed_analysis(runtime)
    stub.fail_http[TEXT_MODEL] = 10
    stub.fail_status[TEXT_MODEL] = 503
    with pytest.raises(AIUpstreamError):
        await runtime.orchestrator.run(aid, orch_input())
    runs = telemetry.list_runs(runtime.db, aid)
    assert len(runs) == 1
    assert runs[0]["status"] == "failed" and runs[0]["error_code"] == "AI_UPSTREAM_ERROR"
    assert runs[0]["output"] is None and runs[0]["latency_ms"] is not None
    calls = telemetry.list_ai_calls(runtime.db, aid)
    assert len(calls) == 3 and all(c["status"] == "error" for c in calls)
