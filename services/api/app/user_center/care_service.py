"""21 天养护计划、每日打卡、打卡日历与连续打卡奖励。"""
from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .constants import CHECKIN_BASE_POINTS, PLAN_DAYS, PLAN_GOALS, PLAN_TASK_TEMPLATE, STREAK_REWARDS
from .errors import UCError
from .models import (
    UCCarePlan,
    UCCareTask,
    UCCheckin,
    UCCareJournal,
    UCDailyTasks,
    UCPointAccount,
    UCStreakRewardClaim,
    new_id,
)
from .notify import push_notification
from .points_service import award_points, ensure_point_account
from .schemas import JournalIn, CheckinCreateIn, PlanCreateIn
from .timeutil import iso_date, iso_utc, local_today, utcnow


# ----------------------------- 通用查询 -----------------------------
def checkin_dict(row: UCCheckin, today: date | None = None) -> dict[str, Any]:
    return {
        "id": row.id,
        "checkin_date": row.checkin_date.isoformat(),
        "plan_id": row.plan_id,
        "day_number": row.day_number,
        "note": row.note,
        "points_awarded": row.points_awarded,
        "is_today": bool(today and row.checkin_date == today),
        "created_at": iso_utc(row.created_at),
    }


def _checkin_dates(session: Session, user_id: str) -> list[date]:
    rows = session.scalars(
        select(UCCheckin.checkin_date)
        .where(UCCheckin.user_id == user_id)
        .order_by(UCCheckin.checkin_date.desc())
    ).all()
    return list(rows)


def compute_streak(dates_desc: list[date], today: date) -> int:
    """当前连续打卡天数：今天已打卡从今天回溯；今天未打卡则从昨天回溯（连续尚未中断）。"""
    date_set = set(dates_desc)
    if today in date_set:
        anchor = today
    elif (today - timedelta(days=1)) in date_set:
        anchor = today - timedelta(days=1)
    else:
        return 0
    streak = 0
    cursor = anchor
    while cursor in date_set:
        streak += 1
        cursor -= timedelta(days=1)
    return streak


def _current_streak(session: Session, user_id: str, today: date) -> int:
    return compute_streak(_checkin_dates(session, user_id), today)


# ----------------------------- 计划 -----------------------------
def _plan_checkin_map(session: Session, plan_id: str) -> dict[int, UCCheckin]:
    rows = session.scalars(
        select(UCCheckin).where(UCCheckin.plan_id == plan_id, UCCheckin.day_number.is_not(None))
    ).all()
    return {int(row.day_number): row for row in rows if row.day_number is not None}


def _refresh_plan_state(session: Session, plan: UCCarePlan, today: date) -> None:
    if plan.status != "active":
        return
    end_date = plan.start_date + timedelta(days=plan.duration_days - 1)
    if today <= end_date:
        return
    completed_days = len(_plan_checkin_map(session, plan.id))
    now = utcnow()
    plan.status = "completed" if completed_days >= plan.duration_days else "ended"
    plan.completed_at = now
    plan.updated_at = now
    if plan.status == "completed":
        body = "你在 21 天里完成了全部打卡，养护习惯已养成，记得回看发质趋势。"
    else:
        body = f"本期 21 天计划已结束，共完成 {completed_days} 天打卡。可以随时开启新一期计划。"
    push_notification(session, plan.user_id, "plan", "21 天养护计划已结束", body, link="/plan", created_at=now)


def _active_plan_raw(session: Session, user_id: str, today: date) -> UCCarePlan | None:
    plan = session.scalar(
        select(UCCarePlan)
        .where(UCCarePlan.user_id == user_id, UCCarePlan.status == "active")
        .order_by(UCCarePlan.start_date.desc(), UCCarePlan.created_at.desc())
        .limit(1)
    )
    if plan is not None and today > plan.start_date + timedelta(days=plan.duration_days - 1):
        _refresh_plan_state(session, plan, today)
        session.commit()
        return None
    return plan


def plan_detail(
    session: Session,
    plan: UCCarePlan,
    today: date,
    *,
    tasks: list[UCCareTask] | None = None,
    checkin_map: dict[int, UCCheckin] | None = None,
) -> dict[str, Any]:
    if tasks is None:
        tasks = session.scalars(
            select(UCCareTask).where(UCCareTask.plan_id == plan.id).order_by(UCCareTask.day_number.asc())
        ).all()
    if checkin_map is None:
        checkin_map = _plan_checkin_map(session, plan.id)
    end_date = plan.start_date + timedelta(days=plan.duration_days - 1)
    completed_days = len(checkin_map)

    if plan.status == "active":
        current_day = min(max((today - plan.start_date).days + 1, 1), plan.duration_days)
    elif plan.status == "completed":
        current_day = plan.duration_days
    else:
        current_day = min(max((today - plan.start_date).days + 1, 1), plan.duration_days)

    days: list[dict[str, Any]] = []
    today_task: dict[str, Any] | None = None
    for task in tasks:
        task_date = plan.start_date + timedelta(days=task.day_number - 1)
        linked = checkin_map.get(task.day_number)
        if linked is not None:
            state = "done"
        elif plan.status != "active":
            state = "missed" if task_date <= today else "upcoming"
        elif task_date == today:
            state = "today"
        elif task_date < today:
            state = "missed"
        else:
            state = "upcoming"
        day_info = {
            "day_number": task.day_number,
            "date": task_date.isoformat(),
            "title": task.title,
            "description": task.description,
            "category": task.category,
            "points": task.points,
            "state": state,
            "checkin_id": linked.id if linked else None,
            "note": linked.note if linked else "",
        }
        days.append(day_info)
        if task.day_number == current_day and plan.status == "active":
            today_task = {
                "day_number": task.day_number,
                "date": task_date.isoformat(),
                "title": task.title,
                "description": task.description,
                "category": task.category,
                "points": task.points,
                "done": linked is not None,
            }

    today_checkin = checkin_map.get(current_day) if plan.status == "active" else None
    status_labels = {"active": "进行中", "completed": "已完成", "ended": "已结束", "paused": "暂停中"}
    return {
        "id": plan.id,
        "title": plan.title,
        "goal": plan.goal,
        "goal_label": PLAN_GOALS.get(plan.goal, plan.goal),
        "start_date": plan.start_date.isoformat(),
        "end_date": end_date.isoformat(),
        "duration_days": plan.duration_days,
        "status": plan.status,
        "status_label": status_labels.get(plan.status, plan.status),
        "completed_days": completed_days,
        "progress_percent": round(completed_days / plan.duration_days * 100) if plan.duration_days else 0,
        "current_day": current_day,
        "today_task": today_task,
        "today_checked": bool(today_checkin),
        "today_checkin_id": today_checkin.id if today_checkin else None,
        "days": days,
        "created_at": iso_utc(plan.created_at),
        "completed_at": iso_utc(plan.completed_at),
    }


def list_plans(session: Session, user_id: str, today: date | None = None) -> dict[str, Any]:
    day = today or local_today()
    active = _active_plan_raw(session, user_id, day)
    active_detail = plan_detail(session, active, day) if active else None
    history_rows = session.scalars(
        select(UCCarePlan)
        .where(UCCarePlan.user_id == user_id, UCCarePlan.status != "active")
        .order_by(UCCarePlan.start_date.desc(), UCCarePlan.created_at.desc())
        .limit(20)
    ).all()
    # 第十一阶段：历史计划的任务与打卡一次性批量加载，避免每个历史计划 2 次额外查询（N+1）
    tasks_by_plan: dict[str, list[UCCareTask]] = {}
    checkins_by_plan: dict[str, dict[int, UCCheckin]] = {}
    history_ids = [row.id for row in history_rows]
    if history_ids:
        for task in session.scalars(
            select(UCCareTask)
            .where(UCCareTask.plan_id.in_(history_ids))
            .order_by(UCCareTask.day_number.asc())
        ).all():
            tasks_by_plan.setdefault(task.plan_id, []).append(task)
        for ci in session.scalars(
            select(UCCheckin).where(
                UCCheckin.plan_id.in_(history_ids), UCCheckin.day_number.is_not(None)
            )
        ).all():
            if ci.plan_id is not None and ci.day_number is not None:
                checkins_by_plan.setdefault(ci.plan_id, {})[int(ci.day_number)] = ci
    history = []
    for row in history_rows:
        detail = plan_detail(
            session,
            row,
            day,
            tasks=tasks_by_plan.get(row.id, []),
            checkin_map=checkins_by_plan.get(row.id, {}),
        )
        detail.pop("days", None)
        detail.pop("today_task", None)
        detail.pop("today_checkin_id", None)
        history.append(detail)
    return {"today": day.isoformat(), "active_plan": active_detail, "history": history}


def create_plan(session: Session, user_id: str, payload: PlanCreateIn, today: date | None = None) -> dict[str, Any]:
    day = today or local_today()
    active = _active_plan_raw(session, user_id, day)
    if active is not None:
        raise UCError(
            "ACTIVE_PLAN_EXISTS",
            "你已有一个进行中的 21 天养护计划，完成或结束后才能开启新计划",
            409,
            {"active_plan_id": active.id},
        )
    now = utcnow()
    plan = UCCarePlan(
        id=new_id(),
        user_id=user_id,
        title=payload.title,
        goal=payload.goal,
        start_date=day,
        duration_days=PLAN_DAYS,
        status="active",
        created_at=now,
        updated_at=now,
    )
    session.add(plan)
    try:
        session.flush()
    except IntegrityError as exc:
        session.rollback()
        raise UCError("ACTIVE_PLAN_EXISTS", "已有进行中的养护计划", 409) from exc
    for index, (category, title, description) in enumerate(PLAN_TASK_TEMPLATE[:PLAN_DAYS], start=1):
        session.add(
            UCCareTask(
                plan_id=plan.id,
                day_number=index,
                title=title,
                description=description,
                category=category,
                points=CHECKIN_BASE_POINTS,
            )
        )
    # 若今天已在计划外打过卡，则自动计入新计划第 1 天，避免重复打卡或进度丢失。
    existing_today = session.scalar(
        select(UCCheckin).where(UCCheckin.user_id == user_id, UCCheckin.checkin_date == day)
    )
    if existing_today is not None and existing_today.plan_id is None:
        existing_today.plan_id = plan.id
        existing_today.day_number = 1
    push_notification(
        session,
        user_id,
        "plan",
        "21 天养护计划已开启",
        f"「{payload.title}」从今天开始，连续 21 天每天完成一个小任务并打卡，逐步养成适合自己的养护节奏。",
        link="/plan",
        created_at=now,
    )
    try:
        session.commit()
    except IntegrityError as exc:
        # 第十一阶段：并发双击 / 重复提交时由 uq_uc_care_plans_active_user 唯一索引兜底
        session.rollback()
        raise UCError(
            "ACTIVE_PLAN_EXISTS",
            "你已有一个进行中的 21 天养护计划，完成或结束后才能开启新计划",
            409,
        ) from exc
    session.refresh(plan)
    return {"message": "21 天养护计划已开启", "plan": plan_detail(session, plan, day)}


def get_plan(session: Session, user_id: str, plan_id: str, today: date | None = None) -> dict[str, Any]:
    day = today or local_today()
    plan = session.scalar(select(UCCarePlan).where(UCCarePlan.id == plan_id, UCCarePlan.user_id == user_id))
    if plan is None:
        raise UCError("PLAN_NOT_FOUND", "养护计划不存在或无权访问", 404)
    return {"plan": plan_detail(session, plan, day)}


def set_plan_status(session: Session, user_id: str, plan_id: str, status: str) -> dict[str, Any]:
    """暂停保留原起止日，恢复不会为漏掉的任务补打卡。"""
    today = local_today()
    plan = session.scalar(
        select(UCCarePlan).where(UCCarePlan.id == plan_id, UCCarePlan.user_id == user_id).with_for_update()
    )
    if plan is None:
        raise UCError("PLAN_NOT_FOUND", "养护计划不存在或无权访问", 404)
    if plan.status not in {"active", "paused"} or today >= plan.start_date + timedelta(days=plan.duration_days):
        raise UCError("PLAN_ENDED", "此计划已结束，请开启新计划", 409)
    if plan.status != status:
        plan.status = status
        plan.updated_at = utcnow()
        try:
            session.commit()
        except IntegrityError as exc:
            session.rollback()
            raise UCError("ACTIVE_PLAN_EXISTS", "请先暂停当前计划", 409) from exc
    return {"plan": plan_detail(session, plan, today)}


def daily_tasks(session: Session, user_id: str, done: list[str] | None = None) -> dict[str, Any]:
    today = local_today()
    if done is not None:
        if session.get_bind().dialect.name == "sqlite":
            from sqlalchemy.dialects.sqlite import insert
        else:
            from sqlalchemy.dialects.postgresql import insert
        stmt = insert(UCDailyTasks).values(user_id=user_id, task_date=today, done=done)
        session.execute(stmt.on_conflict_do_update(
            index_elements=[UCDailyTasks.user_id, UCDailyTasks.task_date],
            set_={"done": stmt.excluded.done},
        ))
        session.commit()
        return {"done": done}
    row = session.get(UCDailyTasks, (user_id, today))
    return {"done": row.done if row else []}


def edit_checkin(session: Session, user_id: str, checkin_id: str, note: str) -> dict[str, Any]:
    row = session.scalar(
        select(UCCheckin).where(UCCheckin.id == checkin_id, UCCheckin.user_id == user_id).with_for_update()
    )
    if row is None:
        raise UCError("CHECKIN_NOT_FOUND", "打卡记录不存在", 404)
    row.note = note
    session.commit()
    return {"checkin": checkin_dict(row, local_today())}


# ----------------------------- 打卡 -----------------------------
def checkin_today(session: Session, user_id: str, today: date | None = None) -> dict[str, Any]:
    day = today or local_today()
    plan = _active_plan_raw(session, user_id, day)
    row = session.scalar(select(UCCheckin).where(UCCheckin.user_id == user_id, UCCheckin.checkin_date == day))
    dates = _checkin_dates(session, user_id)
    streak = compute_streak(dates, day)
    rewards = rewards_payload(session, user_id, day)
    return {
        "today": day.isoformat(),
        "checked_in": row is not None,
        "checkin": checkin_dict(row, day) if row else None,
        "current_streak": streak,
        "base_points": CHECKIN_BASE_POINTS,
        "plan": plan_detail(session, plan, day) if plan else None,
        "rewards": rewards,
        "claimable_milestones": [tier["milestone"] for tier in rewards["tiers"] if tier["status"] == "claimable"],
    }


def create_checkin(
    session: Session, user_id: str, payload: CheckinCreateIn, today: date | None = None
) -> dict[str, Any]:
    day = today or local_today()
    plan = _active_plan_raw(session, user_id, day)
    existing = session.scalar(select(UCCheckin).where(UCCheckin.user_id == user_id, UCCheckin.checkin_date == day))
    if existing is not None:
        raise UCError(
            "ALREADY_CHECKED_IN",
            "今天已经打过卡了，明天继续保持",
            409,
            {"checkin_id": existing.id, "checkin_date": existing.checkin_date.isoformat()},
        )

    now = utcnow()
    plan_id: str | None = None
    day_number: int | None = None
    if plan is not None:
        day_number = (day - plan.start_date).days + 1
        if 1 <= day_number <= plan.duration_days:
            plan_id = plan.id
        else:
            day_number = None

    checkin = UCCheckin(
        user_id=user_id,
        plan_id=plan_id,
        day_number=day_number,
        checkin_date=day,
        note=payload.note,
        points_awarded=CHECKIN_BASE_POINTS,
        created_at=now,
    )
    session.add(checkin)
    try:
        session.flush()
    except IntegrityError as exc:
        session.rollback()
        raise UCError("ALREADY_CHECKED_IN", "今天已经打过卡了，明天继续保持", 409) from exc

    try:
        ledger, created = award_points(
            session,
            user_id,
            CHECKIN_BASE_POINTS,
            "checkin",
            f"每日打卡 · {day.month}月{day.day}日",
            f"checkin:{user_id}:{day.isoformat()}",
            ref_type="checkin",
            ref_id=checkin.id,
            created_at=now,
        )
    except IntegrityError as exc:
        session.rollback()
        raise UCError("ALREADY_CHECKED_IN", "今天已经打过卡了，明天继续保持", 409) from exc
    if not created:  # 幂等键已存在：说明奖励已发过，回滚本次打卡
        session.rollback()
        raise UCError("ALREADY_CHECKED_IN", "今天已经打过卡了，明天继续保持", 409)

    dates = _checkin_dates(session, user_id)
    streak = compute_streak(dates, day)
    claimed_milestones = set(
        session.scalars(select(UCStreakRewardClaim.milestone).where(UCStreakRewardClaim.user_id == user_id)).all()
    )
    newly_claimable: list[int] = []
    for milestone in sorted(STREAK_REWARDS):
        if streak >= milestone and milestone not in claimed_milestones:
            newly_claimable.append(milestone)
        # 刚达到档位当天提醒一次，之后不重复打扰。
        if streak == milestone and milestone not in claimed_milestones:
            push_notification(
                session,
                user_id,
                "reward",
                f"连续打卡 {milestone} 天，奖励可领取",
                f"你已连续打卡 {milestone} 天，可领取 {STREAK_REWARDS[milestone]} 蜜豆。每个档位仅可领取一次。",
                link="/rewards",
                created_at=now,
            )

    plan_after = None
    if plan is not None:
        if (
            day_number == plan.duration_days
            and plan.status == "active"
            and len(_plan_checkin_map(session, plan.id)) == plan.duration_days
        ):
            plan.status = "completed"
            plan.completed_at = now
            plan.updated_at = now
            push_notification(
                session,
                user_id,
                "plan",
                "21 天养护计划完成",
                f"你完成了「{plan.title}」第 21 天打卡，快去看看这 21 天的发质趋势与报告对比吧。",
                link="/trends",
                created_at=now,
            )
        session.flush()
        plan_after = plan_detail(session, plan, day)

    try:
        session.commit()
    except IntegrityError as exc:
        session.rollback()
        raise UCError("ALREADY_CHECKED_IN", "今天已经打过卡了，明天继续保持", 409) from exc
    session.refresh(checkin)
    account = ensure_point_account(session, user_id)
    rewards = rewards_payload(session, user_id, day)
    return {
        "message": f"打卡成功，蜜豆 +{CHECKIN_BASE_POINTS}",
        "today": day.isoformat(),
        "checkin": checkin_dict(checkin, day),
        "points_awarded": CHECKIN_BASE_POINTS,
        "points_balance": account.balance,
        "current_streak": streak,
        "newly_claimable_milestones": newly_claimable,
        "rewards": rewards,
        "plan": plan_after,
    }


def checkin_calendar(
    session: Session, user_id: str, year: int, month: int, today: date | None = None
) -> dict[str, Any]:
    day = today or local_today()
    if year < 2000 or year > 2100 or month < 1 or month > 12:
        raise UCError("INVALID_MONTH", "年份需在 2000–2100 之间，月份需在 1–12 之间", 400)
    start = date(year, month, 1)
    next_month = date(year + 1, 1, 1) if month == 12 else date(year, month + 1, 1)
    last_day = (next_month - timedelta(days=1)).day
    rows = session.scalars(
        select(UCCheckin).where(
            UCCheckin.user_id == user_id,
            UCCheckin.checkin_date >= start,
            UCCheckin.checkin_date < next_month,
        )
    ).all()
    by_date = {row.checkin_date: row for row in rows}
    days: list[dict[str, Any]] = []
    for number in range(1, last_day + 1):
        current = date(year, month, number)
        row = by_date.get(current)
        days.append(
            {
                "date": current.isoformat(),
                "day": number,
                "checked": row is not None,
                "is_today": current == day,
                "is_future": current > day,
                "checkin_id": row.id if row else None,
                "plan_day": row.day_number if row else None,
                "points": row.points_awarded if row else 0,
                "note": row.note if row else "",
            }
        )
    return {
        "year": year,
        "month": month,
        "today": day.isoformat(),
        "first_weekday": start.weekday(),  # 周一=0
        "days": days,
        "checked_days": len(rows),
        "total_points": sum(row.points_awarded for row in rows),
    }


# ----------------------------- 连续打卡奖励 -----------------------------
def rewards_payload(session: Session, user_id: str, today: date | None = None) -> dict[str, Any]:
    day = today or local_today()
    streak = _current_streak(session, user_id, day)
    claims = {
        row.milestone: row
        for row in session.scalars(select(UCStreakRewardClaim).where(UCStreakRewardClaim.user_id == user_id)).all()
    }
    tiers: list[dict[str, Any]] = []
    for milestone in sorted(STREAK_REWARDS):
        claim = claims.get(milestone)
        if claim is not None:
            status, label = "claimed", "已领取"
        elif streak >= milestone:
            status, label = "claimable", "可领取"
        else:
            status, label = "locked", "未达成"
        tiers.append(
            {
                "milestone": milestone,
                "points": STREAK_REWARDS[milestone],
                "status": status,
                "status_label": label,
                "claimed_at": iso_utc(claim.claimed_at) if claim else None,
                "progress": min(streak, milestone),
                "remaining": max(milestone - streak, 0),
            }
        )
    return {
        "current_streak": streak,
        "claimed_points_total": sum(tier["points"] for tier in tiers if tier["status"] == "claimed"),
        "claimable_points_total": sum(tier["points"] for tier in tiers if tier["status"] == "claimable"),
        "tiers": tiers,
        "rule": "每日打卡 +5 蜜豆；连续打卡 3 / 7 / 14 / 21 天可分别领取 10 / 20 / 40 / 80 蜜豆，每个档位仅可领取一次。",
    }


def claim_streak_reward(session: Session, user_id: str, milestone: int, today: date | None = None) -> dict[str, Any]:
    day = today or local_today()
    if milestone not in STREAK_REWARDS:
        raise UCError("INVALID_MILESTONE", "奖励档位不存在", 400, {"allowed": sorted(STREAK_REWARDS)})
    streak = _current_streak(session, user_id, day)
    if streak < milestone:
        raise UCError(
            "STREAK_NOT_REACHED",
            f"连续打卡达到 {milestone} 天后才可领取，当前已连续 {streak} 天",
            409,
            {"current_streak": streak, "required": milestone, "remaining": milestone - streak},
        )
    existing = session.scalar(
        select(UCStreakRewardClaim).where(
            UCStreakRewardClaim.user_id == user_id, UCStreakRewardClaim.milestone == milestone
        )
    )
    if existing is not None:
        raise UCError(
            "REWARD_ALREADY_CLAIMED",
            "该连续打卡奖励已领取，不能重复领取",
            409,
            {"milestone": milestone, "claimed_at": iso_utc(existing.claimed_at), "points": existing.points},
        )

    points = STREAK_REWARDS[milestone]
    now = utcnow()
    claim = UCStreakRewardClaim(
        id=new_id(), user_id=user_id, milestone=milestone, points=points, claimed_at=now
    )
    session.add(claim)
    try:
        session.flush()
    except IntegrityError as exc:
        session.rollback()
        raise UCError("REWARD_ALREADY_CLAIMED", "该连续打卡奖励已领取，不能重复领取", 409) from exc

    try:
        ledger, created = award_points(
            session,
            user_id,
            points,
            "streak_reward",
            f"连续打卡 {milestone} 天奖励",
            f"streak:{user_id}:{milestone}",
            ref_type="streak_reward",
            ref_id=str(milestone),
            created_at=now,
        )
    except IntegrityError as exc:
        session.rollback()
        raise UCError("REWARD_ALREADY_CLAIMED", "该连续打卡奖励已领取，不能重复领取", 409) from exc
    if not created:
        session.rollback()
        raise UCError("REWARD_ALREADY_CLAIMED", "该连续打卡奖励已领取，不能重复领取", 409)

    push_notification(
        session,
        user_id,
        "reward",
        f"连续打卡 {milestone} 天奖励已到账",
        f"{points} 蜜豆已发放至你的账户，当前余额可在「蜜豆积分」查看。",
        link="/points",
        created_at=now,
    )
    try:
        session.commit()
    except IntegrityError as exc:
        session.rollback()
        raise UCError("REWARD_ALREADY_CLAIMED", "该连续打卡奖励已领取，不能重复领取", 409) from exc
    account = ensure_point_account(session, user_id)
    return {
        "message": f"已领取连续打卡 {milestone} 天奖励，蜜豆 +{points}",
        "milestone": milestone,
        "points_awarded": points,
        "points_balance": account.balance,
        "rewards": rewards_payload(session, user_id, day),
    }


def journal_page(session: Session, user_id: str, page: int, size: int = 21) -> dict:
    rows = session.execute(
        select(UCCheckin.checkin_date, UCCareJournal.details)
        .join(UCCareJournal, UCCareJournal.checkin_id == UCCheckin.id)
        .where(UCCheckin.user_id == user_id)
        .order_by(UCCheckin.checkin_date.desc()).offset((page - 1) * size).limit(size + 1)
    ).all()
    return {"today": local_today().isoformat(), "has_more": len(rows) > size,
            "items": [{"day": day.isoformat(), **details} for day, details in rows[:size]]}


def update_journal(session: Session, user_id: str, day: date, payload: JournalIn | None) -> dict:
    if payload is not None and day != local_today():
        raise UCError("DAY_CHANGED", "服务端日期已变化，请刷新后重新填写", 409)
    checkin = session.scalar(select(UCCheckin).where(
        UCCheckin.user_id == user_id, UCCheckin.checkin_date == day
    ).with_for_update())
    if not checkin:
        raise UCError("NO_CHECKIN", "未找到本人的当日打卡", 404)
    row = session.get(UCCareJournal, checkin.id)
    if payload is None:
        if row:
            session.delete(row)
    else:
        details = payload.model_dump(exclude={"day"})
        if row:
            row.details = details
        else:
            session.add(UCCareJournal(checkin_id=checkin.id, details=details))
    session.commit()
    return {"day": day.isoformat(), "saved": payload is not None}
