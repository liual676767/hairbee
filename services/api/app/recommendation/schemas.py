"""推荐域 API 请求/响应数据结构（Pydantic v2）。"""
from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


def _listify(value: Any) -> Any:
    if value is None:
        return []
    if isinstance(value, str):
        return [v.strip() for v in value.replace("，", ",").replace("、", ",").split(",") if v.strip()]
    return value


class UserProfile(BaseModel):
    """用户画像输入：兼容第三阶段问卷字段（同名同值），并扩展预算/成分排除/偏好等推荐字段。"""

    model_config = ConfigDict(extra="ignore")

    # ---- 与第三阶段 Questionnaire 对齐的字段（全部可选，缺省走中性/派生逻辑）----
    age_range: str | None = None
    gender: str | None = None
    hair_type: str | None = None
    scalp_oiliness: str | None = None
    wash_frequency: str | None = None
    dandruff: str | None = None
    scalp_itching: str | None = None
    scalp_sensitivity: str | None = None
    hair_loss: str | None = None
    hair_loss_duration: str | None = None
    thinning_areas: list[str] = Field(default_factory=list)
    chemical_treatment: list[str] = Field(default_factory=list)
    warning_signs: list[str] = Field(default_factory=list)
    sleep_hours: str | None = None
    stress_level: str | None = None
    diet_pattern: str | None = None
    care_goals: list[str] = Field(default_factory=list)
    routine_preference: str | None = None
    fragrance_preference: str | None = None
    special_conditions: list[str] = Field(default_factory=list)
    notes: str = Field(default="", max_length=500)

    # ---- 第四阶段扩展字段 ----
    budget_min: float | None = Field(default=None, ge=0, le=100000, description="预算下限（元）")
    budget_max: float | None = Field(default=None, ge=0, le=100000, description="预算上限（元）")
    excluded_ingredients: list[str] = Field(default_factory=list, description="希望排除的成分（支持俗称，如 硅油/香精/水杨酸）")
    preferred_ingredients: list[str] = Field(default_factory=list, description="偏好成分")
    excluded_brands: list[str] = Field(default_factory=list, description="排除品牌（品牌代码或名称）")
    excluded_categories: list[str] = Field(default_factory=list, description="排除品类：shampoo/conditioner/scalp_serum/hair_mask")
    free_from_preferences: list[str] = Field(default_factory=list, description="无添加偏好：silicone/sulfate/fragrance/alcohol/paraben…")
    diagnosis_notes: str = Field(default="", max_length=500, description="第三阶段视觉/头皮诊断摘要（可选，参与检索与解释）")

    @field_validator(
        "thinning_areas", "chemical_treatment", "warning_signs", "care_goals", "special_conditions",
        "excluded_ingredients", "preferred_ingredients", "excluded_brands", "excluded_categories",
        "free_from_preferences", mode="before",
    )
    @classmethod
    def _coerce_lists(cls, value: Any) -> Any:
        return _listify(value)

    @model_validator(mode="after")
    def _check_budget(self) -> "UserProfile":
        if self.budget_min is not None and self.budget_max is not None and self.budget_min > self.budget_max:
            raise ValueError("budget_min 不能大于 budget_max")
        return self


class RecommendationOptions(BaseModel):
    model_config = ConfigDict(extra="forbid")

    limit: int = Field(default=3, ge=1, le=10)
    budget_mode: Literal["strict", "flexible"] = "strict"
    weights: dict[str, float] | None = Field(default=None, description="覆盖默认评分权重（键见 /meta/recommendation-status 的 dimensions）")
    max_per_brand: int | None = Field(default=None, ge=1, le=5)
    max_per_category: int | None = Field(default=None, ge=1, le=10)
    similarity_threshold: float | None = Field(default=None, ge=0.5, le=1.0)
    include_trace: bool = True
    use_cache: bool = True


class RecommendationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    user_key: str = Field(default="anonymous", min_length=1, max_length=80)
    profile: UserProfile
    options: RecommendationOptions = Field(default_factory=RecommendationOptions)


class CompareRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    product_ids: list[str] = Field(min_length=2, max_length=4, description="商品 UUID 或 product_uid，2–4 个")
    profile: UserProfile | None = None
    user_key: str = Field(default="anonymous", max_length=80)

    @field_validator("product_ids", mode="before")
    @classmethod
    def _coerce_ids(cls, value: Any) -> Any:
        return _listify(value)


class FeedbackCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    recommendation_id: str | None = None
    user_key: str = Field(default="anonymous", min_length=1, max_length=80)
    product_id: str | None = Field(default=None, description="商品 UUID")
    product_uid: str | None = Field(default=None, description="商品业务编号，如 DEMO-P-001（与 product_id 二选一）")
    action: Literal["like", "dislike", "not_suitable", "irritation", "purchased", "would_repurchase", "neutral"]
    rating: int | None = Field(default=None, ge=1, le=5)
    reason_tags: list[str] = Field(default_factory=list, max_length=10)
    comment: str = Field(default="", max_length=500)

    @field_validator("reason_tags", mode="before")
    @classmethod
    def _coerce_tags(cls, value: Any) -> Any:
        return _listify(value)

    @model_validator(mode="after")
    def _require_product(self) -> "FeedbackCreate":
        if not self.product_id and not self.product_uid:
            raise ValueError("product_id 与 product_uid 至少提供一个")
        return self


class ImportDatasetRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    dataset_type: Literal["product", "knowledge"]
    version_tag: str = Field(min_length=1, max_length=80)
    sources: list[str] | None = Field(default=None, description="数据源路径列表；缺省使用内置演示数据集/知识库数据集")
    notes: str = Field(default="", max_length=1000)


class ReviewDecisionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    decision: Literal["approved", "rejected", "needs_changes"]
    reviewer: str = Field(min_length=1, max_length=80)
    note: str = Field(default="", max_length=1000)


class ApplySuggestionsRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    reviewer: str = Field(min_length=1, max_length=80)
    note: str = Field(default="按自动审核建议批量确认", max_length=1000)


class ActorRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    actor: str = Field(default="system", min_length=1, max_length=80)
