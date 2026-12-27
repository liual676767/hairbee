"""显式分析状态机。

所有状态迁移必须通过 `TRANSITIONS` 表；调度引擎与 API 都不允许直接“猜测”状态。
"""
from __future__ import annotations

from enum import StrEnum


class AnalysisState(StrEnum):
    DRAFT = "draft"
    PHOTOS_READY = "photos_ready"
    READY = "ready"
    BLOCKED_CONFIG = "blocked_config"
    QUEUED = "queued"
    PLANNING = "planning"
    VISION_ANALYSIS = "vision_analysis"
    PROFILE_BUILDING = "profile_building"
    RECOMMENDING = "recommending"
    CONTENT_GENERATING = "content_generating"
    COMPLETED = "completed"
    COMPLETED_DEGRADED = "completed_degraded"
    FAILED = "failed"


class StateEvent(StrEnum):
    PHOTO_ACCEPTED = "photo_accepted"
    PHOTO_REMOVED = "photo_removed"
    QUESTIONNAIRE_SUBMITTED = "questionnaire_submitted"
    START = "start"
    RETRY = "retry"
    STAGE_PLAN = "stage_plan"
    STAGE_VISION = "stage_vision"
    SKIP_VISION = "skip_vision"
    STAGE_PROFILE = "stage_profile"
    STAGE_RECOMMEND = "stage_recommend"
    STAGE_CONTENT = "stage_content"
    STAGE_COMPLETE = "stage_complete"
    FAIL = "fail"


EDITABLE_STATES = {
    AnalysisState.DRAFT,
    AnalysisState.PHOTOS_READY,
    AnalysisState.READY,
}

ACTIVE_STATES = {
    AnalysisState.QUEUED,
    AnalysisState.PLANNING,
    AnalysisState.VISION_ANALYSIS,
    AnalysisState.PROFILE_BUILDING,
    AnalysisState.RECOMMENDING,
    AnalysisState.CONTENT_GENERATING,
}

TERMINAL_STATES = {
    AnalysisState.COMPLETED,
    AnalysisState.COMPLETED_DEGRADED,
    AnalysisState.FAILED,
}

# (from_state, event) -> 允许到达的目标状态集合
TRANSITIONS: dict[tuple[str, str], set[str]] = {
    # 上传与删除照片
    (AnalysisState.DRAFT, StateEvent.PHOTO_ACCEPTED): {AnalysisState.DRAFT, AnalysisState.PHOTOS_READY, AnalysisState.READY},
    (AnalysisState.PHOTOS_READY, StateEvent.PHOTO_ACCEPTED): {AnalysisState.PHOTOS_READY, AnalysisState.READY},
    (AnalysisState.READY, StateEvent.PHOTO_ACCEPTED): {AnalysisState.READY},
    (AnalysisState.DRAFT, StateEvent.PHOTO_REMOVED): {AnalysisState.DRAFT},
    (AnalysisState.PHOTOS_READY, StateEvent.PHOTO_REMOVED): {AnalysisState.DRAFT, AnalysisState.PHOTOS_READY},
    (AnalysisState.READY, StateEvent.PHOTO_REMOVED): {AnalysisState.PHOTOS_READY, AnalysisState.READY},
    **{(s, StateEvent.PHOTO_REMOVED): {s} for s in (*TERMINAL_STATES, AnalysisState.BLOCKED_CONFIG)},
    # 问卷
    (AnalysisState.DRAFT, StateEvent.QUESTIONNAIRE_SUBMITTED): {AnalysisState.DRAFT, AnalysisState.READY},
    (AnalysisState.PHOTOS_READY, StateEvent.QUESTIONNAIRE_SUBMITTED): {AnalysisState.READY},
    (AnalysisState.READY, StateEvent.QUESTIONNAIRE_SUBMITTED): {AnalysisState.READY},
    # 启动 / 阻塞 / 重试
    (AnalysisState.READY, StateEvent.START): {AnalysisState.QUEUED, AnalysisState.BLOCKED_CONFIG},
    (AnalysisState.BLOCKED_CONFIG, StateEvent.RETRY): {AnalysisState.BLOCKED_CONFIG, AnalysisState.QUEUED},
    (AnalysisState.FAILED, StateEvent.RETRY): {AnalysisState.QUEUED, AnalysisState.BLOCKED_CONFIG},
    # 调度执行链
    (AnalysisState.QUEUED, StateEvent.STAGE_PLAN): {AnalysisState.PLANNING},
    (AnalysisState.PLANNING, StateEvent.SKIP_VISION): {AnalysisState.PROFILE_BUILDING},
    (AnalysisState.PLANNING, StateEvent.STAGE_VISION): {AnalysisState.VISION_ANALYSIS},
    (AnalysisState.VISION_ANALYSIS, StateEvent.STAGE_PROFILE): {AnalysisState.PROFILE_BUILDING},
    (AnalysisState.PROFILE_BUILDING, StateEvent.STAGE_RECOMMEND): {AnalysisState.RECOMMENDING},
    (AnalysisState.RECOMMENDING, StateEvent.STAGE_CONTENT): {AnalysisState.CONTENT_GENERATING},
    (AnalysisState.CONTENT_GENERATING, StateEvent.STAGE_COMPLETE): {
        AnalysisState.COMPLETED,
        AnalysisState.COMPLETED_DEGRADED,
    },
    # 任一执行态失败
    (AnalysisState.QUEUED, StateEvent.FAIL): {AnalysisState.FAILED},
    (AnalysisState.PLANNING, StateEvent.FAIL): {AnalysisState.FAILED},
    (AnalysisState.VISION_ANALYSIS, StateEvent.FAIL): {AnalysisState.FAILED},
    (AnalysisState.PROFILE_BUILDING, StateEvent.FAIL): {AnalysisState.FAILED},
    (AnalysisState.RECOMMENDING, StateEvent.FAIL): {AnalysisState.FAILED},
    (AnalysisState.CONTENT_GENERATING, StateEvent.FAIL): {AnalysisState.FAILED},
}

# 进度只由状态机状态推导，前端不自行计时或估算
STATE_PROGRESS: dict[str, int] = {
    AnalysisState.DRAFT: 8,
    AnalysisState.PHOTOS_READY: 20,
    AnalysisState.READY: 28,
    AnalysisState.BLOCKED_CONFIG: 28,
    AnalysisState.QUEUED: 34,
    AnalysisState.PLANNING: 42,
    AnalysisState.VISION_ANALYSIS: 56,
    AnalysisState.PROFILE_BUILDING: 70,
    AnalysisState.RECOMMENDING: 82,
    AnalysisState.CONTENT_GENERATING: 93,
    AnalysisState.COMPLETED: 100,
    AnalysisState.COMPLETED_DEGRADED: 100,
    AnalysisState.FAILED: 0,
}


class StateTransitionError(RuntimeError):
    def __init__(self, from_state: str, event: str, target: str | None = None):
        self.from_state = from_state
        self.event = event
        self.target = target
        super().__init__(f"非法状态迁移: {from_state} --{event}--> {target or '?'}")


def allowed_targets(from_state: str, event: str) -> set[str]:
    return set(TRANSITIONS.get((from_state, event), set()))


def assert_transition(from_state: str, event: str, target: str) -> None:
    if target not in allowed_targets(from_state, event):
        raise StateTransitionError(from_state, event, target)


def can_edit(state: str) -> bool:
    return state in EDITABLE_STATES


def is_active(state: str) -> bool:
    return state in ACTIVE_STATES
