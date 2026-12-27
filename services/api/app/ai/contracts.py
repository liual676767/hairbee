"""五个智能体的独立输入 / 输出数据契约（Pydantic v2，额外字段一律拒绝）。"""
from __future__ import annotations

from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from ..domain.schemas import (
    CareGoal,
    FragrancePreference,
    PhotoView,
    Questionnaire,
    RoutinePreference,
    SpecialCondition,
)

ShortText = Annotated[str, Field(min_length=2, max_length=120)]
MediumText = Annotated[str, Field(min_length=4, max_length=240)]


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


# --------------------------------------------------------------------------- OrchestratorAgent
class PhotoEvidence(StrictModel):
    photo_id: str
    view_type: str
    width: int = Field(ge=1)
    height: int = Field(ge=1)
    local_quality_status: str
    local_quality_issues: list[str] = Field(default_factory=list)


class OrchestratorInput(StrictModel):
    questionnaire: Questionnaire
    photos: list[PhotoEvidence] = Field(min_length=0, max_length=6)
    requested_outputs: list[str] = Field(
        default_factory=lambda: ["发质档案", "护理建议", "7 日养护内容"]
    )


class PlanStage(StrictModel):
    key: Literal["vision", "profile", "recommendation", "content"]
    objective: str = Field(min_length=8, max_length=160)
    focus: list[ShortText] = Field(min_length=1, max_length=4)


class OrchestratorOutput(StrictModel):
    case_summary: str = Field(min_length=10, max_length=300)
    priority_focus: list[ShortText] = Field(min_length=2, max_length=5)
    stage_guidance: list[PlanStage] = Field(min_length=4, max_length=4)
    risk_alerts: list[ShortText] = Field(default_factory=list, max_length=5)
    safety_notes: list[ShortText] = Field(min_length=1, max_length=4)

    @model_validator(mode="after")
    def _all_stages_once(self) -> "OrchestratorOutput":
        keys = [s.key for s in self.stage_guidance]
        if len(set(keys)) != len(keys) or set(keys) != {"vision", "profile", "recommendation", "content"}:
            raise ValueError("stage_guidance 必须且只能各包含 vision/profile/recommendation/content 一次")
        return self


# --------------------------------------------------------------------------- VisionAgent
class VisionPhotoInput(StrictModel):
    photo_id: str
    view_type: str
    width: int = Field(ge=1)
    height: int = Field(ge=1)
    local_quality_status: str
    local_quality_issues: list[str] = Field(default_factory=list)


class VisionInput(StrictModel):
    plan_focus: list[str] = Field(default_factory=list, max_length=8)
    photos: list[VisionPhotoInput] = Field(min_length=1, max_length=6)


class VisionPhotoOutput(StrictModel):
    photo_id: str
    usable: bool
    quality: Literal["good", "acceptable", "poor"]
    view_matches: bool
    observations: list[str] = Field(min_length=1, max_length=5)
    signals: list[str] = Field(default_factory=list, max_length=4)


class VisionOutput(StrictModel):
    photos: list[VisionPhotoOutput] = Field(min_length=1, max_length=6)
    overall_usable: bool
    scalp_visibility: Literal["clear", "partial", "obstructed"]
    hair_density_appearance: Literal["dense", "moderate", "sparse", "cannot_determine"]
    hairline_appearance: str = Field(min_length=4, max_length=160)
    scalp_notes: list[str] = Field(min_length=1, max_length=5)
    hair_shaft_notes: list[str] = Field(min_length=1, max_length=5)
    visual_signals: list[str] = Field(min_length=2, max_length=8)
    limitations: list[str] = Field(min_length=1, max_length=4)
    confidence: float = Field(ge=0.0, le=1.0)


# --------------------------------------------------------------------------- HairProfileAgent
class HairProfileInput(StrictModel):
    questionnaire: Questionnaire
    plan: OrchestratorOutput
    vision: VisionOutput | None


class HairProfileOutput(StrictModel):
    summary: str = Field(min_length=20, max_length=360)
    hair_type_assessment: Literal[
        "fine_straight", "medium_straight", "coarse_straight", "wavy", "curly", "coily", "mixed"
    ]
    scalp_type: Literal["dry", "oily", "combination", "normal", "sensitive"]
    oiliness_score: int = Field(ge=1, le=5)
    dandruff_level: Literal["none", "mild", "moderate", "severe"]
    hair_loss_risk: Literal["low", "moderate", "high"]
    hair_quality: Literal["good", "fair", "poor"]
    professional_advice_needed: bool
    key_findings: list[ShortText] = Field(min_length=3, max_length=6)
    contributing_factors: list[ShortText] = Field(min_length=1, max_length=5)
    information_gaps: list[ShortText] = Field(min_length=0, max_length=4)
    confidence: float = Field(ge=0.0, le=1.0)


# --------------------------------------------------------------------------- RecommendationAgent
class PreferenceSummary(StrictModel):
    care_goals: list[CareGoal] = Field(min_length=1, max_length=4)
    routine_preference: RoutinePreference
    fragrance_preference: FragrancePreference
    special_conditions: list[SpecialCondition] = Field(default_factory=lambda: ["none"])


class KnowledgeSnippet(StrictModel):
    id: str
    title: str
    tags: list[str]
    content: str


class RecommendationInput(StrictModel):
    profile: HairProfileOutput
    plan: OrchestratorOutput
    preferences: PreferenceSummary
    knowledge_context: list[KnowledgeSnippet] = Field(min_length=1, max_length=6)
    # 只传视觉结论的文本摘要，避免把整份 Base64 或冗余图像字段带入文本模型日志
    vision_summary: dict[str, Any]


class RoutineStep(StrictModel):
    order: int = Field(ge=1, le=8)
    timing: Literal["morning", "evening", "weekly", "as_needed"]
    category: Literal["cleanse", "condition", "scalp_care", "treatment", "protect", "lifestyle"]
    title: ShortText
    frequency: ShortText
    how_to: list[ShortText] = Field(min_length=1, max_length=4)
    cautions: list[ShortText] = Field(default_factory=list, max_length=3)


class IngredientGuidance(StrictModel):
    goal: ShortText
    look_for: list[ShortText] = Field(min_length=1, max_length=4)
    avoid_or_limit: list[ShortText] = Field(default_factory=list, max_length=4)
    note: MediumText


class RecommendationOutput(StrictModel):
    strategy_summary: str = Field(min_length=20, max_length=360)
    routine: list[RoutineStep] = Field(min_length=4, max_length=8)
    ingredient_guidance: list[IngredientGuidance] = Field(min_length=2, max_length=5)
    lifestyle_habits: list[MediumText] = Field(min_length=2, max_length=6)
    avoid_list: list[MediumText] = Field(min_length=2, max_length=6)
    professional_escalation: list[MediumText] = Field(min_length=2, max_length=5)
    knowledge_used: list[str] = Field(min_length=1, max_length=4)
    confidence: float = Field(ge=0.0, le=1.0)

    @field_validator("routine")
    @classmethod
    def _unique_order(cls, value: list[RoutineStep]) -> list[RoutineStep]:
        orders = sorted(step.order for step in value)
        if orders != list(range(1, len(value) + 1)):
            raise ValueError("routine.order 必须从 1 开始连续且不重复")
        return value


# --------------------------------------------------------------------------- ContentAgent
class ContentInput(StrictModel):
    profile: HairProfileOutput
    recommendations: RecommendationOutput
    plan: OrchestratorOutput
    care_goals: list[CareGoal] = Field(min_length=1, max_length=4)
    routine_preference: RoutinePreference


class DailyPlanItem(StrictModel):
    day: int = Field(ge=1, le=7)
    theme: ShortText
    actions: list[ShortText] = Field(min_length=1, max_length=3)
    reminder: ShortText


class MythBuster(StrictModel):
    myth: ShortText
    truth: MediumText


class ContentOutput(StrictModel):
    headline: str = Field(min_length=4, max_length=40)
    intro: str = Field(min_length=20, max_length=220)
    seven_day_plan: list[DailyPlanItem] = Field(min_length=7, max_length=7)
    myth_busters: list[MythBuster] = Field(min_length=2, max_length=4)
    key_takeaways: list[ShortText] = Field(min_length=3, max_length=5)
    share_caption: str = Field(min_length=10, max_length=140)
    confidence: float = Field(ge=0.0, le=1.0)

    @field_validator("seven_day_plan")
    @classmethod
    def _days_one_to_seven(cls, value: list[DailyPlanItem]) -> list[DailyPlanItem]:
        if [item.day for item in value] != [1, 2, 3, 4, 5, 6, 7]:
            raise ValueError("seven_day_plan 必须按 day=1..7 顺序各出现一次")
        return value


__all__ = [
    "PhotoView",
    "ShortText",
    "MediumText",
    "PhotoEvidence",
    "OrchestratorInput",
    "OrchestratorOutput",
    "PlanStage",
    "VisionInput",
    "VisionPhotoInput",
    "VisionOutput",
    "VisionPhotoOutput",
    "HairProfileInput",
    "HairProfileOutput",
    "RecommendationInput",
    "RecommendationOutput",
    "PreferenceSummary",
    "KnowledgeSnippet",
    "RoutineStep",
    "IngredientGuidance",
    "ContentInput",
    "ContentOutput",
    "DailyPlanItem",
    "MythBuster",
]
