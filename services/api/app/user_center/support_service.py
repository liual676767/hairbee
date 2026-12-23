"""通知提醒与意见反馈。"""
from __future__ import annotations

from typing import Any

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from .constants import FEEDBACK_CATEGORIES
from .errors import UCError
from .models import UCFeedback, UCNotification
from .notify import notification_dict, push_notification
from .schemas import FeedbackCreateIn
from .timeutil import iso_utc, utcnow


# ----------------------------- 通知 -----------------------------
def _unread_count(session: Session, user_id: str) -> int:
    return int(
        session.scalar(
            select(func.count()).select_from(UCNotification).where(
                UCNotification.user_id == user_id, UCNotification.is_read.is_(False)
            )
        )
        or 0
    )


def list_notifications(session: Session, user_id: str, filter_name: str = "all") -> dict[str, Any]:
    if filter_name not in {"all", "unread"}:
        raise UCError("INVALID_FILTER", "通知筛选仅支持 all 或 unread", 400)
    total = int(
        session.scalar(select(func.count()).select_from(UCNotification).where(UCNotification.user_id == user_id)) or 0
    )
    unread = _unread_count(session, user_id)
    stmt = select(UCNotification).where(UCNotification.user_id == user_id)
    if filter_name == "unread":
        stmt = stmt.where(UCNotification.is_read.is_(False))
    rows = session.scalars(stmt.order_by(UCNotification.created_at.desc(), UCNotification.id.desc()).limit(100)).all()
    return {
        "items": [notification_dict(row) for row in rows],
        "total": total,
        "unread_count": unread,
        "filter": filter_name,
    }


def mark_notification_read(session: Session, user_id: str, notification_id: str) -> dict[str, Any]:
    item = session.scalar(
        select(UCNotification).where(UCNotification.id == notification_id, UCNotification.user_id == user_id)
    )
    if item is None:
        raise UCError("NOTIFICATION_NOT_FOUND", "通知不存在或无权访问", 404)
    if not item.is_read:
        item.is_read = True
        item.read_at = utcnow()
        session.commit()
        session.refresh(item)
    return {
        "message": "已标记为已读",
        "notification": notification_dict(item),
        "unread_count": _unread_count(session, user_id),
    }


def mark_all_notifications_read(session: Session, user_id: str) -> dict[str, Any]:
    result = session.execute(
        update(UCNotification)
        .where(UCNotification.user_id == user_id, UCNotification.is_read.is_(False))
        .values(is_read=True, read_at=utcnow())
    )
    session.commit()
    return {"message": "全部通知已标记为已读", "updated": int(result.rowcount or 0), "unread_count": 0}


# ----------------------------- 反馈 -----------------------------
def feedback_dict(row: UCFeedback) -> dict[str, Any]:
    return {
        "id": row.id,
        "category": row.category,
        "category_label": FEEDBACK_CATEGORIES.get(row.category, row.category),
        "content": row.content,
        "contact": row.contact,
        "status": row.status,
        "status_label": {"open": "处理中", "replied": "已回复", "closed": "已关闭"}.get(row.status, row.status),
        "reply": row.reply,
        "replied_at": iso_utc(row.replied_at),
        "created_at": iso_utc(row.created_at),
    }


def list_feedback(session: Session, user_id: str) -> dict[str, Any]:
    rows = session.scalars(
        select(UCFeedback).where(UCFeedback.user_id == user_id).order_by(UCFeedback.created_at.desc())
    ).all()
    return {
        "items": [feedback_dict(row) for row in rows],
        "total": len(rows),
        "categories": [{"value": key, "label": label} for key, label in FEEDBACK_CATEGORIES.items()],
    }


def create_feedback(session: Session, user_id: str, payload: FeedbackCreateIn) -> dict[str, Any]:
    now = utcnow()
    row = UCFeedback(
        user_id=user_id,
        category=payload.category,
        content=payload.content,
        contact=payload.contact,
        status="open",
        created_at=now,
        updated_at=now,
    )
    session.add(row)
    push_notification(
        session,
        user_id,
        "system",
        "意见反馈已提交",
        "我们已收到你的反馈，会尽快处理。处理结果将在「意见反馈」中展示。",
        link="/feedback",
        created_at=now,
    )
    session.commit()
    session.refresh(row)
    return {"message": "反馈已提交，感谢你的建议", "feedback": feedback_dict(row)}
