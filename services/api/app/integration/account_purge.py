"""第十一阶段：统一账号注销时的跨模块数据清除（AI 分析 / 照片文件 / 基础账号）。

背景
----
第五阶段 ``privacy_service.delete_account`` 只删除 ``uc_*`` 表与 ``uc_users`` 行；
在统一入口下真实身份在基础模块 ``users`` 表中，并且用户在第三阶段还拥有
分析任务、照片文件与报告。若不做联动清除：

- 已注销用户的登录凭证（JWT / refresh）仍可能继续使用；
- 分析报告、上传照片仍保留在磁盘与 AI 表中（违背「注销即删除个人数据」承诺）。

本模块由 ``privacy_service.delete_account`` 在删完 ``uc_*`` 数据后调用（幂等、可重复执行）。
"""

from __future__ import annotations

import logging
import uuid
from typing import Any

from sqlalchemy import delete, inspect, select, update
from sqlalchemy.orm import Session

logger = logging.getLogger("hairbee.integration.account_purge")

_runtime: Any = None


def register_runtime(runtime: Any) -> None:
    """由统一入口在 AI runtime 创建后登记，用于清理照片文件与快照缓存。"""
    global _runtime
    _runtime = runtime


def purge_unified_identity(user_id: str) -> dict[str, int]:
    """删除用户的 AI 分析（含照片文件）与基础账号；返回各类删除计数。"""
    from app.integration.analysis_router import _engine as link_engine
    from app.integration.auth_bridge import _foundation_engine
    from app.integration.models import AnalysisLink
    from app.models import Analysis, Photo
    from app.models.account import AuditLog, RefreshToken, User

    counts: dict[str, int] = {}
    uid = uuid.UUID(str(user_id))

    analysis_ids: list[str] = []
    with link_engine().connect() as conn:
        # A foundation + user_center installation may never have mounted AI.
        # When AI is configured, a missing link table must still be reported.
        if _runtime is not None or inspect(conn).has_table(AnalysisLink.__tablename__):
            analysis_ids = [
                str(row[0]) for row in conn.execute(
                    select(AnalysisLink.analysis_id).where(AnalysisLink.user_id == user_id)
                )
            ]
    counts["analyses"] = len(analysis_ids)

    files: list[str] = []
    if analysis_ids:
        with Session(link_engine()) as session:
            from app.services.photo_retention import mark_due
            from datetime import datetime, timezone
            mark_due(session, analysis_ids, datetime.now(timezone.utc))
            files = list(session.scalars(select(Photo.filename).where(Photo.analysis_id.in_(analysis_ids))))
            # 上报审计/费用日志脱钩后保留（AICall.analysis_id FK ON DELETE SET NULL）
            if inspect(session.connection()).has_table("ops_analysis_questionnaire_links"):
                from sqlalchemy import text
                session.execute(text("DELETE FROM ops_analysis_questionnaire_links WHERE analysis_id = ANY(:ids)"),
                                {"ids": analysis_ids})
            session.execute(delete(Analysis).where(Analysis.id.in_(analysis_ids)))
            session.execute(delete(AnalysisLink).where(AnalysisLink.user_id == user_id))
            session.commit()

    removed_files = 0
    if _runtime is not None:
        for filename in files:
            try:
                if _runtime.storage.exists(filename):
                    _runtime.storage.delete(filename)
                    if not _runtime.storage.exists(filename):
                        removed_files += 1
            except Exception as exc:  # noqa: BLE001 - 单个文件失败不阻断其余清理
                logger.warning("注销清理照片文件失败 %s", type(exc).__name__)
    for analysis_id in analysis_ids:
        if _runtime is not None:
            try:
                _runtime.cache.delete(_runtime.store.snapshot_key(analysis_id))
            except Exception as exc:  # noqa: BLE001
                logger.warning("注销清理快照缓存失败 analysis_id=%s err=%s", analysis_id, exc)
    counts["photo_files"] = removed_files

    with Session(_foundation_engine()) as session:
        # 审计日志保留（合规），但去除可识别身份的主体 ID
        session.execute(update(AuditLog).where(AuditLog.actor_id == uid, AuditLog.actor_type == 'user').values(actor_id=None, ip=None, resource_id=None))
        refresh_deleted = session.execute(
            delete(RefreshToken).where(RefreshToken.user_id == uid, RefreshToken.user_type == "user")
        ).rowcount
        user_deleted = session.execute(delete(User).where(User.id == uid)).rowcount
        session.commit()
    counts["refresh_tokens"] = int(refresh_deleted or 0)
    counts["foundation_user"] = int(user_deleted or 0)
    return counts


__all__ = ["purge_unified_identity", "register_runtime"]
