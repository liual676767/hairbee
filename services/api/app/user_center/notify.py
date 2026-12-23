"""站内通知写入辅助。"""
from __future__ import annotations

from datetime import datetime

from sqlalchemy.orm import Session

from .models import UCNotification
from .timeutil import utcnow


def push_notification(
    session: Session,
    user_id: str,
    category: str,
    title: str,
    body: str,
    link: str | None = None,
    *,
    is_read: bool = False,
    created_at: datetime | None = None,
) -> UCNotification:
    now = created_at or utcnow()
    item = UCNotification(
        user_id=user_id,
        category=category,
        title=title[:80],
        body=body[:400],
        link=link,
        is_read=is_read,
        read_at=now if is_read else None,
        created_at=now,
    )
    session.add(item)
    return item


def notification_dict(item: UCNotification) -> dict[str, object]:
    from .timeutil import iso_utc

    return {
        "id": item.id,
        "category": item.category,
        "title": item.title,
        "body": item.body,
        "link": item.link,
        "is_read": bool(item.is_read),
        "read_at": iso_utc(item.read_at),
        "created_at": iso_utc(item.created_at),
    }
