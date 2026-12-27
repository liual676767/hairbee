"""对外 API 数据结构与问卷输入校验。"""
from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

AgeRange = Literal["unknown", "under_18", "18_24", "25_34", "35_44", "45_plus"]
Gender = Literal["unknown", "female", "male", "other", "prefer_not_to_say"]
HairType = Literal["unknown", "straight_fine", "straight_medium", "straight_coarse", "wavy", "curly", "coily"]
ScalpOiliness = Literal["unknown", "very_oily", "oily", "normal", "dry", "unsure"]
WashFrequency = Literal["unknown", "daily", "every_other_day", "twice_weekly", "weekly_or_less"]
DandruffLevel = Literal["unknown", "none", "mild", "moderate", "severe"]
ItchingLevel = Literal["unknown", "none", "occasional", "frequent"]
SensitivityLevel = Literal["unknown", "none", "mild", "high"]
HairLossAmount = Literal["unknown", "none", "under_50", "50_to_100", "over_100", "unsure"]
HairLossDuration = Literal["unknown", "none", "under_3_months", "3_to_12_months", "over_1_year"]
ThinningArea = Literal["unknown", "none", "hairline", "temples", "crown", "parting", "diffuse"]
ChemicalTreatment = Literal["unknown", "none", "dye", "perm", "bleach", "relaxer"]
WarningSign = Literal["unknown",
    "none", "sudden_patchy_loss", "severe_itching", "pain_or_pus", "open_wounds"
]
SleepHours = Literal["unknown", "under_6", "6_to_7", "7_to_8", "over_8"]
StressLevel = Literal["unknown", "low", "moderate", "high"]
DietPattern = Literal["unknown", "balanced", "high_sugar_oily", "vegetarian", "irregular", "weight_loss"]
CareGoal = Literal["unknown",
    "oil_control", "anti_dandruff", "hair_loss_care", "hairline", "volume", "repair_damage", "scalp_soothing"
]
RoutinePreference = Literal["unknown", "simple", "moderate", "detailed"]
FragrancePreference = Literal["unknown", "prefer_fragrance", "fragrance_free", "no_preference"]
SpecialCondition = Literal["unknown", "none", "pregnancy", "breastfeeding", "known_allergy", "recent_scalp_injury"]
PhotoView = Literal["top", "hairline", "side", "other"]


class Questionnaire(BaseModel):
    """用户问卷。字段命名与前端、五个智能体的输入契约保持一致。"""

    model_config = ConfigDict(extra="forbid")

    age_range: AgeRange
    gender: Gender = "prefer_not_to_say"
    hair_type: HairType
    scalp_oiliness: ScalpOiliness
    wash_frequency: WashFrequency
    dandruff: DandruffLevel
    scalp_itching: ItchingLevel
    scalp_sensitivity: SensitivityLevel
    hair_loss: HairLossAmount
    hair_loss_duration: HairLossDuration
    thinning_areas: list[ThinningArea] = Field(min_length=1, max_length=6)
    chemical_treatment: list[ChemicalTreatment] = Field(min_length=1, max_length=5)
    warning_signs: list[WarningSign] = Field(min_length=1, max_length=4)
    sleep_hours: SleepHours
    stress_level: StressLevel
    diet_pattern: DietPattern
    care_goals: list[CareGoal] = Field(min_length=1, max_length=4)
    routine_preference: RoutinePreference = "moderate"
    fragrance_preference: FragrancePreference = "no_preference"
    special_conditions: list[SpecialCondition] = Field(default_factory=lambda: ["none"], max_length=4)
    notes: str = Field(default="", max_length=300)
    # —— 第十阶段：预算与已知不耐受成分（可选，向后兼容旧问卷） ——
    budget_min_cny: float | None = Field(default=None, ge=0, le=100000)
    budget_max_cny: float | None = Field(default=None, ge=0, le=100000)
    intolerance_ingredients: list[str] = Field(default_factory=list, max_length=20)

    @field_validator("care_goals")
    @classmethod
    def _unique_goals(cls, value: list[str]) -> list[str]:
        if len(set(value)) != len(value) or ("unknown" in value and len(value) > 1):
            raise ValueError("care_goals 不能包含重复项")
        return value

    @field_validator("intolerance_ingredients")
    @classmethod
    def _normalize_intolerances(cls, value: list[str]) -> list[str]:
        cleaned: list[str] = []
        seen: set[str] = set()
        for item in value:
            text = item.strip()
            if not text:
                continue
            if len(text) > 40:
                raise ValueError("intolerance_ingredients 单项不超过 40 个字符")
            key = text.casefold()
            if key not in seen:
                seen.add(key)
                cleaned.append(text)
        return cleaned

    @model_validator(mode="after")
    def _exclusive_none(self) -> "Questionnaire":
        for field_name in ("thinning_areas", "chemical_treatment", "warning_signs", "special_conditions"):
            values = getattr(self, field_name)
            if len(set(values)) != len(values):
                raise ValueError(f"{field_name} 不能包含重复项")
            if ("none" in values or "unknown" in values) and len(values) > 1:
                raise ValueError(f"{field_name} 选择 none 或 unknown 时不能同时选择其他项")
        if self.hair_loss == "none" and self.hair_loss_duration not in ("none", "unknown"):
            raise ValueError("hair_loss 为 none 时 hair_loss_duration 必须为 none")
        if (
            self.budget_min_cny is not None
            and self.budget_max_cny is not None
            and self.budget_min_cny > self.budget_max_cny
        ):
            raise ValueError("budget_min_cny 不能大于 budget_max_cny")
        return self


class AnalysisCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    nickname: str = Field(default="", max_length=60)


class PhotoOut(BaseModel):
    id: str
    view_type: str
    original_name: str
    content_type: str
    size_bytes: int
    width: int
    height: int
    quality_status: str
    quality_passed: bool
    quality: dict[str, Any]
    created_at: str


class StepOut(BaseModel):
    key: str
    title: str
    subtitle: str
    agent: str | None = None
    status: Literal["pending", "current", "done", "failed", "blocked", "degraded"]
    detail: str = ""


class ProgressOut(BaseModel):
    percent: int
    label: str
    mode: Literal["workflow", "running", "done", "degraded", "blocked", "failed"]
    steps: list[StepOut]


class AnalysisSnapshot(BaseModel):
    id: str
    nickname: str
    state: str
    state_label: str
    state_version: int
    progress: ProgressOut
    photos: list[PhotoOut]
    photos_ready: bool
    missing_views: list[str]
    questionnaire_submitted: bool
    requirements: dict[str, Any]
    missing_services: list[str]
    missing_service_labels: list[str]
    degraded_services: list[str]
    error_code: str | None = None
    error_message: str | None = None
    current_agent: str | None = None
    report_id: str | None = None
    report_status: str | None = None
    created_at: str
    updated_at: str
    started_at: str | None = None
    completed_at: str | None = None
    can_start: bool
    can_retry: bool


class ReportOut(BaseModel):
    id: str
    analysis_id: str
    status: str
    version: int
    created_at: str
    content: dict[str, Any]
    markdown: str


class RunOut(BaseModel):
    id: str
    agent: str
    step: str
    attempt: int
    status: str
    prompt_version: str
    prompt_hash: str
    provider: str | None
    model: str | None
    input: dict[str, Any]
    output: dict[str, Any] | None
    error_code: str | None
    error_message: str | None
    latency_ms: int | None
    started_at: str
    finished_at: str | None


class EventOut(BaseModel):
    id: str
    from_state: str
    to_state: str
    event: str
    detail: str | None
    created_at: str


class AICallOut(BaseModel):
    id: str
    request_id: str
    analysis_id: str | None
    agent: str | None
    step: str | None
    modality: str
    provider: str
    model: str
    attempt: int
    is_fallback: bool = False
    status: str
    latency_ms: int
    prompt_tokens: int | None
    completion_tokens: int | None
    total_tokens: int | None
    cost_cny: float
    usage_reported: bool
    pricing_configured: bool
    error_code: str | None
    error_message: str | None
    created_at: str


class ProviderStatus(BaseModel):
    modality: str
    label: str
    configured: bool
    model: str
    base_url: str
    fallback_configured: bool
    fallback_model: str | None = None


class AIStatusOut(BaseModel):
    ready: bool
    fully_configured: bool
    missing_services: list[str]
    degraded_services: list[str]
    providers: list[ProviderStatus]
    modes: dict[str, str]
    infrastructure: dict[str, Any] = Field(default_factory=dict)


class CostSummary(BaseModel):
    cny: float
    total_tokens: int
    prompt_tokens: int
    completion_tokens: int
    calls: int
    priced_calls: int


class AIStatsOut(BaseModel):
    scope: str
    analysis_id: str | None = None
    totals: dict[str, Any]
    by_modality: list[dict[str, Any]]
    by_agent: list[dict[str, Any]]
    by_model: list[dict[str, Any]]
    recent_errors: list[dict[str, Any]]
