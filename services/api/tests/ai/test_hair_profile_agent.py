"""HairProfileAgent 测试：档案契约、安全升级规则、照片不可用约束、日志。"""
from __future__ import annotations

import copy

import pytest
from pydantic import ValidationError

from app.ai.agents import HairProfileAgent
from app.ai.contracts import HairProfileInput, HairProfileOutput, VisionOutput
from app.ai.errors import AIUpstreamError
from app.config import PROMPTS_DIR
from app.services import telemetry
from tests.ai.factories import (
    default_questionnaire,
    plan_obj,
    profile_input,
    profile_obj,
    seed_analysis,
    vision_obj,
)
from tests.ai.stub_provider import _profile_output

TEXT_MODEL = "deepseek-v4-flash"


def test_profile_prompt_is_independent():
    text = (PROMPTS_DIR / "hair_profile.md").read_text(encoding="utf-8")
    assert "# HairProfileAgent" in text
    assert "professional_advice_needed" in text and "不做疾病诊断" in text


def test_output_contract_length_and_extra_field():
    valid = profile_obj().model_dump(mode="json")
    with pytest.raises(ValidationError):
        HairProfileOutput.model_validate({**valid, "hack": 1})
    with pytest.raises(ValidationError):
        HairProfileOutput.model_validate({**valid, "key_findings": ["只有一条"]})
    with pytest.raises(ValidationError):
        HairProfileOutput.model_validate({**valid, "oiliness_score": 9})


def test_safety_validator_forces_professional_advice_and_risk():
    q = default_questionnaire(
        warning_signs=["sudden_patchy_loss"],
        hair_loss="over_100",
        hair_loss_duration="under_3_months",
        thinning_areas=["crown"],
    )
    inp = HairProfileInput(questionnaire=q, plan=plan_obj(q), vision=vision_obj())
    validate = HairProfileAgent.make_validator(inp)
    payload = {
        "questionnaire": q.model_dump(mode="json"),
        "vision": inp.vision.model_dump(mode="json"),
        "plan": inp.plan.model_dump(mode="json"),
    }
    valid = _profile_output(payload)
    assert valid["professional_advice_needed"] is True and valid["hair_loss_risk"] == "high"
    assert validate(valid).professional_advice_needed is True

    no_advice = copy.deepcopy(valid)
    no_advice["professional_advice_needed"] = False
    with pytest.raises(ValueError, match="professional_advice_needed"):
        validate(no_advice)

    low_risk = copy.deepcopy(valid)
    low_risk["hair_loss_risk"] = "low"
    with pytest.raises(ValueError, match="hair_loss_risk"):
        validate(low_risk)


def test_safety_validator_requires_escalation_for_severe_dandruff_and_special_conditions():
    for overrides in (
        {"dandruff": "severe"},
        {"special_conditions": ["pregnancy"]},
        {"hair_loss": "50_to_100", "hair_loss_duration": "over_1_year", "thinning_areas": ["parting"]},
    ):
        q = default_questionnaire(**overrides)
        if overrides.get("hair_loss") == "50_to_100":
            pass
        inp = HairProfileInput(questionnaire=q, plan=plan_obj(q), vision=vision_obj())
        validate = HairProfileAgent.make_validator(inp)
        payload = {
            "questionnaire": q.model_dump(mode="json"),
            "vision": inp.vision.model_dump(mode="json"),
            "plan": inp.plan.model_dump(mode="json"),
        }
        valid = _profile_output(payload)
        assert valid["professional_advice_needed"] is True
        valid["professional_advice_needed"] = False
        with pytest.raises(ValueError):
            validate(valid)


def test_validator_enforces_unusable_photo_limits():
    q = default_questionnaire()
    base_vision = vision_obj().model_dump(mode="json")
    unusable_vision = {
        **base_vision,
        "overall_usable": False,
        "scalp_visibility": "obstructed",
        "hair_density_appearance": "cannot_determine",
        "photos": [{**p, "usable": False, "quality": "poor"} for p in base_vision["photos"]],
    }
    inp = HairProfileInput(questionnaire=q, plan=plan_obj(q), vision=VisionOutput.model_validate(unusable_vision))
    validate = HairProfileAgent.make_validator(inp)
    payload = {
        "questionnaire": q.model_dump(mode="json"),
        "vision": unusable_vision,
        "plan": inp.plan.model_dump(mode="json"),
    }
    valid = _profile_output(payload)
    assert valid["confidence"] <= 0.6 and len(valid["information_gaps"]) >= 1
    validate(valid)  # 合规输出可通过

    overconfident = {**valid, "confidence": 0.9}
    with pytest.raises(ValueError, match="confidence"):
        validate(overconfident)
    no_gaps = {**valid, "information_gaps": []}
    with pytest.raises(ValueError, match="information_gaps"):
        validate(no_gaps)


async def test_profile_success_writes_log_and_call(runtime):
    aid = seed_analysis(runtime)
    out, meta = await runtime.hair_profile.run(aid, profile_input())
    assert isinstance(out, HairProfileOutput)
    assert out.professional_advice_needed is False
    assert meta.provider == "deepseek" and meta.model == TEXT_MODEL
    runs = telemetry.list_runs(runtime.db, aid)
    assert len(runs) == 1
    run = runs[0]
    assert run["agent"] == "HairProfileAgent" and run["step"] == "profile_building"
    assert run["status"] == "success"
    assert run["input"]["questionnaire"]["care_goals"] == ["oil_control", "volume"]
    assert run["output"]["scalp_type"] == out.scalp_type
    calls = telemetry.list_ai_calls(runtime.db, aid)
    assert len(calls) == 1 and calls[0]["agent"] == "HairProfileAgent" and calls[0]["status"] == "success"


async def test_profile_failure_is_logged(runtime, stub):
    aid = seed_analysis(runtime)
    stub.fail_http[TEXT_MODEL] = 10
    with pytest.raises(AIUpstreamError):
        await runtime.hair_profile.run(aid, profile_input())
    runs = telemetry.list_runs(runtime.db, aid)
    assert len(runs) == 1 and runs[0]["agent"] == "HairProfileAgent" and runs[0]["status"] == "failed"
    assert runs[0]["error_code"] == "AI_UPSTREAM_ERROR"
