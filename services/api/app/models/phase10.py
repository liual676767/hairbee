"""发小蜜 HairBee · 第十阶段新增数据表（复用 AI 域 Base，init_schema 幂等建表）。

这些表只承载新增能力（模型版本、商品反馈、评测样本/结果、微调样本治理），
不修改任何既有表结构，保证旧阶段数据与测试兼容。
"""
from __future__ import annotations

from datetime import datetime

from sqlalchemy import Boolean, DateTime, Integer, String, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.models.ai_models import Base, new_id, utcnow


class ModelVersion(Base):
    """统一模型网关的模型版本登记（生命周期：candidate → active → deprecated → retired）。"""

    __tablename__ = "ai_model_versions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    modality: Mapped[str] = mapped_column(String(16), nullable=False, index=True)
    provider: Mapped[str] = mapped_column(String(64), nullable=False)
    model: Mapped[str] = mapped_column(String(120), nullable=False)
    version_label: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="candidate", index=True)
    is_default: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    notes: Mapped[str] = mapped_column(Text, nullable=False, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    activated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    retired_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class ProductFeedback(Base):
    """用户对推荐商品（演示商品参考）的反馈，用于下一轮个性化排序。"""

    __tablename__ = "product_feedback"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    analysis_id: Mapped[str | None] = mapped_column(String(36), nullable=True, index=True)
    product_uid: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    action: Mapped[str] = mapped_column(String(24), nullable=False)
    rating: Mapped[int | None] = mapped_column(Integer, nullable=True)
    comment: Mapped[str] = mapped_column(String(500), nullable=False, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class EvalSample(Base):
    """独立评测样本（独立于开发测试夹具，可由管理端导入/启停）。"""

    __tablename__ = "ai_eval_samples"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    version: Mapped[str] = mapped_column(String(24), nullable=False, default="v1")
    category: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(120), nullable=False)
    payload: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class EvalRun(Base):
    """一次真实执行评测的汇总结果与逐样本明细。"""

    __tablename__ = "ai_eval_runs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    execution_mode: Mapped[str] = mapped_column(String(40), nullable=False)
    sample_version: Mapped[str] = mapped_column(String(24), nullable=False, default="v1")
    sample_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    metrics: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    details: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    provenance: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class TuningSample(Base):
    """微调 / 蒸馏候选样本（必须经过授权、脱敏、审核后才能进入数据集导出）。"""

    __tablename__ = "ai_tuning_samples"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    source_analysis_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    task_type: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    input_json: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    output_json: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    authorization_ref: Mapped[str] = mapped_column(String(120), nullable=False, default="")
    authorized_by: Mapped[str] = mapped_column(String(60), nullable=False, default="")
    consent_personal_data: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    desensitized: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    pii_findings: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    quality_report: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    review_status: Mapped[str] = mapped_column(String(16), nullable=False, default="pending", index=True)
    reviewer: Mapped[str] = mapped_column(String(60), nullable=False, default="")
    review_note: Mapped[str] = mapped_column(String(300), nullable=False, default="")
    labels: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    split: Mapped[str | None] = mapped_column(String(16), nullable=True)
    dataset_version: Mapped[str | None] = mapped_column(String(32), nullable=True)
    content_sha256: Mapped[str] = mapped_column(String(64), nullable=False, default="", index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )


class TuningDataset(Base):
    """训练集 / 验证集划分后的数据集版本与导出清单（尚未用于任何真实训练）。"""

    __tablename__ = "ai_tuning_datasets"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    version: Mapped[str] = mapped_column(String(32), nullable=False, unique=True)
    name: Mapped[str] = mapped_column(String(64), nullable=False, default="")
    seed: Mapped[int] = mapped_column(Integer, nullable=False, default=2026)
    split_config: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    counts: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    sample_ids: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    manifest_sha256: Mapped[str] = mapped_column(String(64), nullable=False, default="")
    jsonl_dir: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    evaluation_comparison: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="ready")
    notes: Mapped[str] = mapped_column(Text, nullable=False, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
