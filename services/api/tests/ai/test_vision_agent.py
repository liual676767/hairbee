"""VisionAgent 测试：独立视觉模型接入、图像不落日志、photo_id 对齐校验、失败日志。"""
from __future__ import annotations

import pytest

from app.ai.agents import VisionAgent
from app.ai.contracts import VisionInput, VisionOutput
from app.ai.errors import AIUpstreamError
from app.config import PROMPTS_DIR
from app.services import telemetry
from tests.ai.factories import image_data_urls, seed_analysis, vision_input, vision_obj

VISION_MODEL = "qwen-vl-max"


def test_vision_prompt_is_independent():
    text = (PROMPTS_DIR / "vision.md").read_text(encoding="utf-8")
    assert "# VisionAgent" in text
    assert "不诊断任何疾病" in text and "overall_usable" in text
    assert VisionAgent.prompt_file == "vision.md"


def test_validator_rejects_wrong_photo_id_and_inconsistent_overall():
    inp = vision_input()
    validate = VisionAgent.make_validator(inp)
    valid = vision_obj().model_dump(mode="json")

    wrong_id = {**valid, "photos": [{**valid["photos"][0], "photo_id": "photo-999"}, valid["photos"][1]]}
    with pytest.raises(ValueError, match="photo_id"):
        validate(wrong_id)

    all_poor = {
        **valid,
        "photos": [
            {**p, "usable": False, "quality": "poor"} for p in valid["photos"]
        ],
        "overall_usable": True,
    }
    with pytest.raises(ValueError, match="overall_usable"):
        validate(all_poor)

    usable_false_but_poor_ok = {
        **valid,
        "overall_usable": False,
        "photos": [{**valid["photos"][0], "usable": False}, valid["photos"][1]],
    }
    with pytest.raises(ValueError, match="overall_usable"):
        validate(usable_false_but_poor_ok)


async def test_vision_success_uses_vision_provider_and_never_logs_base64(runtime, stub):
    aid = seed_analysis(runtime)
    inp = vision_input()
    urls = image_data_urls(["photo-1", "photo-2"])
    out, meta = await runtime.vision.run(aid, inp, urls)
    assert isinstance(out, VisionOutput)
    assert [p.photo_id for p in out.photos] == ["photo-1", "photo-2"]
    assert out.overall_usable is True and 0 <= out.confidence <= 1
    assert meta.provider == "vision" and meta.model == VISION_MODEL
    assert stub.requests[-1]["model"] == VISION_MODEL
    assert stub.requests[-1]["auth"] == "Bearer test-vision-key"

    runs = telemetry.list_runs(runtime.db, aid)
    assert len(runs) == 1
    run = runs[0]
    assert run["agent"] == "VisionAgent" and run["step"] == "vision_analysis"
    assert run["status"] == "success" and run["model"] == VISION_MODEL
    assert run["input"]["photos"][0]["photo_id"] == "photo-1"
    # 运行日志不保存任何图像 Base64 / data URL
    assert "data:image" not in str(run["input"]) and "base64" not in str(run["input"])
    assert "data:image" not in str(run["output"])

    calls = telemetry.list_ai_calls(runtime.db, aid)
    assert len(calls) == 1
    assert calls[0]["agent"] == "VisionAgent" and calls[0]["modality"] == "vision"
    # 视觉调用费按 qwen-vl-max 计价：420/1e6*3 + 180/1e6*9 = 0.00288
    assert meta.cost_cny == pytest.approx(0.00288, abs=1e-9)


async def test_vision_failure_is_logged(runtime, stub):
    aid = seed_analysis(runtime)
    stub.fail_http[VISION_MODEL] = 10
    stub.fail_status[VISION_MODEL] = 500
    with pytest.raises(AIUpstreamError):
        await runtime.vision.run(aid, vision_input(), image_data_urls())
    runs = telemetry.list_runs(runtime.db, aid)
    assert len(runs) == 1 and runs[0]["status"] == "failed" and runs[0]["error_code"] == "AI_UPSTREAM_ERROR"
    calls = telemetry.list_ai_calls(runtime.db, aid)
    # 1 次 + vision_max_retries(1) 次
    assert len(calls) == 2 and all(c["status"] == "error" for c in calls)


async def test_missing_image_payload_raises_before_model_call(runtime, stub):
    aid = seed_analysis(runtime)
    with pytest.raises(ValueError, match="缺少照片图像数据"):
        await runtime.vision.run(aid, vision_input(), {"photo-1": image_data_urls()["photo-1"]})
    assert stub.requests == []
    assert telemetry.list_ai_calls(runtime.db, aid) == []
