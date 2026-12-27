"""个人中心独立数据模型（统一 uc_ 表前缀，与并行任务零表名冲突）。

所有表只通过外键关联 uc_users；不修改既有 analyses / reports 等表结构。
"""
from __future__ import annotations

from datetime import date, datetime
from typing import Any

from sqlalchemy import (
    JSON,
    Boolean,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from ..models import Base, new_id
from .timeutil import utcnow


class UCUser(Base):
    __tablename__ = "uc_users"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    username: Mapped[str] = mapped_column(String(32), nullable=False, unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    nickname: Mapped[str] = mapped_column(String(40), default="", nullable=False)
    avatar: Mapped[str] = mapped_column(String(24), default="sprout", nullable=False)
    gender: Mapped[str] = mapped_column(String(16), default="secret", nullable=False)
    birthday: Mapped[date | None] = mapped_column(Date, nullable=True)
    hair_type: Mapped[str] = mapped_column(String(24), default="", nullable=False)
    scalp_type: Mapped[str] = mapped_column(String(24), default="", nullable=False)
    bio: Mapped[str] = mapped_column(String(200), default="", nullable=False)
    phone: Mapped[str | None] = mapped_column(String(20), nullable=True, unique=True, index=True)
    phone_verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=False), nullable=True)
    status: Mapped[str] = mapped_column(String(16), default="active", nullable=False, index=True)
    invite_code_used: Mapped[str | None] = mapped_column(String(16), nullable=True)
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=False), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=False), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=False), default=utcnow, onupdate=utcnow, nullable=False
    )


class UCToken(Base):
    __tablename__ = "uc_tokens"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("uc_users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=False), nullable=False)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=False), nullable=True)
    user_agent: Mapped[str] = mapped_column(String(200), default="", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=False), default=utcnow, nullable=False)


class UCVerificationCode(Base):
    __tablename__ = "uc_verification_codes"
    __table_args__ = (Index("ix_uc_codes_user_purpose", "user_id", "purpose", "created_at"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("uc_users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    phone: Mapped[str] = mapped_column(String(20), nullable=False)
    purpose: Mapped[str] = mapped_column(String(24), default="bind_phone", nullable=False)
    code_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=False), nullable=False)
    consumed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=False), nullable=True)
    attempts: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=False), default=utcnow, nullable=False)


class UCFavorite(Base):
    __tablename__ = "uc_favorites"
    __table_args__ = (UniqueConstraint("user_id", "item_type", "item_id", name="uq_uc_fav_user_item"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("uc_users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    item_type: Mapped[str] = mapped_column(String(16), nullable=False)
    item_id: Mapped[str] = mapped_column(String(64), nullable=False)
    title: Mapped[str] = mapped_column(String(80), nullable=False)
    subtitle: Mapped[str] = mapped_column(String(200), default="", nullable=False)
    meta: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=False), default=utcnow, nullable=False)


class UCReport(Base):
    __tablename__ = "uc_reports"
    __table_args__ = (Index("ix_uc_reports_user_date", "user_id", "report_date"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("uc_users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    title: Mapped[str] = mapped_column(String(80), nullable=False)
    source: Mapped[str] = mapped_column(String(24), default="analysis", nullable=False)
    source_ref: Mapped[str | None] = mapped_column(String(64), nullable=True)
    report_date: Mapped[date] = mapped_column(Date, nullable=False)
    overall_score: Mapped[int] = mapped_column(Integer, nullable=False)
    metrics: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    summary: Mapped[str] = mapped_column(Text, default="", nullable=False)
    recommendations: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=False), default=utcnow, nullable=False)


class UCPointAccount(Base):
    __tablename__ = "uc_point_accounts"

    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("uc_users.id", ondelete="CASCADE"), primary_key=True
    )
    balance: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    total_earned: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    total_spent: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=False), default=utcnow, onupdate=utcnow, nullable=False
    )


class UCPointLedger(Base):
    __tablename__ = "uc_point_ledger"
    __table_args__ = (
        Index("ix_uc_ledger_user_created", "user_id", "created_at"),
        UniqueConstraint("idempotency_key", name="uq_uc_ledger_idempotency"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("uc_users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    amount: Mapped[int] = mapped_column(Integer, nullable=False)
    balance_after: Mapped[int] = mapped_column(Integer, nullable=False)
    entry_type: Mapped[str] = mapped_column(String(24), nullable=False)
    title: Mapped[str] = mapped_column(String(80), nullable=False)
    ref_type: Mapped[str | None] = mapped_column(String(24), nullable=True)
    ref_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    idempotency_key: Mapped[str] = mapped_column(String(128), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=False), default=utcnow, nullable=False)


class UCCouponTemplate(Base):
    __tablename__ = "uc_coupon_templates"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    code: Mapped[str] = mapped_column(String(32), nullable=False, unique=True, index=True)
    title: Mapped[str] = mapped_column(String(60), nullable=False)
    description: Mapped[str] = mapped_column(String(200), default="", nullable=False)
    coupon_type: Mapped[str] = mapped_column(String(16), default="cash", nullable=False)
    amount_cents: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    min_spend_cents: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    valid_days: Mapped[int] = mapped_column(Integer, default=30, nullable=False)
    stock: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    claimed_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    status: Mapped[str] = mapped_column(String(16), default="active", nullable=False)
    sort_order: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=False), default=utcnow, nullable=False)


class UCUserCoupon(Base):
    __tablename__ = "uc_user_coupons"
    __table_args__ = (
        UniqueConstraint("user_id", "template_id", name="uq_uc_coupon_user_template"),
        Index("ix_uc_user_coupons_user_status", "user_id", "status"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("uc_users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    template_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("uc_coupon_templates.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    status: Mapped[str] = mapped_column(String(16), default="unused", nullable=False)
    source: Mapped[str] = mapped_column(String(24), default="coupon_center", nullable=False)
    claimed_at: Mapped[datetime] = mapped_column(DateTime(timezone=False), default=utcnow, nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=False), nullable=False)
    used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=False), nullable=True)


class UCMembershipPlan(Base):
    __tablename__ = "uc_membership_plans"

    code: Mapped[str] = mapped_column(String(24), primary_key=True)
    name: Mapped[str] = mapped_column(String(40), nullable=False)
    tier: Mapped[str] = mapped_column(String(16), nullable=False)
    price_cents: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    original_price_cents: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    duration_days: Mapped[int] = mapped_column(Integer, default=30, nullable=False)
    benefits: Mapped[list[str]] = mapped_column(JSON, default=list)
    badge: Mapped[str] = mapped_column(String(24), default="", nullable=False)
    status: Mapped[str] = mapped_column(String(16), default="active", nullable=False)
    sort_order: Mapped[int] = mapped_column(Integer, default=0, nullable=False)


class UCMembership(Base):
    __tablename__ = "uc_memberships"

    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("uc_users.id", ondelete="CASCADE"), primary_key=True
    )
    plan_code: Mapped[str] = mapped_column(
        String(24), ForeignKey("uc_membership_plans.code", ondelete="RESTRICT"), nullable=False
    )
    status: Mapped[str] = mapped_column(String(16), default="active", nullable=False)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=False), nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=False), nullable=False)
    auto_renew: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    source: Mapped[str] = mapped_column(String(24), default="seed_demo", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=False), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=False), default=utcnow, onupdate=utcnow, nullable=False
    )


class UCCarePlan(Base):
    __tablename__ = "uc_care_plans"
    __table_args__ = (
        Index("ix_uc_care_plans_user_status", "user_id", "status"),
        # 第十一阶段：每用户同一时刻最多一个 active 计划（并发创建由数据库兜底）
        Index(
            "uq_uc_care_plans_active_user",
            "user_id",
            unique=True,
            postgresql_where=text("status = 'active'"),
            sqlite_where=text("status = 'active'"),
        ),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("uc_users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    title: Mapped[str] = mapped_column(String(40), nullable=False)
    goal: Mapped[str] = mapped_column(String(24), nullable=False)
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    duration_days: Mapped[int] = mapped_column(Integer, default=21, nullable=False)
    status: Mapped[str] = mapped_column(String(16), default="active", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=False), default=utcnow, nullable=False)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=False), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=False), default=utcnow, onupdate=utcnow, nullable=False
    )


class UCCareTask(Base):
    __tablename__ = "uc_care_tasks"
    __table_args__ = (UniqueConstraint("plan_id", "day_number", name="uq_uc_task_plan_day"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    plan_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("uc_care_plans.id", ondelete="CASCADE"), nullable=False, index=True
    )
    day_number: Mapped[int] = mapped_column(Integer, nullable=False)
    title: Mapped[str] = mapped_column(String(60), nullable=False)
    description: Mapped[str] = mapped_column(String(200), default="", nullable=False)
    category: Mapped[str] = mapped_column(String(24), nullable=False)
    points: Mapped[int] = mapped_column(Integer, default=5, nullable=False)


class UCDailyTasks(Base):
    """Task completion is independent of the daily points transaction."""
    __tablename__ = "uc_daily_tasks"

    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("uc_users.id", ondelete="CASCADE"), primary_key=True
    )
    task_date: Mapped[date] = mapped_column(Date, primary_key=True)
    done: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)


class UCCheckin(Base):
    __tablename__ = "uc_checkins"
    __table_args__ = (
        UniqueConstraint("user_id", "checkin_date", name="uq_uc_checkin_user_date"),
        Index("ix_uc_checkin_user_date", "user_id", "checkin_date"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("uc_users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    plan_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("uc_care_plans.id", ondelete="SET NULL"), nullable=True, index=True
    )
    day_number: Mapped[int | None] = mapped_column(Integer, nullable=True)
    checkin_date: Mapped[date] = mapped_column(Date, nullable=False)
    note: Mapped[str] = mapped_column(String(200), default="", nullable=False)
    points_awarded: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=False), default=utcnow, nullable=False)


class UCStreakRewardClaim(Base):
    __tablename__ = "uc_streak_reward_claims"
    __table_args__ = (UniqueConstraint("user_id", "milestone", name="uq_uc_streak_claim_user_milestone"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("uc_users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    milestone: Mapped[int] = mapped_column(Integer, nullable=False)
    points: Mapped[int] = mapped_column(Integer, nullable=False)
    claimed_at: Mapped[datetime] = mapped_column(DateTime(timezone=False), default=utcnow, nullable=False)


class UCNotification(Base):
    __tablename__ = "uc_notifications"
    __table_args__ = (Index("ix_uc_notifications_user_created", "user_id", "created_at"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("uc_users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    category: Mapped[str] = mapped_column(String(24), default="system", nullable=False)
    title: Mapped[str] = mapped_column(String(80), nullable=False)
    body: Mapped[str] = mapped_column(String(400), default="", nullable=False)
    link: Mapped[str | None] = mapped_column(String(120), nullable=True)
    is_read: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    read_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=False), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=False), default=utcnow, nullable=False)


class UCFeedback(Base):
    __tablename__ = "uc_feedback"
    __table_args__ = (
        Index("ix_uc_feedback_created_at", "created_at"),
        Index("ix_uc_feedback_status_created", "status", "created_at"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("uc_users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    category: Mapped[str] = mapped_column(String(24), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    contact: Mapped[str] = mapped_column(String(60), default="", nullable=False)
    status: Mapped[str] = mapped_column(String(16), default="open", nullable=False)
    reply: Mapped[str | None] = mapped_column(Text, nullable=True)
    replied_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=False), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=False), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=False), default=utcnow, onupdate=utcnow, nullable=False
    )


class UCPrivacyConsent(Base):
    __tablename__ = "uc_privacy_consents"
    __table_args__ = (UniqueConstraint("user_id", "consent_type", name="uq_uc_consent_user_type"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("uc_users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    consent_type: Mapped[str] = mapped_column(String(40), nullable=False)
    version: Mapped[str] = mapped_column(String(20), nullable=False)
    granted: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    granted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=False), nullable=True)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=False), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=False), default=utcnow, onupdate=utcnow, nullable=False
    )


class UCDataDeletionRequest(Base):
    __tablename__ = "uc_data_deletion_requests"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("uc_users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    scopes: Mapped[list[str]] = mapped_column(JSON, default=list)
    deleted_counts: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    status: Mapped[str] = mapped_column(String(16), default="completed", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=False), default=utcnow, nullable=False)
    completed_at: Mapped[datetime] = mapped_column(DateTime(timezone=False), default=utcnow, nullable=False)


class UCAccountDeletionAudit(Base):
    """账号注销审计仅保留随机请求号、时间和删除计数，不保留可识别个人身份的信息。"""

    __tablename__ = "uc_account_deletion_audit"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    deleted_counts: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=False), default=utcnow, nullable=False)


class UCInviteCode(Base):
    __tablename__ = "uc_invite_codes"

    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("uc_users.id", ondelete="CASCADE"), primary_key=True
    )
    code: Mapped[str] = mapped_column(String(16), nullable=False, unique=True, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=False), default=utcnow, nullable=False)


class UCInviteRecord(Base):
    __tablename__ = "uc_invite_records"
    __table_args__ = (Index("ix_uc_invite_inviter_created", "inviter_id", "created_at"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    inviter_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("uc_users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    invitee_user_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("uc_users.id", ondelete="SET NULL"), nullable=True, unique=True
    )
    invitee_label: Mapped[str] = mapped_column(String(40), nullable=False)
    status: Mapped[str] = mapped_column(String(16), default="registered", nullable=False)
    reward_status: Mapped[str] = mapped_column(String(16), default="unconfigured", nullable=False)
    reward_points: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=False), default=utcnow, nullable=False)


class UCCareJournal(Base):
    """One optional journal per actual check-in, with the same deletion boundary."""
    __tablename__ = "uc_care_journals"
    checkin_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("uc_checkins.id", ondelete="CASCADE"), primary_key=True
    )
    details: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)


class UCAdvisorSession(Base):
    __tablename__ = "uc_advisor_sessions"
    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("uc_users.id", ondelete="CASCADE"), primary_key=True
    )
    session_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    messages: Mapped[list[dict[str, Any]]] = mapped_column(JSON, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=False), nullable=False)
