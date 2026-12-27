"""个人中心 API 输入模型（Pydantic v2）。输出结构在 service 层显式序列化。"""
from __future__ import annotations

from datetime import date
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


class RegisterIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    username: str = Field(min_length=3, max_length=20, pattern=r"^[A-Za-z][A-Za-z0-9_]{2,19}$")
    password: str = Field(min_length=8, max_length=64)
    nickname: str = Field(default="", max_length=20)
    invite_code: str = Field(default="", max_length=16)
    agreed: bool

    @field_validator("username")
    @classmethod
    def _lower_username(cls, value: str) -> str:
        return value.strip().lower()

    @field_validator("password")
    @classmethod
    def _password_strength(cls, value: str) -> str:
        if not any(ch.isalpha() for ch in value) or not any(ch.isdigit() for ch in value):
            raise ValueError("密码需同时包含字母和数字")
        return value

    @field_validator("nickname", "invite_code")
    @classmethod
    def _strip_text(cls, value: str) -> str:
        cleaned = value.strip()
        if any(ord(ch) < 32 for ch in cleaned):
            raise ValueError("输入包含非法控制字符")
        return cleaned


class LoginIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    username: str = Field(min_length=3, max_length=32)
    password: str = Field(min_length=1, max_length=64)

    @field_validator("username")
    @classmethod
    def _strip_username(cls, value: str) -> str:
        return value.strip()


class ProfileUpdateIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    nickname: str | None = Field(default=None, min_length=1, max_length=20)
    avatar: str | None = Field(default=None, max_length=24)
    gender: Literal["female", "male", "other", "secret"] | None = None
    birthday: date | None = None
    hair_type: Literal["", "fine", "medium", "coarse", "wavy", "curly"] | None = None
    scalp_type: Literal["", "oily", "dry", "normal", "sensitive"] | None = None
    bio: str | None = Field(default=None, max_length=200)

    @field_validator("nickname")
    @classmethod
    def _clean_nickname(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("昵称不能为空")
        if any(ord(ch) < 32 for ch in cleaned):
            raise ValueError("昵称包含非法字符")
        return cleaned

    @field_validator("bio")
    @classmethod
    def _clean_bio(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        if any(ord(ch) < 32 and ch not in "\n\t" for ch in cleaned):
            raise ValueError("简介包含非法字符")
        return cleaned

    @field_validator("avatar")
    @classmethod
    def _clean_avatar(cls, value: str | None) -> str | None:
        if value is None:
            return None
        allowed = {"sprout", "sun", "honey", "wave", "leaf", "star"}
        if value not in allowed:
            raise ValueError("头像标识不在可选范围内")
        return value


class PhoneSendIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    phone: str = Field(pattern=r"^1[3-9]\d{9}$")


class PhoneBindIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    phone: str = Field(pattern=r"^1[3-9]\d{9}$")
    code: str = Field(pattern=r"^\d{6}$")


class FavoriteCreateIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    item_type: Literal["tip", "product", "article"]
    # 第八阶段联调修复：推荐域商品标识为 DEMO-P-002 这类大写编码，收藏 item_id 必须兼容
    # 第三/四阶段真实商品 UID（原先只允许小写导致真实商品无法收藏）。
    item_id: str = Field(min_length=1, max_length=64, pattern=r"^[A-Za-z0-9][A-Za-z0-9_-]*$")
    title: str = Field(min_length=1, max_length=80)
    subtitle: str = Field(default="", max_length=200)
    meta: dict[str, Any] = Field(default_factory=dict)

    @field_validator("title", "subtitle")
    @classmethod
    def _strip_fields(cls, value: str) -> str:
        cleaned = value.strip()
        if any(ord(ch) < 32 for ch in cleaned):
            raise ValueError("收藏内容包含非法字符")
        return cleaned


class PlanCreateIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str = Field(min_length=1, max_length=30)
    goal: Literal[
        "oil_control", "anti_dandruff", "hair_loss_care", "repair_damage", "scalp_soothing", "hairline"
    ]

    @field_validator("title")
    @classmethod
    def _clean_title(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("计划名称不能为空")
        if any(ord(ch) < 32 for ch in cleaned):
            raise ValueError("计划名称包含非法字符")
        return cleaned


class DailyTasksIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    done: list[Annotated[str, Field(min_length=1, max_length=64)]] = Field(max_length=21)

    @field_validator("done")
    @classmethod
    def normalize_tasks(cls, values: list[str]) -> list[str]:
        if any(not item.strip() or any(ord(ch) < 32 for ch in item) for item in values):
            raise ValueError("任务标识不合法")
        return list(dict.fromkeys(item.strip() for item in values))


class PlanStatusIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: Literal["paused", "active"]


class CheckinCreateIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    note: str = Field(default="", max_length=200)

    @field_validator("note")
    @classmethod
    def _clean_note(cls, value: str) -> str:
        cleaned = value.strip()
        if any(ord(ch) < 32 and ch not in "\n\t" for ch in cleaned):
            raise ValueError("打卡备注包含非法字符")
        return cleaned


class RewardClaimIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    milestone: int


class CouponClaimIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    source: Literal["coupon_center"] = "coupon_center"


class MembershipSubscribeIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    plan_code: str = Field(min_length=1, max_length=24)


class FeedbackCreateIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    category: Literal["suggestion", "report", "checkin", "account", "other"]
    content: str = Field(min_length=10, max_length=1000)
    contact: str = Field(default="", max_length=60)

    @field_validator("content")
    @classmethod
    def _clean_content(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 10:
            raise ValueError("反馈内容至少需要 10 个字")
        if any(ord(ch) < 32 and ch not in "\n\t" for ch in cleaned):
            raise ValueError("反馈内容包含非法字符")
        return cleaned

    @field_validator("contact")
    @classmethod
    def _clean_contact(cls, value: str) -> str:
        cleaned = value.strip()
        if any(ord(ch) < 32 for ch in cleaned):
            raise ValueError("联系方式包含非法字符")
        return cleaned


class ConsentUpdateIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    granted: bool


class DataDeletionIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    scopes: list[Literal["reports", "favorites", "checkins", "notifications", "feedback", "all"]] = Field(
        min_length=1, max_length=6
    )


class AccountDeleteIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    password: str = Field(min_length=1, max_length=64)
    confirmation: str = Field(min_length=1, max_length=20)


class JournalIn(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    day: date
    product: str = Field(default="", max_length=100)
    experience: str = Field(default="", max_length=300)
    oil: Literal["", "半天以内", "约一天", "约两天", "三天或更久"] = ""
    washed: bool | None = None
