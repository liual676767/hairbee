"""New uploads only. Old photos are never selected by directory traversal."""
from datetime import datetime, timedelta, timezone
import logging
from uuid import UUID

from sqlalchemy import select, update
from ..models import Photo
from ..models.ai_models import PhotoExpiry
from ..errors import ConflictError, NotFoundError

logger = logging.getLogger("hairbee.retention")


def schedule(session, photo, now):
    session.add(PhotoExpiry(photo_id=photo.id, analysis_id=photo.analysis_id,
                            due_at=now + timedelta(hours=24)))


def mark_due(session, ids, now):
    session.execute(update(PhotoExpiry).where(PhotoExpiry.analysis_id.in_(ids)).values(due_at=now))


def finish(rt, analysis_id, photo_id):
    relative = f"{UUID(analysis_id)}/{UUID(photo_id)}.jpg"
    rt.storage.delete(relative)
    if rt.storage.exists(relative):
        return False
    with rt.db.session() as session:
        ticket = session.get(PhotoExpiry, photo_id)
        if ticket and ticket.analysis_id == analysis_id:
            session.delete(ticket)
    return True


def sweep(rt, now=None):
    from .analysis_service import delete_photo
    now = now or datetime.now(timezone.utc)
    with rt.db.session() as session:
        tickets = session.execute(select(PhotoExpiry.analysis_id, PhotoExpiry.photo_id)
            .where(PhotoExpiry.due_at <= now).order_by(PhotoExpiry.due_at).limit(12)).all()
    for aid, pid in tickets:
        try:
            with rt.db.session() as session:
                present = session.get(Photo, pid) is not None
            if present:
                try:
                    delete_photo(rt, aid, pid, owner_verified=True)
                except (ConflictError, NotFoundError):
                    pass
            else:
                finish(rt, aid, pid)
        except Exception as exc:
            logger.warning("照片到期处理暂未完成 %s", type(exc).__name__)
        with rt.db.session() as session:
            ticket = session.get(PhotoExpiry, pid)
            if ticket:
                ticket.due_at = now + timedelta(minutes=5)
    return len(tickets)
