"""状态机与本地照片质检单元测试。"""
from __future__ import annotations

import io

import pytest
from PIL import Image

from app.config import Settings
from app.domain.quality import PhotoDecodeError, inspect_and_sanitize
from app.domain.state_machine import (
    STATE_PROGRESS,
    AnalysisState,
    StateEvent,
    StateTransitionError,
    allowed_targets,
    assert_transition,
)
from app.errors import ServiceError
from app.services.cache import CacheService


def test_state_machine_happy_path_and_blocked_path_are_explicit():
    path = [
        (AnalysisState.READY, StateEvent.START, AnalysisState.QUEUED),
        (AnalysisState.READY, StateEvent.START, AnalysisState.BLOCKED_CONFIG),
        (AnalysisState.QUEUED, StateEvent.STAGE_PLAN, AnalysisState.PLANNING),
        (AnalysisState.PLANNING, StateEvent.STAGE_VISION, AnalysisState.VISION_ANALYSIS),
        (AnalysisState.VISION_ANALYSIS, StateEvent.STAGE_PROFILE, AnalysisState.PROFILE_BUILDING),
        (AnalysisState.PROFILE_BUILDING, StateEvent.STAGE_RECOMMEND, AnalysisState.RECOMMENDING),
        (AnalysisState.RECOMMENDING, StateEvent.STAGE_CONTENT, AnalysisState.CONTENT_GENERATING),
        (AnalysisState.CONTENT_GENERATING, StateEvent.STAGE_COMPLETE, AnalysisState.COMPLETED),
        (AnalysisState.CONTENT_GENERATING, StateEvent.STAGE_COMPLETE, AnalysisState.COMPLETED_DEGRADED),
        (AnalysisState.BLOCKED_CONFIG, StateEvent.RETRY, AnalysisState.QUEUED),
        (AnalysisState.FAILED, StateEvent.RETRY, AnalysisState.QUEUED),
        (AnalysisState.FAILED, StateEvent.RETRY, AnalysisState.BLOCKED_CONFIG),
        (AnalysisState.PLANNING, StateEvent.FAIL, AnalysisState.FAILED),
    ]
    for src, event, dst in path:
        assert_target = allowed_targets(src, event)
        assert dst in assert_target, f"{src} --{event}--> {dst} 应被允许"
        assert_transition(src, event, dst)


def test_invalid_transitions_are_rejected():
    for src, event, dst in [
        (AnalysisState.DRAFT, StateEvent.START, AnalysisState.QUEUED),
        (AnalysisState.READY, StateEvent.STAGE_VISION, AnalysisState.VISION_ANALYSIS),
        (AnalysisState.PLANNING, StateEvent.STAGE_PROFILE, AnalysisState.PROFILE_BUILDING),
        (AnalysisState.COMPLETED, StateEvent.FAIL, AnalysisState.FAILED),
        (AnalysisState.BLOCKED_CONFIG, StateEvent.START, AnalysisState.QUEUED),
        (AnalysisState.DRAFT, StateEvent.FAIL, AnalysisState.FAILED),
    ]:
        with pytest.raises(StateTransitionError):
            assert_transition(src, event, dst)


def test_progress_percent_is_defined_for_all_states():
    for state in AnalysisState:
        assert state in STATE_PROGRESS
        assert 0 <= STATE_PROGRESS[state] <= 100
    assert STATE_PROGRESS[AnalysisState.BLOCKED_CONFIG] < STATE_PROGRESS[AnalysisState.PLANNING]
    assert STATE_PROGRESS[AnalysisState.COMPLETED] == 100
    assert STATE_PROGRESS[AnalysisState.COMPLETED_DEGRADED] == 100


def test_quality_accepts_sharp_photo_and_reencodes_without_metadata(photo_bytes):
    raw = photo_bytes(seed=11)
    result = inspect_and_sanitize(raw, Settings(_env_file=None), "image/jpeg")
    assert result.passed is True and result.status == "pass"
    assert result.quality["is_ai_result"] is False
    assert result.quality["method"] == "pillow-laplacian-variance"
    assert result.quality["metrics"]["sharpness"] > 65
    assert result.quality["issues"] == []
    assert result.data[:3] == b"\xff\xd8\xff"
    img = Image.open(io.BytesIO(result.data))
    assert img.size == (900, 1200)
    assert len(img.getexif()) == 0  # 重编码去除 EXIF / 定位等隐私元数据


def test_quality_rejects_blur_dark_and_low_resolution(photo_bytes):
    cfg = Settings(_env_file=None)
    blurred = inspect_and_sanitize(photo_bytes(blur=6.0), cfg, "image/jpeg")
    assert blurred.status == "fail" and blurred.passed is False
    assert any(i["code"] == "SHARPNESS" and i["severity"] == "fail" for i in blurred.quality["issues"])

    dark = inspect_and_sanitize(photo_bytes(dark=True), cfg, "image/jpeg")
    assert dark.status == "fail"
    assert any(i["code"] == "BRIGHTNESS" and i["severity"] == "fail" for i in dark.quality["issues"])

    small = inspect_and_sanitize(photo_bytes(size=(300, 300)), cfg, "image/jpeg")
    assert small.status == "fail"
    assert any(i["code"] == "RESOLUTION" for i in small.quality["issues"])


def test_quality_rejects_invalid_or_unsupported_files(photo_bytes):
    cfg = Settings(_env_file=None)
    with pytest.raises(PhotoDecodeError):
        inspect_and_sanitize(b"not an image at all", cfg, "image/jpeg")
    png = photo_bytes(fmt="PNG")
    with pytest.raises(ServiceError) as exc_info:
        inspect_and_sanitize(png, cfg, "image/gif")
    assert exc_info.value.code == "PHOTO_TYPE_UNSUPPORTED"
    # 伪装成 jpg 的 GIF 头
    with pytest.raises(PhotoDecodeError):
        inspect_and_sanitize(b"GIF89a" + b"0" * 100, cfg, "image/jpeg")


def test_cache_service_degrades_without_raising(settings_factory):
    cache = CacheService(settings_factory(redis_url="redis://127.0.0.1:6399/0"))
    assert cache.ping() is False
    assert cache.get_json("absent") is None
    assert cache.set_json("k", {"v": 1}, ttl=5) is False
    cache.delete("k")  # 不抛异常
    assert cache.last_error is not None
    cache.close()
