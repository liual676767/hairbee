"""认证相关请求/响应模型。"""
from __future__ import annotations

import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class RegisterRequest(BaseModel):
    account: str = Field(min_length=4, max_length=120, description="手机号或邮箱")
    password: str = Field(min_length=8, max_length=64)
    nickname: str = Field(min_length=1, max_length=30)
    consent_privacy: bool = Field(description="必须勾选同意隐私政策与用户协议")

    @field_validator("account")
    @classmethod
    def strip_account(cls, v: str) -> str:
        return v.strip().lower()

    @field_validator("nickname")
    @classmethod
    def strip_nickname(cls, v: str) -> str:
        value = v.strip()
        if not value:
            raise ValueError("昵称不能为空")
        return value

    @field_validator("password")
    @classmethod
    def password_strength(cls, v: str) -> str:
        if len(v.encode("utf-8")) > 72:
            raise ValueError("密码长度不能超过 72 字节")
        if not any(c.isalpha() for c in v) or not any(c.isdigit() for c in v):
            raise ValueError("密码需同时包含字母和数字")
        return v

    @model_validator(mode="after")
    def require_consent(self) -> RegisterRequest:
        if not self.consent_privacy:
            raise ValueError("注册前需同意隐私政策与用户协议")
        return self


class LoginRequest(BaseModel):
    account: str = Field(min_length=4, max_length=120)
    password: str = Field(min_length=1, max_length=72)

    @field_validator("account")
    @classmethod
    def normalize_account(cls, v: str) -> str:
        return v.strip().lower()


class RefreshRequest(BaseModel):
    refresh_token: str = Field(min_length=10)


class LogoutRequest(BaseModel):
    refresh_token: str | None = None
    all_devices: bool = False


class WechatLoginRequest(BaseModel):
    code: str = Field(min_length=1, max_length=128)
    nickname: str | None = Field(default=None, max_length=30)
    avatar_url: str | None = Field(default=None, max_length=500)


class TokenPair(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int
    refresh_expires_in: int


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    user_no: str
    nickname: str
    email: str | None = None
    phone: str | None = None
    avatar_url: str | None = None
    status: str
    is_demo: bool
    membership_level: str
    last_login_at: datetime | None = None
    created_at: datetime


class AuthResult(BaseModel):
    token: TokenPair
    user: UserOut
    is_demo: bool = False


class LogoutResult(BaseModel):
    revoked: int = 0
    all_devices: bool = False


class MessageResult(BaseModel):
    message: str
    action: Literal["none", "relogin", "redirect_home"] = "none"
