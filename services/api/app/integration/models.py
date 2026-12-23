"""第六阶段集成：分析任务归属表。

为什么不直接给第三阶段 ``analyses`` 表加 ``user_id`` 列
------------------------------------------------------
第三阶段的 52 项测试依赖 ``Base.metadata`` 的表集合与 ``init_schema()`` 的幂等 create_all；
在共享 Base 上新增模型会改变 ``_clean_state`` 的 TRUNCATE 范围，也可能在未来触发
``alembic --autogenerate`` 的误判。因此第六阶段采用**独立表 + 独立 Base**：

    integration_analysis_links(analysis_id UNIQUE, user_id, created_at)

- 不修改第三阶段任何表结构与模型；
- 归属关系由第六阶段桥接层维护；
- 建表语句为 ``CREATE TABLE IF NOT EXISTS``（幂等、无破坏性）。
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy import DateTime, Index, String
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _new_id() -> str:
    return str(uuid.uuid4())


class IntegrationBase(DeclarativeBase):
    """集成层专用 Base，与第一/三/五阶段的 Base 完全隔离。"""


class AnalysisLink(IntegrationBase):
    """分析任务 ↔ 统一账号 的归属关系。"""

    __tablename__ = "integration_analysis_links"
    __table_args__ = (Index("ix_integration_analysis_links_user", "user_id", "created_at"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_new_id)
    analysis_id: Mapped[str] = mapped_column(String(36), unique=True, nullable=False, index=True)
    user_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)


DDL = """
CREATE TABLE IF NOT EXISTS integration_analysis_links (
    id VARCHAR(36) PRIMARY KEY,
    analysis_id VARCHAR(36) NOT NULL UNIQUE,
    user_id VARCHAR(36) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS ix_integration_analysis_links_user
    ON integration_analysis_links (user_id, created_at);
CREATE INDEX IF NOT EXISTS ix_integration_analysis_links_analysis
    ON integration_analysis_links (analysis_id);
"""
