"""管理后台请求/响应模型。"""
from __future__ import annotations

import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.auth import TokenPair


class AdminLoginRequest(BaseModel):
    username: str = Field(min_length=2, max_length=50)
    password: str = Field(min_length=1, max_length=72)


class AdminOut(BaseModel):
    id: uuid.UUID
    username: str
    email: str
    display_name: str
    role_code: str
    role_name: str
    permissions: list[str]


class AdminAuthResult(BaseModel):
    token: TokenPair
    admin: AdminOut


class AdminUserItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    user_no: str
    nickname: str
    account: str | None = None
    status: str
    is_demo: bool
    membership_level: str
    last_login_at: datetime | None = None
    created_at: datetime


class TrendPoint(BaseModel):
    date: str
    new_users: int
    logins: int


class RecentUser(BaseModel):
    id: uuid.UUID
    user_no: str
    nickname: str
    account_masked: str | None
    is_demo: bool
    created_at: datetime


class DashboardStats(BaseModel):
    total_users: int
    formal_users: int
    demo_users: int
    today_new_users: int
    today_active_users: int
    total_admins: int
    active_consents: int
    total_audit_logs: int


class ModuleStatus(BaseModel):
    key: str
    name: str
    status: Literal["online", "phase2"]
    note: str


class DashboardOverview(BaseModel):
    generated_at: datetime
    timezone: str
    range_days: int
    stats: DashboardStats
    registration_trend: list[TrendPoint]
    recent_users: list[RecentUser]
    module_status: list[ModuleStatus]
    system: dict


class AdminUserDetail(AdminUserItem):
    email: str | None = None
    phone: str | None = None
    consents: list[dict] = Field(default_factory=list)
