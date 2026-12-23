"""系统元信息模型。"""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel


class FeatureFlags(BaseModel):
    demo_mode: bool
    wechat_login: bool
    ai_analysis: bool = False
    knowledge_base: bool = False
    recommendation: bool = False
    care_plan: bool = False
    membership_payment: bool = False


class MetaConfig(BaseModel):
    app_name: str
    version: str
    app_env: str
    mode: Literal["demo", "production"]
    timezone: str
    features: FeatureFlags


class HealthCheck(BaseModel):
    status: str
    checks: dict[str, dict]


class DemoOverview(BaseModel):
    is_demo: bool = True
    data_label: str = "演示数据"
    notice: str
    demonstration_only: bool = True
    profile: dict
    report: dict
    recommendations: list[dict]
    care_plan: dict
    stats: dict
