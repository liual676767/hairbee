"""北京时间工具：数据库存 UTC，业务日期按北京时间（UTC+8）计算。"""
from __future__ import annotations

from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

BEIJING_TZ = ZoneInfo("Asia/Shanghai")
UTC = timezone.utc


def now_utc() -> datetime:
    return datetime.now(UTC)


def now_beijing() -> datetime:
    return datetime.now(BEIJING_TZ)


def to_beijing(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=UTC)
    return dt.astimezone(BEIJING_TZ)


def beijing_today() -> date:
    return now_beijing().date()


def beijing_day_start_utc(day: date | None = None) -> datetime:
    """返回指定北京时间自然日 00:00 对应的 UTC 时间。"""
    target = day or beijing_today()
    local_midnight = datetime.combine(target, time.min, tzinfo=BEIJING_TZ)
    return local_midnight.astimezone(UTC)


def beijing_days_ago_start_utc(days: int) -> datetime:
    return beijing_day_start_utc(beijing_today() - timedelta(days=days))


def format_beijing(dt: datetime | None, fmt: str = "%Y-%m-%d %H:%M:%S") -> str | None:
    local = to_beijing(dt)
    return local.strftime(fmt) if local else None
