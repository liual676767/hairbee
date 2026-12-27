"""Owner-scoped history. Persist only completed model exchanges."""
from sqlalchemy import select
from fastapi import HTTPException

from .models import UCAdvisorSession as Thread, UCUser
from .timeutil import utcnow, iso_utc


def page(db, owner, index=1):
    with db.session() as session:
        rows = session.scalars(select(Thread).where(Thread.user_id == owner)
            .order_by(Thread.updated_at.desc(), Thread.session_id)
            .offset((index - 1) * 20).limit(21)).all()
        return {"items": [{"id": r.session_id, "updated_at": iso_utc(r.updated_at),
                           "count": len(r.messages)} for r in rows[:20]], "more": len(rows) > 20}


def read(db, owner, sid):
    with db.session() as session:
        row = session.get(Thread, (owner, sid))
        return list(row.messages) if row else []


def append(db, owner, sid, previous, pair):
    with db.session() as session:
        if not session.get(UCUser, owner, with_for_update=True):
            raise HTTPException(409, "账户记录不可用")
        row = session.get(Thread, (owner, sid), with_for_update=True)
        if (row.messages if row else []) != previous:
            raise HTTPException(409, "会话已更新或删除，请刷新后重试")
        if row is None:
            row = Thread(user_id=owner, session_id=sid)
            session.add(row)
        row.messages = (previous + pair)[-20:]
        row.updated_at = utcnow()


def remove(db, owner, sid):
    with db.session() as session:
        row = session.get(Thread, (owner, sid), with_for_update=True)
        if row:
            session.delete(row)
    return {"deleted": bool(row)}
