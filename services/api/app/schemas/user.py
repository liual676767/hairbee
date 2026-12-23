"""用户资料、偏好、授权模型。"""
from __future__ import annotations

import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

ConsentType = Literal[
    "privacy_policy",
    "terms_of_service",
    "photo_processing",
    "photo_retention",
    "data_sharing",
    "marketing",
    "personalized_recommendation",
]


class UserUpdate(BaseModel):
    nickname: str | None = Field(default=None, min_length=1, max_length=30)
    avatar_url: str | None = Field(default=None, max_length=500)
    gender: str | None = Field(default=None, max_length=20)
    birth_year: int | None = Field(default=None, ge=1900, le=2026)
    city: str | None = Field(default=None, max_length=80)
    bio: str | None = Field(default=None, max_length=255)

    @field_validator("nickname", "gender", "city", "bio", "avatar_url")
    @classmethod
    def strip_text(cls, v: str | None) -> str | None:
        if v is None:
            return None
        value = v.strip()
        return value or None

    @model_validator(mode="after")
    def at_least_one(self) -> UserUpdate:
        if not self.model_fields_set:
            raise ValueError("请至少提交一个需要修改的字段")
        return self


class PreferenceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    fragrance_preference: str | None = None
    fragrance_free: bool = False
    brand_preferences: list[str] = Field(default_factory=list)
    excluded_brands: list[str] = Field(default_factory=list)
    excluded_ingredients: list[str] = Field(default_factory=list)
    budget_min: int | None = None
    budget_max: int | None = None
    other_needs: str | None = None
    updated_at: datetime | None = None


class PreferenceUpdate(BaseModel):
    fragrance_preference: str | None = Field(default=None, max_length=60)
    fragrance_free: bool | None = None
    brand_preferences: list[str] | None = Field(default=None, max_length=20)
    excluded_brands: list[str] | None = Field(default=None, max_length=20)
    excluded_ingredients: list[str] | None = Field(default=None, max_length=50)
    budget_min: int | None = Field(default=None, ge=0, le=100000)
    budget_max: int | None = Field(default=None, ge=0, le=100000)
    other_needs: str | None = Field(default=None, max_length=500)

    @field_validator("brand_preferences", "excluded_brands", "excluded_ingredients")
    @classmethod
    def clean_list(cls, v: list[str] | None) -> list[str] | None:
        if v is None:
            return None
        cleaned: list[str] = []
        for item in v:
            text = item.strip()[:60]
            if text and text not in cleaned:
                cleaned.append(text)
        return cleaned

    @model_validator(mode="after")
    def check_budget(self) -> PreferenceUpdate:
        if (
            self.budget_min is not None
            and self.budget_max is not None
            and self.budget_min > self.budget_max
        ):
            raise ValueError("最低预算不能高于最高预算")
        return self


class ConsentCreate(BaseModel):
    consent_type: ConsentType
    version: str = Field(default="1.0", max_length=30)
    granted: bool = True
    source: str = Field(default="client", max_length=40)


class ConsentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    consent_type: str
    version: str
    granted: bool
    granted_at: datetime | None
    revoked_at: datetime | None
    source: str
    created_at: datetime


class MeOut(BaseModel):
    user: dict
    profile: dict | None = None
    preference: PreferenceOut | None = None


class AccountDeleteRequest(BaseModel):
    confirm_text: str = Field(description="请输入“确认注销”")
    password: str | None = Field(default=None, max_length=72, description="密码账户需验证当前密码")
    reason: str | None = Field(default=None, max_length=255)

    @model_validator(mode="after")
    def check_confirm(self) -> AccountDeleteRequest:
        if self.confirm_text.strip() != "确认注销":
            raise ValueError("请输入“确认注销”以继续")
        return self
