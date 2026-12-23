"""蜜豆积分账户与幂等入账。"""
from __future__ import annotations

from datetime import datetime

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .models import UCPointAccount, UCPointLedger
from .timeutil import iso_utc, utcnow


def ensure_point_account(session: Session, user_id: str) -> UCPointAccount:
    account = session.get(UCPointAccount, user_id)
    if account is not None:
        return account
    account = UCPointAccount(user_id=user_id, balance=0, total_earned=0, total_spent=0)
    try:
        with session.begin_nested():
            session.add(account)
            session.flush()
    except IntegrityError:
        account = session.get(UCPointAccount, user_id)
        if account is None:
            raise
    return account


def award_points(
    session: Session,
    user_id: str,
    amount: int,
    entry_type: str,
    title: str,
    idempotency_key: str,
    *,
    ref_type: str | None = None,
    ref_id: str | None = None,
    created_at: datetime | None = None,
) -> tuple[UCPointLedger, bool]:
    """按 idempotency_key 幂等入账（不提交事务）。

    返回 (ledger, created)。若同一幂等键已存在，返回已有流水且 created=False。
    并发下依赖 uc_point_ledger.idempotency_key 唯一约束兜底：调用方需捕获 IntegrityError
    并回滚事务后按「已领取」处理。
    """
    existing = session.scalar(select(UCPointLedger).where(UCPointLedger.idempotency_key == idempotency_key))
    if existing is not None:
        return existing, False
    ensure_point_account(session, user_id)
    # 第十一阶段：SELECT ... FOR UPDATE 行锁串行化同一账户的余额变更，
    # 避免「打卡 + 连续奖励」等并发入账读同一余额后互相覆盖（流水两条、余额只加一次）。
    # populate_existing 确保等锁后重新读取最新已提交的余额。
    account = session.scalar(
        select(UCPointAccount)
        .where(UCPointAccount.user_id == user_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    if account is None:  # pragma: no cover - ensure_point_account 已保证存在
        raise RuntimeError("积分账户初始化失败")
    account.balance = account.balance + amount
    if amount >= 0:
        account.total_earned = account.total_earned + amount
    else:
        account.total_spent = account.total_spent + (-amount)
    account.updated_at = utcnow()
    ledger = UCPointLedger(
        user_id=user_id,
        amount=amount,
        balance_after=account.balance,
        entry_type=entry_type,
        title=title,
        ref_type=ref_type,
        ref_id=ref_id,
        idempotency_key=idempotency_key,
        created_at=created_at or utcnow(),
    )
    session.add(ledger)
    session.flush()
    return ledger, True


def ledger_dict(entry: UCPointLedger) -> dict[str, object]:
    return {
        "id": entry.id,
        "amount": entry.amount,
        "balance_after": entry.balance_after,
        "entry_type": entry.entry_type,
        "title": entry.title,
        "ref_type": entry.ref_type,
        "ref_id": entry.ref_id,
        "created_at": iso_utc(entry.created_at),
    }
