"""业务时间工具：存储 UTC，业务日期按中国标准时间（Asia/Shanghai）计算。"""
from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

CN_TZ = ZoneInfo("Asia/Shanghai")


def utcnow() -> datetime:
    """返回无时区的 UTC 时间，便于 SQLite / PostgreSQL 行为一致。

    保留微秒精度：同一秒内连续落库的多条业务记录（打卡 → 阶段奖励 → 流水）
    必须能按 created_at 稳定区分先后，否则「最新一条流水」会因秒级并列而乱序。
    """
    return datetime.now(timezone.utc).replace(tzinfo=None)


def local_now() -> datetime:
    return datetime.now(CN_TZ)


def local_today() -> date:
    return local_now().date()


def iso_utc(value: datetime | None) -> str | None:
    if value is None:
        return None
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


def iso_date(value: date | None) -> str | None:
    return value.isoformat() if value else None


def add_days(value: date, days: int) -> date:
    return value + timedelta(days=days)
