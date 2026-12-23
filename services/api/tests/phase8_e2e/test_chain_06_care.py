"""链路六：21 天养护 —— 建立养护计划 → 每日打卡 → 蜜豆到账 → 阶段奖励 → 日历更新 → 个人中心同步。

真实用户一天只能打卡一次；为了在同一次运行内验证到第 21 天的完整生命周期，
测试在相邻“自然日”之间用时间旅行夹具把「已有打卡日期 / 计划开始日期 / 打卡流水幂等键」
整体前移一天，再调用真实 HTTP 打卡接口。接口、余额、账本、奖励、日历与数据库仍全部真实落库。
"""
from __future__ import annotations

from datetime import date, timedelta

from . import harness, support
from .harness import dig, unwrap

MILESTONE_POINTS = {3: 10, 7: 20, 14: 40, 21: 80}
CHECKIN_POINTS = 5


def _shift_one_day_back(db, uid: str, plan_id: str) -> None:
    """时间旅行夹具：把该用户已有打卡、计划开始日期与打卡流水幂等键整体前移一天。

    PostgreSQL 对唯一索引是逐行检查的：行数变多后，`SET checkin_date = checkin_date - 1`
    可能先处理后面的行而撞上尚未移动的前一行（uq_uc_checkin_user_date / 幂等键唯一索引）。
    所以先整体挪到一个不与现有数据重叠的临时区间，再统一挪到目标日期；最终净值仍是 -1 天。
    账本幂等键同理：先改成临时键，再按最新打卡日期重写。
    """
    db.execute("update uc_checkins set checkin_date = checkin_date + 366 where user_id = %s", (uid,))
    db.execute("update uc_checkins set checkin_date = checkin_date - 367 where user_id = %s", (uid,))
    db.execute("update uc_care_plans set start_date = start_date - 1 where id = %s", (plan_id,))
    db.execute(
        "update uc_point_ledger set idempotency_key = 'shift:' || idempotency_key where ref_type = 'checkin' and user_id = %s",
        (uid,),
    )
    db.execute(
        "update uc_point_ledger l set idempotency_key = 'checkin:' || l.user_id || ':' || to_char(c.checkin_date, 'YYYY-MM-DD') "
        "from uc_checkins c where l.ref_type = 'checkin' and l.ref_id = c.id and l.user_id = %s",
        (uid,),
    )


def _tier(rewards_payload: dict, milestone: int) -> dict:
    for tier in (rewards_payload or {}).get("tiers") or []:
        if tier.get("milestone") == milestone:
            return tier
    return {}


def test_chain_06_care(api, db, rec, state):
    rec.begin("chain-06", "链路六：21 天养护",
              "建立养护计划 → 每日打卡 → 蜜豆到账 → 阶段奖励 → 日历更新 → 个人中心同步")
    try:
        u = support.primary_user(api, state)
        token, uid = u["token"], u["user_id"]

        # ---------- 0. 起点：账户与养护状态 ----------
        ov0 = support.uc(api, token, "GET", "/overview")
        ov0d = ov0["data"] or {}
        base_balance = int(dig(ov0d, "stats", "points_balance") or 0)
        base_earned = int(db.scalar("select total_earned from uc_point_accounts where user_id = %s", (uid,)) or 0)
        base_ledger = int(db.scalar("select count(*) from uc_point_ledger where user_id = %s", (uid,)) or 0)
        base_checkin_days = int(db.scalar("select count(*) from uc_checkins where user_id = %s", (uid,)) or 0)
        today = date.fromisoformat(str(ov0d.get("server_date")))
        rec.check("起点基线：此前链路未产生养护计划/打卡记录（计划数 0）",
                  int(db.scalar("select count(*) from uc_care_plans where user_id = %s", (uid,)) or 0) == 0
                  and base_checkin_days == 0 and ov0d.get("plan") is None,
                  expected="uc_care_plans=0, uc_checkins=0, overview.plan=None",
                  actual=f"plans={db.scalar('select count(*) from uc_care_plans where user_id = %s', (uid,))} checkins={base_checkin_days} "
                         f"balance={base_balance} ledger={base_ledger} server_date={today}")
        if base_checkin_days != 0:
            rec.skip("21 天养护链路", f"primary user 已有 {base_checkin_days} 次打卡历史，余额基线不再确定，跳过以保持断言可复现")
            rec.end("前置状态不满足，链路六跳过")
            return

        # ---------- 1. 建立养护计划 ----------
        cr = support.uc(api, token, "POST", "/plans", {"title": "21天控油清爽养护计划", "goal": "oil_control"})
        cd = cr["data"] or {}
        plan = cd.get("plan") or {}
        plan_id = plan.get("id")
        rec.check("建立养护计划：POST /user-center/plans 返回 201 并返回 21 天计划",
                  cr["status"] == 201 and bool(plan_id) and plan.get("duration_days") == 21
                  and plan.get("goal") == "oil_control" and plan.get("goal_label") == "控油清爽"
                  and plan.get("status") == "active" and plan.get("start_date") == today.isoformat(),
                  expected="201; plan{id, duration_days:21, goal:oil_control, status:active, start_date:today}",
                  actual=f"status={cr['status']} plan_id={plan_id} duration={plan.get('duration_days')} goal={plan.get('goal')} "
                         f"status={plan.get('status')} start={plan.get('start_date')} msg={cd.get('message')}",
                  evidence={"plan_brief": {k: plan.get(k) for k in ("id", "title", "goal", "goal_label", "start_date", "end_date", "duration_days", "status", "current_day", "completed_days", "progress_percent")}})
        rec.check("计划生成 21 天任务，第 1 天任务即今日任务",
                  len(plan.get("days") or []) == 21 and plan.get("current_day") == 1
                  and bool(plan.get("today_task")) and plan["today_task"].get("day_number") == 1
                  and plan["today_task"].get("date") == today.isoformat(),
                  expected="days=21; current_day=1; today_task.day_number=1 且 date=today",
                  actual=f"days={len(plan.get('days') or [])} current_day={plan.get('current_day')} today_task={support.dumps(plan.get('today_task'))}")

        p_row = db.one("select id, user_id, status, duration_days, goal, start_date, completed_at from uc_care_plans where id = %s", (plan_id,)) if plan_id else None
        rec.check("计划落库：uc_care_plans 行 status=active、duration_days=21、start_date=today",
                  bool(p_row) and p_row["status"] == "active" and p_row["duration_days"] == 21
                  and str(p_row["start_date"]) == today.isoformat() and p_row["user_id"] == uid and p_row["completed_at"] is None,
                  expected="status=active, duration_days=21, start_date=today, completed_at=NULL",
                  actual=support.dumps(p_row))
        task_rows = db.query("select day_number, title, points from uc_care_tasks where plan_id = %s order by day_number", (plan_id,))
        rec.check("计划任务落库：uc_care_tasks 共 21 条、day_number=1..21 连续且第 1 天标题与接口一致",
                  [t["day_number"] for t in task_rows] == list(range(1, 22))
                  and (not plan.get("today_task") or task_rows[0]["title"] == plan["today_task"].get("title")),
                  expected="21 行；day_number 1..21；day1.title==today_task.title",
                  actual=f"rows={len(task_rows)} first={support.dumps(task_rows[:2])}")

        # 重复建计划应被拒绝
        dup_plan = support.uc(api, token, "POST", "/plans", {"title": "重复计划", "goal": "repair_damage"})
        db_plans = int(db.scalar("select count(*) from uc_care_plans where user_id = %s", (uid,)) or 0)
        rec.check("重复建立活跃计划被拒绝（409 ACTIVE_PLAN_EXISTS）且数据库未新增计划",
                  dup_plan["status"] == 409 and support.err_code(dup_plan["payload"]) == "ACTIVE_PLAN_EXISTS" and db_plans == 1,
                  expected="409 / ACTIVE_PLAN_EXISTS / uc_care_plans 仍为 1",
                  actual=f"status={dup_plan['status']} code={support.err_code(dup_plan['payload'])} db_plans={db_plans} msg={support.dumps(dup_plan['payload'])[:160]}")

        # 个人中心同步：overview.plan 出现
        ov1 = support.uc(api, token, "GET", "/overview")["data"] or {}
        rec.check("个人中心同步：overview.plan 已出现新计划（id 一致、第 1 天、0/21、未打卡）",
                  dig(ov1, "plan", "id") == plan_id and dig(ov1, "plan", "current_day") == 1
                  and dig(ov1, "plan", "completed_days") == 0 and dig(ov1, "plan", "today_checked") is False
                  and dig(ov1, "checkin", "checked_in_today") is False and dig(ov1, "checkin", "current_streak") == 0,
                  expected="plan.id=新建计划; current_day=1; completed_days=0; today_checked=false; checked_in_today=false",
                  actual=f"plan={support.dumps(ov1.get('plan'))} checkin={support.dumps(ov1.get('checkin'))}")

        # ---------- 2. 第 1 天打卡 ----------
        ck1 = support.uc(api, token, "POST", "/checkins", {"note": "第1天：温和清洁 + 头皮按摩 3 分钟"})
        c1 = ck1["data"] or {}
        rec.check("第 1 天打卡成功：201、+5 蜜豆、连续 1 天、day_number=1、余额=基线+5",
                  ck1["status"] == 201 and c1.get("points_awarded") == CHECKIN_POINTS
                  and c1.get("current_streak") == 1 and c1.get("newly_claimable_milestones") == []
                  and dig(c1, "checkin", "day_number") == 1 and dig(c1, "checkin", "checkin_date") == today.isoformat()
                  and c1.get("points_balance") == base_balance + CHECKIN_POINTS
                  and dig(c1, "plan", "completed_days") == 1,
                  expected=f"201; points_awarded=5; streak=1; balance={base_balance}+5; checkin.day_number=1; plan.completed_days=1",
                  actual=f"status={ck1['status']} awarded={c1.get('points_awarded')} streak={c1.get('current_streak')} "
                         f"newly={c1.get('newly_claimable_milestones')} balance={c1.get('points_balance')} "
                         f"checkin={support.dumps(c1.get('checkin'))} msg={c1.get('message')}")

        ck_row = db.one("select id, user_id, plan_id, day_number, checkin_date, points_awarded from uc_checkins where user_id = %s and checkin_date = %s", (uid, today))
        rec.check("第 1 天打卡落库：uc_checkins 行存在且 date=today、day_number=1、plan_id 关联、points_awarded=5",
                  bool(ck_row) and ck_row["day_number"] == 1 and ck_row["plan_id"] == plan_id
                  and ck_row["points_awarded"] == CHECKIN_POINTS and str(ck_row["checkin_date"]) == today.isoformat()
                  and ck_row["id"] == dig(c1, "checkin", "id"),
                  expected="uc_checkins 行 day_number=1, plan_id=计划, date=today, points=5",
                  actual=support.dumps(ck_row))
        led1 = db.one("select id, user_id, amount, balance_after, entry_type, title, ref_type, ref_id, idempotency_key from uc_point_ledger where user_id = %s and ref_type = 'checkin' and ref_id = %s", (uid, dig(c1, "checkin", "id")))
        acct1 = db.one("select user_id, balance, total_earned, total_spent from uc_point_accounts where user_id = %s", (uid,))
        rec.check("蜜豆到账（数据库）：uc_point_ledger 新增打卡流水 +5、balance_after=基线+5、幂等键登记；账户余额/累计收入同步",
                  bool(led1) and led1["amount"] == CHECKIN_POINTS and led1["balance_after"] == base_balance + CHECKIN_POINTS
                  and led1["entry_type"] == "checkin" and led1["idempotency_key"] == f"checkin:{uid}:{today.isoformat()}"
                  and bool(acct1) and acct1["balance"] == base_balance + CHECKIN_POINTS
                  and acct1["total_earned"] == base_earned + CHECKIN_POINTS,
                  expected=f"ledger +5 / balance_after={base_balance + CHECKIN_POINTS} / key=checkin:{uid}:{today.isoformat()}；account.balance={base_balance + CHECKIN_POINTS}",
                  actual=f"ledger={support.dumps(led1)} account={support.dumps(acct1)}")

        # 个人中心同步（打卡后）
        ov2 = support.uc(api, token, "GET", "/overview")["data"] or {}
        rec.check("个人中心同步：打卡后 overview 的蜜豆、打卡天数、计划进度（1/21=5%）、今日已打卡、连续天数均为最新值",
                  dig(ov2, "stats", "points_balance") == base_balance + CHECKIN_POINTS
                  and dig(ov2, "stats", "checkin_days") == 1
                  and dig(ov2, "plan", "completed_days") == 1 and dig(ov2, "plan", "progress_percent") == 5
                  and dig(ov2, "plan", "today_checked") is True and dig(ov2, "plan", "today_task", "done") is True
                  and dig(ov2, "checkin", "checked_in_today") is True and dig(ov2, "checkin", "current_streak") == 1
                  and dig(ov2, "checkin", "today_checkin", "id") == dig(c1, "checkin", "id"),
                  expected="points_balance=105? 即 基线+5；checkin_days=1；completed_days=1；progress_percent=5；today_checked=true；current_streak=1",
                  actual=f"stats={support.dumps(ov2.get('stats'))} plan={support.dumps({k: dig(ov2, 'plan', k) for k in ('completed_days', 'progress_percent', 'today_checked', 'current_streak')})} checkin={support.dumps({k: dig(ov2, 'checkin', k) for k in ('checked_in_today', 'current_streak', 'claimable_milestones')})}")

        # 同一天重复打卡 → 拒绝且不重复入账
        dup_ck = support.uc(api, token, "POST", "/checkins", {"note": "重复打卡"})
        ck_cnt = int(db.scalar("select count(*) from uc_checkins where user_id = %s", (uid,)) or 0)
        led_cnt = int(db.scalar("select count(*) from uc_point_ledger where user_id = %s", (uid,)) or 0)
        bal_after_dup = int(db.scalar("select balance from uc_point_accounts where user_id = %s", (uid,)) or 0)
        rec.check("同日重复打卡被拒绝（409 ALREADY_CHECKED_IN），且 uc_checkins 仍 1 行、账本不增、蜜豆不重复入账",
                  dup_ck["status"] == 409 and support.err_code(dup_ck["payload"]) == "ALREADY_CHECKED_IN"
                  and ck_cnt == 1 and led_cnt == base_ledger + 1 and bal_after_dup == base_balance + CHECKIN_POINTS,
                  expected=f"409/ALREADY_CHECKED_IN; checkins=1; ledger={base_ledger + 1}; balance={base_balance + CHECKIN_POINTS}",
                  actual=f"status={dup_ck['status']} code={support.err_code(dup_ck['payload'])} checkins={ck_cnt} ledger={led_cnt} balance={bal_after_dup}")

        # 未达档位领奖 → 拒绝
        early = support.uc(api, token, "POST", "/checkins/rewards/claim", {"milestone": 3})
        bad = support.uc(api, token, "POST", "/checkins/rewards/claim", {"milestone": 5})
        rec.check("未达 3 天领奖被拒（409 STREAK_NOT_REACHED）；不存在的档位被拒（400 INVALID_MILESTONE）；未生成奖励记录",
                  early["status"] == 409 and support.err_code(early["payload"]) == "STREAK_NOT_REACHED"
                  and bad["status"] == 400 and support.err_code(bad["payload"]) == "INVALID_MILESTONE"
                  and int(db.scalar("select count(*) from uc_streak_reward_claims where user_id = %s", (uid,)) or 0) == 0,
                  expected="streak=1 领 milestone=3 → 409 STREAK_NOT_REACHED；milestone=5 → 400 INVALID_MILESTONE；claims=0",
                  actual=f"early={early['status']}/{support.err_code(early['payload'])} bad={bad['status']}/{support.err_code(bad['payload'])} claims={db.scalar('select count(*) from uc_streak_reward_claims where user_id = %s', (uid,))}")

        # ---------- 3. 连续 21 天：每日打卡 → 蜜豆到账 → 阶段奖励 ----------
        expected_balance = base_balance + CHECKIN_POINTS
        claimed: dict[int, int] = {}
        day_issues: list[str] = []
        ledger_issues: list[str] = []
        reward_issues: list[str] = []
        claim_records: list[dict] = []
        progress_samples: list[dict] = []

        for day in range(2, 22):
            _shift_one_day_back(db, uid, plan_id)
            ck = support.uc(api, token, "POST", "/checkins", {"note": f"第{day}天：按计划完成护理任务"})
            d = ck["data"] or {}
            expected_balance += CHECKIN_POINTS
            expected_newly = [m for m in MILESTONE_POINTS if day >= m and m not in claimed and day == m]
            if not (ck["status"] == 201 and d.get("points_awarded") == CHECKIN_POINTS and d.get("current_streak") == day
                    and dig(d, "checkin", "day_number") == day and d.get("points_balance") == expected_balance
                    and sorted(d.get("newly_claimable_milestones") or []) == expected_newly):
                day_issues.append(f"day{day}: status={ck['status']} streak={d.get('current_streak')} day_number={dig(d, 'checkin', 'day_number')} "
                                  f"balance={d.get('points_balance')} expected_balance={expected_balance} newly={d.get('newly_claimable_milestones')} expected_newly={expected_newly} msg={support.dumps(d)[:120]}")

            run_row = db.one("select id, plan_id, day_number, checkin_date, points_awarded from uc_checkins where user_id = %s and checkin_date = %s", (uid, today))
            if not (run_row and run_row["day_number"] == day and run_row["plan_id"] == plan_id and run_row["points_awarded"] == CHECKIN_POINTS
                    and run_row["id"] == dig(d, "checkin", "id")):
                ledger_issues.append(f"day{day}: uc_checkins 行不符 {support.dumps(run_row)}")
            else:
                led = db.one("select amount, balance_after, entry_type, idempotency_key from uc_point_ledger where user_id = %s and ref_type = 'checkin' and ref_id = %s", (uid, run_row["id"]))
                acct = db.one("select balance from uc_point_accounts where user_id = %s", (uid,))
                if not (led and led["amount"] == CHECKIN_POINTS and led["balance_after"] == expected_balance
                        and led["idempotency_key"] == f"checkin:{uid}:{today.isoformat()}" and led["entry_type"] == "checkin"
                        and acct and acct["balance"] == expected_balance):
                    ledger_issues.append(f"day{day}: 流水/账户不符 ledger={support.dumps(led)} acct={support.dumps(acct)} expected_balance={expected_balance}")

            if day in MILESTONE_POINTS:
                pts = MILESTONE_POINTS[day]
                rw = support.uc(api, token, "GET", "/checkins/rewards")["data"] or {}
                tier_at = _tier(rw, day)
                tiers_ok = tier_at.get("status") == "claimable" and tier_at.get("points") == pts and rw.get("current_streak") == day
                for m in MILESTONE_POINTS:
                    if m < day and _tier(rw, m).get("status") != "claimed":
                        tiers_ok = False
                    if m > day and _tier(rw, m).get("status") != "locked":
                        tiers_ok = False
                claim = support.uc(api, token, "POST", "/checkins/rewards/claim", {"milestone": day})
                cdd = claim["data"] or {}
                expected_balance += pts
                claim2 = support.uc(api, token, "POST", "/checkins/rewards/claim", {"milestone": day})
                claim_row = db.one("select id, user_id, milestone, points from uc_streak_reward_claims where user_id = %s and milestone = %s", (uid, day))
                reward_led = db.one("select amount, balance_after, entry_type, title, idempotency_key from uc_point_ledger where user_id = %s and ref_type = 'streak_reward' and ref_id = %s", (uid, str(day)))
                acct_after = db.one("select balance, total_earned from uc_point_accounts where user_id = %s", (uid,))
                ok = (tiers_ok and claim["status"] == 200 and cdd.get("points_awarded") == pts and cdd.get("milestone") == day
                      and cdd.get("points_balance") == expected_balance
                      and claim2["status"] == 409 and support.err_code(claim2["payload"]) == "REWARD_ALREADY_CLAIMED"
                      and bool(claim_row) and claim_row["points"] == pts
                      and bool(reward_led) and reward_led["amount"] == pts and reward_led["balance_after"] == expected_balance
                      and reward_led["entry_type"] == "streak_reward"
                      and reward_led["idempotency_key"] == f"streak:{uid}:{day}"
                      and bool(acct_after) and acct_after["balance"] == expected_balance)
                if not ok:
                    reward_issues.append(
                        f"milestone{day}: tiers_ok={tiers_ok} tier={support.dumps(tier_at)} claim={claim['status']}/pts={cdd.get('points_awarded')}/bal={cdd.get('points_balance')} expected_bal={expected_balance} "
                        f"dup={claim2['status']}/{support.err_code(claim2['payload'])} claim_row={support.dumps(claim_row)} led={support.dumps(reward_led)} acct={support.dumps(acct_after)}")
                claimed[day] = pts
                claim_records.append({"milestone": day, "claim_status": claim["status"], "points_awarded": cdd.get("points_awarded"),
                                      "points_balance": cdd.get("points_balance"), "duplicate_claim_status": claim2["status"],
                                      "duplicate_claim_code": support.err_code(claim2["payload"])})

            if day in (3, 7, 14, 21):
                ovs = support.uc(api, token, "GET", "/overview")["data"] or {}
                progress_samples.append({
                    "day": day,
                    "overview_balance": dig(ovs, "stats", "points_balance"),
                    "checkin_days": dig(ovs, "stats", "checkin_days"),
                    "plan_status": dig(ovs, "plan", "status"),
                    "completed_days": dig(ovs, "plan", "completed_days"),
                    "progress": dig(ovs, "plan", "progress_percent"),
                    "streak": dig(ovs, "checkin", "current_streak"),
                    "claimable": dig(ovs, "checkin", "claimable_milestones"),
                })
                prog = progress_samples[-1]
                if not (prog["overview_balance"] == expected_balance and prog["checkin_days"] == day
                        and prog["streak"] == day and prog["claimable"] == []):
                    reward_issues.append(f"day{day}: overview 同步异常 {support.dumps(prog)} expected_balance={expected_balance}")

        rec.check(f"第 2–21 天连续打卡全部成功（共 20 次）：每笔 201、+5 蜜豆、连续天数/计划天数递增、余额逐日累计正确",
                  not day_issues, expected="20 次打卡均 201、points_awarded=5、current_streak=day_number=day、points_balance=前一日+5、newly_claimable 恰为到达档位",
                  actual="全部通过" if not day_issues else " | ".join(day_issues[:6]), evidence={"issue_count": len(day_issues)})
        rec.check("每日打卡落库与流水一致：uc_checkins 21 天逐日一行（day_number=1..21 且关联计划），每笔 uc_point_ledger +5 且 balance_after=账户余额",
                  not ledger_issues, expected="每天有 checkin 行与一条 +5 流水，幂等键 checkin:{uid}:{当天}，账户余额=流水 balance_after",
                  actual="全部通过" if not ledger_issues else " | ".join(ledger_issues[:6]), evidence={"issue_count": len(ledger_issues)})
        rec.check("阶段奖励：第 3/7/14/21 天档位状态由 locked→claimable、领取成功入账、重复领取 409、未到档位保持 locked，蜜豆账户与流水同步",
                  not reward_issues, expected="tiers 状态正确；每档领取 +10/+20/+40/+80；重复领取 409 REWARD_ALREADY_CLAIMED；streak_reward 流水与 claims 行落库；overview 余额/天数/连续天数同步",
                  actual="全部通过" if not reward_issues else " | ".join(reward_issues[:6]),
                  evidence={"claims": claim_records, "progress_samples": progress_samples})
        state["care_plan_id"] = plan_id
        state["care_claims"] = claim_records

        # ---------- 4. 完成态：计划自动 completed ----------
        p_end = db.one("select status, completed_at, start_date from uc_care_plans where id = %s", (plan_id,))
        rec.check("第 21 天打卡后计划自动完成：uc_care_plans.status=completed、completed_at 非空、start_date=today-20",
                  bool(p_end) and p_end["status"] == "completed" and p_end["completed_at"] is not None
                  and str(p_end["start_date"]) == (today - timedelta(days=20)).isoformat(),
                  expected=f"status=completed, completed_at 非空, start_date={today - timedelta(days=20)}",
                  actual=support.dumps(p_end))
        last_day = support.uc(api, token, "GET", f"/plans/{plan_id}")["data"] or {}
        last_plan = last_day.get("plan") or last_day
        rec.check("计划详情收口：status=completed、completed_days=21、progress_percent=100、21 天任务全部标记 done",
                  last_plan.get("status") == "completed" and last_plan.get("completed_days") == 21
                  and last_plan.get("progress_percent") == 100 and len(last_plan.get("days") or []) == 21
                  and all(d.get("state") == "done" and d.get("checkin_id") for d in (last_plan.get("days") or [])),
                  expected="status=completed; completed_days=21; progress_percent=100; days 21 且 state 全为 done 并带 checkin_id",
                  actual=f"status={last_plan.get('status')} completed_days={last_plan.get('completed_days')} progress={last_plan.get('progress_percent')} "
                         f"days={len(last_plan.get('days') or [])} done={sum(1 for d in (last_plan.get('days') or []) if d.get('state') == 'done')}")

        # ---------- 5. 数据库总账 ----------
        ck_total = int(db.scalar("select count(*) from uc_checkins where user_id = %s", (uid,)) or 0)
        ck_sum = int(db.scalar("select coalesce(sum(points_awarded), 0) from uc_checkins where user_id = %s", (uid,)) or 0)
        ck_distinct_days = int(db.scalar("select count(distinct day_number) from uc_checkins where user_id = %s", (uid,)) or 0)
        ck_range = db.one("select min(checkin_date) as mn, max(checkin_date) as mx from uc_checkins where user_id = %s", (uid,))
        ck_min, ck_max = (ck_range or {}).get("mn"), (ck_range or {}).get("mx")
        rec.check("打卡表总账：uc_checkins 共 21 行、day_number 去重 21 个、日期覆盖 today-20…today、打卡蜜豆合计 105",
                  ck_total == 21 and ck_distinct_days == 21 and ck_sum == 105
                  and str(ck_min) == (today - timedelta(days=20)).isoformat() and str(ck_max) == today.isoformat(),
                  expected="21 行 / 21 个 day_number / 105 蜜豆 / 日期连续覆盖 21 天",
                  actual=f"rows={ck_total} distinct_days={ck_distinct_days} points_sum={ck_sum} range={ck_min}..{ck_max}")

        claims_rows = db.query("select milestone, points from uc_streak_reward_claims where user_id = %s order by milestone", (uid,))
        led_rows = db.query("select entry_type, amount, balance_after from uc_point_ledger where user_id = %s order by created_at, id", (uid,))
        acct_end = db.one("select balance, total_earned, total_spent from uc_point_accounts where user_id = %s", (uid,))
        expected_final = base_balance + 105 + 150
        types = {}
        for r in led_rows:
            types[r["entry_type"]] = types.get(r["entry_type"], 0) + 1
        rec.check("奖励与账本总账：4 条奖励记录合计 150 蜜豆；流水 26 条（1 欢迎 + 21 打卡 + 4 奖励，合计 355）；账户 balance=total_earned=355、total_spent=0",
                  claims_rows == [{"milestone": 3, "points": 10}, {"milestone": 7, "points": 20}, {"milestone": 14, "points": 40}, {"milestone": 21, "points": 80}]
                  and len(led_rows) == base_ledger + 25 and types.get("checkin") == 21 and types.get("streak_reward") == 4
                  and sum(r["amount"] for r in led_rows) == expected_final
                  and bool(acct_end) and acct_end["balance"] == expected_final and acct_end["total_earned"] == expected_final and acct_end["total_spent"] == 0
                  and led_rows[-1]["balance_after"] == expected_final,
                  expected=f"claims=4(150)；ledger {base_ledger}+25 条合计 {expected_final}；balance=total_earned={expected_final}；total_spent=0；最后一条 balance_after={expected_final}",
                  actual=f"claims={support.dumps(claims_rows)} ledger={len(led_rows)} types={types} ledger_sum={sum(r['amount'] for r in led_rows)} account={support.dumps(acct_end)} last_balance_after={led_rows[-1]['balance_after'] if led_rows else None}")

        # ---------- 6. 蜜豆积分页（前端数据源） ----------
        pts_view = support.uc(api, token, "GET", "/points")["data"] or {}
        p_entries = pts_view.get("entries") or []
        ck_entries = [e for e in p_entries if e.get("entry_type") == "checkin"]
        rw_entries = [e for e in p_entries if e.get("entry_type") == "streak_reward"]
        rec.check("蜜豆页视图 /points 与库一致：balance=total_earned=355、entries 显示 26 条（打卡 21 + 奖励 4 + 欢迎 1）",
                  pts_view.get("balance") == expected_final and pts_view.get("total_earned") == expected_final
                  and pts_view.get("total_spent") == 0 and len(p_entries) == len(led_rows)
                  and len(ck_entries) == 21 and len(rw_entries) == 4,
                  expected=f"balance={expected_final}; entries={len(led_rows)}（checkin 21 / streak_reward 4 / welcome 1）",
                  actual=f"balance={pts_view.get('balance')} earned={pts_view.get('total_earned')} spent={pts_view.get('total_spent')} entries={len(p_entries)} checkin_entries={len(ck_entries)} reward_entries={len(rw_entries)}")
        rec.check("蜜豆页可见余额最高一条流水（按时间倒序）balance_after 与账户余额一致，且存在「连续打卡 21 天奖励」",
                  bool(p_entries) and p_entries[0].get("balance_after") == expected_final
                  and any(str(e.get("title") or "").find("21") >= 0 and e.get("amount") == 80 for e in rw_entries),
                  expected=f"entries[0].balance_after={expected_final}；存在 21 天奖励 +80 记录",
                  actual=support.dumps(p_entries[:2])[:400])

        # ---------- 7. 日历更新 ----------
        expected_dates = {today - timedelta(days=i): 21 - i for i in range(21)}  # date -> day_number
        months = sorted({(d.year, d.month) for d in expected_dates})
        cal_state: dict = {}
        cal_issues: list[str] = []
        seen_checked: dict[str, int] = {}
        for y, m in months:
            cal = support.uc(api, token, "GET", "/checkins/calendar", params={"year": y, "month": m})
            cald = cal["data"] or {}
            days = cald.get("days") or []
            in_month = [d for d in days if (d.get("checked"))]
            if cal["status"] != 200 or cald.get("year") != y or cald.get("month") != m:
                cal_issues.append(f"{y}-{m}: status={cal['status']} year={cald.get('year')} month={cald.get('month')}")
            if cald.get("checked_days") != len(in_month) or cald.get("total_points") != sum(int(d.get("points") or 0) for d in in_month):
                cal_issues.append(f"{y}-{m}: checked_days/total_points 与 days 不一致 {support.dumps({k: cald.get(k) for k in ('checked_days', 'total_points')})} in_month={len(in_month)}")
            for d in in_month:
                ddate = date.fromisoformat(d["date"])
                seen_checked[d["date"]] = int(d.get("points") or 0)
                if ddate not in expected_dates:
                    cal_issues.append(f"{y}-{m}: 出现多余已打卡日 {d['date']}")
                    continue
                if int(d.get("plan_day") or 0) != expected_dates[ddate] or int(d.get("points") or 0) != CHECKIN_POINTS or not d.get("checkin_id"):
                    cal_issues.append(f"{d['date']}: plan_day={d.get('plan_day')} expected={expected_dates[ddate]} points={d.get('points')}")
            # 今天标记
            for d in days:
                ddate = date.fromisoformat(d["date"])
                if ddate == today and not (d.get("is_today") and d.get("checked")):
                    cal_issues.append(f"{y}-{m}: 今日未标记 is_today/checked")
                if ddate > today and (d.get("checked") or not d.get("is_future")):
                    cal_issues.append(f"{y}-{m}: 未来日 {d['date']} 标记异常")
            cal_state[f"{y}-{m}"] = {k: cald.get(k) for k in ("year", "month", "today", "checked_days", "total_points")}
        rec.check("打卡日历更新：覆盖 21 个打卡日的月份日历中，已打卡集合与数据库 21 天完全一致、每天 points=5、plan_day 正确、今日 is_today/checked=true、未来日 is_future 且未打卡、月份 total_points 一致",
                  not cal_issues and len(seen_checked) == 21 and set(seen_checked) == {d.isoformat() for d in expected_dates}
                  and all(v == CHECKIN_POINTS for v in seen_checked.values()),
                  expected="日历 checked 集合 == {today-20..today}（21 天），每天 points=5 且 plan_day 对应第 N 天；月份 checked_days/total_points 正确",
                  actual=f"checked={len(seen_checked)} months={cal_state}" if not cal_issues else " | ".join(cal_issues[:6]),
                  evidence={"months": cal_state, "checked_count": len(seen_checked), "total_checkin_points_in_calendar": sum(seen_checked.values())})

        # ---------- 8. 个人中心最终同步 ----------
        ov_end = support.uc(api, token, "GET", "/overview")["data"] or {}
        rec.check("完成态个人中心同步：overview.stats.checkin_days=21、points_balance=355；overview.plan=None（无活跃计划）；今日已打卡、连续 21 天、无待领取奖励",
                  dig(ov_end, "stats", "checkin_days") == 21 and dig(ov_end, "stats", "points_balance") == expected_final
                  and ov_end.get("plan") is None and dig(ov_end, "checkin", "checked_in_today") is True
                  and dig(ov_end, "checkin", "current_streak") == 21 and dig(ov_end, "checkin", "claimable_milestones") == []
                  and dig(ov_end, "rewards", "claimable_points_total") == 0 and dig(ov_end, "rewards", "claimed_points_total") == 150,
                  expected="stats.checkin_days=21; stats.points_balance=355; plan=None; checked_in_today=true; current_streak=21; claimable=[]; claimed_points_total=150",
                  actual=f"stats={support.dumps(ov_end.get('stats'))} plan={support.dumps(ov_end.get('plan'))} checkin={support.dumps({k: dig(ov_end, 'checkin', k) for k in ('checked_in_today', 'current_streak', 'claimable_milestones')})} rewards_claimed={dig(ov_end, 'rewards', 'claimed_points_total')}")

        plans_view = support.uc(api, token, "GET", "/plans")["data"] or {}
        hist = plans_view.get("history") or []
        rec.check("计划列表同步：active_plan=None，历史列表包含刚完成的计划（status=completed、progress_percent=100、completed_days=21）",
                  plans_view.get("active_plan") is None and len(hist) == 1 and hist[0].get("id") == plan_id
                  and hist[0].get("status") == "completed" and hist[0].get("progress_percent") == 100 and hist[0].get("completed_days") == 21,
                  expected="active_plan=None; history[0].id=计划; status=completed; progress_percent=100; completed_days=21",
                  actual=f"active_plan={plans_view.get('active_plan')} history={support.dumps(hist)[:400]}")

        ck_today = support.uc(api, token, "GET", "/checkins/today")["data"] or {}
        rec.check("今日打卡状态同步：checked_in=true、current_streak=21、today_checkin.id=第 21 天打卡记录、无待领奖励",
                  ck_today.get("checked_in") is True and ck_today.get("current_streak") == 21
                  and dig(ck_today, "checkin", "day_number") == 21 and ck_today.get("claimable_milestones") == [],
                  expected="checked_in=true; current_streak=21; checkin.day_number=21; claimable_milestones=[]",
                  actual=f"checked_in={ck_today.get('checked_in')} streak={ck_today.get('current_streak')} checkin={support.dumps(ck_today.get('checkin'))} claimable={ck_today.get('claimable_milestones')}")

        # 通知：开计划、完成计划、奖励可领取/到账
        notif_complete = db.query("select title, body from uc_notifications where user_id = %s and category = 'plan' order by created_at", (uid,))
        notif_reward = db.scalar("select count(*) from uc_notifications where user_id = %s and category = 'reward'", (uid,))
        rec.check("关键通知落库：计划开启 + 计划完成通知各 1 条；奖励相关通知已生成（4 档可领取/到账）",
                  len(notif_complete) == 2 and ("完成" in str(notif_complete[-1].get("title") or "")) and int(notif_reward or 0) >= 8,
                  expected="category=plan 2 条（开启/完成）；category=reward ≥ 8（每档可领取 + 到账）",
                  actual=f"plan_notifications={support.dumps(notif_complete)[:300]} reward_notifications={notif_reward}")

        rec.end("链路六全部通过")
    except Exception as exc:  # noqa: BLE001
        rec.check("链路六执行未抛出未预期异常", False, expected="链路执行完成", actual=f"{type(exc).__name__}: {exc}")
        rec.end(f"异常中止：{type(exc).__name__}: {exc}")
