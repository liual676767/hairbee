"""链路十：用户隐私 —— 用户授权 → 数据存储 → 查询授权 → 撤回授权 → 删除数据 → 验证删除结果。

用一名全新注册的独立用户走完整条链路（不污染其他链路账号）：
1. 注册（勾选隐私政策）→ 进入个人中心（懒初始化）→ 查询授权清单：必需授权已生效，
   每个授权项的 granted 与 uc_privacy_consents 行一致（并验证版本一致才生效）。
2. 用户授权：开通可选授权「敏感个人信息处理授权」「营销消息推送」，核对落库。
3. 数据存储：该用户真实产生各类个人数据 —— 发起一次 AI 发质分析并取报告（→ 报告入库）、
   收藏真实商品、建立 21 天养护计划并打卡一次（→ 蜜豆到账）、提交意见反馈；
   同时核对 /privacy/data-summary 的每项计数与数据库逐表计数一致。
4. 查询授权：再次读取授权清单与数据库一致。
5. 撤回授权：撤回可选授权「营销消息推送」→ 数据库 granted=false、revoked_at 非空、清单同步；
   撤回必需授权「隐私政策」→ 409 REQUIRED_CONSENT，数据库不变；不存在的授权类型 → 404。
6. 删除数据：先按范围删除「我的发质报告」→ 数据库清空、接口/汇总/个人中心同步为 0，
   其他数据保持不变；再提交 "all" → 收藏/打卡/养护计划与任务/通知/反馈全部清空（数据库与接口双向验证），
   删除请求与计数留痕于 uc_data_deletion_requests；已到账蜜豆与奖励按页面说明保留。
7. 注销账号：错误密码/错误确认语被拒且数据不变；正确凭证注销 → 账号及剩余全部个人数据删除，
   uc_account_deletion_audit 留痕，旧令牌失效、无法再登录。
"""
from __future__ import annotations

import uuid

from . import flows, harness, support
from .harness import dig

PASSWORD = flows.PASSWORD
CONFIRM = "确认注销"


def _table_count(db, table: str, uid: str) -> int:
    return int(db.scalar(f"select count(*) from {table} where user_id = %s", (uid,)) or 0)


def _tables_for_user(uid: str) -> list[str]:
    return [
        "uc_users", "uc_tokens", "uc_favorites", "uc_reports", "uc_point_accounts", "uc_point_ledger",
        "uc_user_coupons", "uc_memberships", "uc_care_plans", "uc_checkins", "uc_streak_reward_claims",
        "uc_notifications", "uc_feedback", "uc_privacy_consents", "uc_data_deletion_requests",
        "uc_invite_codes", "uc_verification_codes",
    ]


def _uid_count(db, table: str, uid: str) -> int:
    col = "id" if table == "uc_users" else "user_id"
    return int(db.scalar(f"select count(*) from {table} where {col} = %s", (uid,)) or 0)


def test_chain_10_privacy_consent_and_deletion(api, db, rec, state):
    rec.begin(
        "chain-10",
        "链路十：用户隐私",
        "用户授权 → 数据存储 → 查询授权 → 撤回授权 → 删除数据 → 验证删除结果",
    )
    suffix = uuid.uuid4().hex[:8]
    account = flows.register_user(api, f"phase8.privacy.{suffix}", "隐私联调用户")
    token = account.get("token")
    uid = account.get("user_id")
    deleted_account = False
    product_uid = None
    try:
        rec.check(
            "新用户注册成功：POST /api/v1/auth/register（勾选隐私政策）返回 200/201，创建账号并颁发令牌",
            account["status"] in (200, 201) and bool(token) and bool(uid),
            expected="注册成功，返回 access_token 与 user.id",
            actual=f"status={account['status']} user_id={uid} token={'yes' if token else 'no'} account={account['account']}",
            evidence={"nickname": (account.get("user") or {}).get("nickname")},
        )
        if not token or not uid:
            rec.end("新用户注册失败，链路十中止")
            return

        # ------------------------------------------------------------ 0. 进入个人中心（懒初始化）
        ov0 = support.uc(api, token, "GET", "/overview")
        ovd0 = ov0["data"] or {}
        points0 = support.uc(api, token, "GET", "/points")["data"] or {}
        stats0 = ovd0.get("stats") or {}
        ledger0 = points0.get("entries") or []
        rec.check(
            "个人中心初始化：GET /user-center/overview 返回 200（stats / rewards / checkin 结构齐全），新用户获得新人蜜豆与 1 张可用优惠券",
            ov0["status"] == 200 and isinstance(stats0, dict) and "favorites" in stats0 and "reports" in stats0
            and bool(ovd0.get("rewards")) and bool(ovd0.get("checkin"))
            and int(stats0.get("points_balance") or 0) == int(points0.get("balance") or 0) >= 0
            and int(stats0.get("coupons_usable") or 0) >= 1,
            expected="overview 200；points_balance == points.balance；coupons_usable≥1；rewards/checkin 存在",
            actual=f"status={ov0['status']} stats={support.dumps(stats0, 260)} balance={points0.get('balance')} entries={[(e.get('entry_type'), e.get('amount')) for e in ledger0]}",
        )

        # ------------------------------------------------------------ 1. 用户授权 / 查询授权（初始状态）
        cons0 = support.uc(api, token, "GET", "/privacy/consents")
        c0 = cons0["data"] or {}
        items0 = c0.get("items") or []
        by_type0 = {it["type"]: it for it in items0 if isinstance(it, dict)}
        db_cons0 = db.query("select consent_type, version, granted, granted_at, revoked_at from uc_privacy_consents where user_id = %s", (uid,))
        db_by0 = {r["consent_type"]: r for r in db_cons0}
        required_ok = all(by_type0.get(t, {}).get("granted") is True for t in ("privacy_policy", "terms_of_service"))
        rec.check(
            "用户授权（注册勾选）：GET /user-center/privacy/consents 返回 5 项授权（2 必需 + 3 可选），必需项「隐私政策」「用户协议」granted=true、required_granted=true，可选授权默认未开通",
            cons0["status"] == 200 and len(items0) == 5 and required_ok and c0.get("required_granted") is True
            and all(by_type0.get(t, {}).get("granted") is False for t in ("sensitive_personal_info", "marketing_messages", "analytics_cookies"))
            and set(by_type0) == {"privacy_policy", "terms_of_service", "sensitive_personal_info", "marketing_messages", "analytics_cookies"},
            expected="5 项授权；privacy_policy/terms_of_service granted=true；required_granted=true；敏感信息/营销/统计授权默认 false",
            actual=support.dumps([{k: it.get(k) for k in ("type", "granted", "required", "version")} for it in items0], 420) + f" required_granted={c0.get('required_granted')} granted_count={c0.get('granted_count')}",
        )
        rec.check(
            "授权落库：uc_privacy_consents 中该用户的授权行与接口逐项一致（version=2026-12-01、granted 一致、必需项 granted_at 非空）",
            required_ok and all(
                (it.get("granted") is True) == bool(db_by0.get(it["type"]) and db_by0[it["type"]]["granted"] and db_by0[it["type"]]["version"] == it.get("current_version"))
                for it in items0
            ) and all(db_by0.get(t, {}).get("granted") is True and db_by0[t].get("granted_at") is not None for t in ("privacy_policy", "terms_of_service")),
            expected="UC 授权表行与接口 granted 完全一致；必需授权有 granted_at",
            actual=f"db_rows={[(r['consent_type'], bool(r['granted']), r['version'], r['granted_at'] is not None) for r in db_cons0]}",
        )

        # ------------------------------------------------------------ 2. 用户授权：开通可选授权「敏感个人信息处理授权」与「营销消息推送」
        sens = support.uc(api, token, "PUT", "/privacy/consents/sensitive_personal_info", {"granted": True})
        sd = sens["data"] or {}
        db_sens = db.one("select consent_type, version, granted, granted_at, revoked_at from uc_privacy_consents where user_id = %s and consent_type = 'sensitive_personal_info'", (uid,))
        rec.check(
            "开通「敏感个人信息处理授权」：PUT /user-center/privacy/consents/sensitive_personal_info {granted:true} 返回 200，consent.granted=true、granted_at 非空并落库",
            sens["status"] == 200 and dig(sd, "consent", "type") == "sensitive_personal_info" and dig(sd, "consent", "granted") is True
            and dig(sd, "consent", "granted_at") and dig(sd, "summary", "granted_count") == 3
            and db_sens is not None and db_sens["granted"] is True and db_sens["granted_at"] is not None and db_sens["revoked_at"] is None,
            expected="200; consent.granted=true; granted_at 非空; granted_count=3; DB granted=true/revoked_at=null",
            actual=f"status={sens['status']} consent={support.dumps(sd.get('consent'), 240)} db={support.dumps(db_sens, 200)}",
        )
        mkt = support.uc(api, token, "PUT", "/privacy/consents/marketing_messages", {"granted": True})
        md_ = mkt["data"] or {}
        rec.check(
            "开通「营销消息推送」：PUT /user-center/privacy/consents/marketing_messages {granted:true} 返回 200，granted_count=4",
            mkt["status"] == 200 and dig(md_, "consent", "granted") is True and dig(md_, "summary", "granted_count") == 4,
            expected="200; granted=true; granted_count=4",
            actual=f"status={mkt['status']} granted={dig(md_, 'consent', 'granted')} count={dig(md_, 'summary', 'granted_count')}",
        )

        # ------------------------------------------------------------ 3. 数据存储：真实产生各类个人数据
        # 3.1 AI 发质分析 → 报告
        q = harness.default_questionnaire(notes=f"phase8 E2E：链路十隐私数据验证 {suffix}，头发出油偏多。")
        out = support.run_uc_analysis(api, token, q, nickname="隐私联调用户")
        snap = out.get("snapshot") or {}
        report_status = out.get("report_status")
        rep_uc = out.get("report") or {}
        rec.check(
            "数据产生①：新用户完成一次 AI 发质分析并读取报告（终态 completed，报告同步到个人中心 reports 历史）",
            out.get("terminal") is True and snap.get("state") == "completed" and report_status == 200
            and bool(rep_uc),
            expected="分析终态 completed；GET /user-center/analyses/{id}/report = 200",
            actual=f"state={snap.get('state')} terminal={out.get('terminal')} report_status={report_status} keys={list(rep_uc)[:8]}",
        )
        uc_reports = support.uc(api, token, "GET", "/reports")
        rep_list = uc_reports["data"] or {}
        rep_items = rep_list.get("items") or []
        db_rep_cnt = _uid_count(db, "uc_reports", uid)
        rec.check(
            "报告已写入个人中心数据库：uc_reports 该用户恰有 1 行；GET /user-center/reports 的 total=1 且列表项即该报告",
            db_rep_cnt == 1 and uc_reports["status"] == 200 and int(rep_list.get("total") or 0) == 1 and len(rep_items) == 1,
            expected="uc_reports=1；reports.total=1；items=1",
            actual=f"db={db_rep_cnt} status={uc_reports['status']} total={rep_list.get('total')} items={len(rep_items)} first_title={rep_items[0].get('title') if rep_items else None}",
        )
        db_rep_row = db.one("select id, title, overall_score, report_date, source from uc_reports where user_id = %s", (uid,))

        # 3.2 收藏一个真实商品
        ensured = support.ensure_dataset(api, state, "product", tag="phase8-product")
        version_id = ensured.get("version_id")
        row = db.one("select product_uid, name, brand from reco_products where dataset_version_id = %s and review_status = 'approved' and is_active order by price_cents limit 1", (version_id,)) if version_id else None
        if row:
            product_uid = row["product_uid"]
            detail = support.reco(api, "GET", f"/products/{product_uid}")
            prod = (detail.get("data") or {}).get("product") or {}
            fav = support.uc(api, token, "POST", "/favorites", {
                "item_type": "product", "item_id": product_uid,
                "title": prod.get("name") or row["name"],
                "subtitle": f"{prod.get('brand') or ''} · {prod.get('category_label') or ''}".strip(" ·"),
                "meta": {"product_uid": product_uid, "price_cents": prod.get("price_cents"), "source": "recommendation"},
            })
        else:
            fav = {"status": 0, "data": {}}
            rec.check("数据产生②：可用商品存在并可收藏", False, expected="已发布商品数据集中有审核通过的商品", actual="未找到可收藏商品")
        db_fav_cnt = _uid_count(db, "uc_favorites", uid)
        rec.check(
            "数据产生②：收藏真实商品成功并落库（POST /user-center/favorites → 201；uc_favorites 该用户 1 行）",
            fav["status"] == 201 and db_fav_cnt == 1,
            expected="201; uc_favorites=1", actual=f"status={fav['status']} db_favorites={db_fav_cnt} product_uid={product_uid}",
        )

        # 3.3 建立养护计划并打卡一次（蜜豆到账）
        plan_res = support.uc(api, token, "POST", "/plans", {"title": "隐私联调21天养护计划", "goal": "oil_control"})
        plan = (plan_res["data"] or {}).get("plan") or {}
        plan_id = plan.get("id")
        balance_before_ck = int((support.uc(api, token, "GET", "/points")["data"] or {}).get("balance") or 0)
        ck = support.uc(api, token, "POST", "/checkins", {"note": "隐私链路联调打卡：温和清洁 + 头皮按摩"})
        ck_d = ck["data"] or {}
        points_after = support.uc(api, token, "GET", "/points")["data"] or {}
        ledger_after = points_after.get("entries") or []
        rec.check(
            "数据产生③：建立 21 天养护计划并打卡一次，蜜豆到账（+5）并写入积分流水；uc_care_plans / uc_care_tasks(21) / uc_checkins / uc_point_ledger 落库",
            plan_res["status"] == 201 and bool(plan_id) and int(plan.get("duration_days") or 0) == 21
            and ck["status"] in (200, 201) and int(ck_d.get("points_awarded") or 0) == 5
            and int(points_after.get("balance") or 0) == balance_before_ck + 5
            and any(e.get("entry_type") == "checkin" and int(e.get("amount") or 0) == 5 for e in ledger_after)
            and _table_count(db, "uc_care_plans", uid) == 1 and _table_count(db, "uc_checkins", uid) == 1
            and int(db.scalar("select count(*) from uc_care_tasks where plan_id = %s", (plan_id,)) or 0) == 21,
            expected="计划 21 天；打卡 points_awarded=5；余额 +5；checkin 流水存在；DB: plans=1, checkins=1, tasks=21",
            actual=f"plan_status={plan_res['status']} plan_id={plan_id} ck_status={ck['status']} awarded={ck_d.get('points_awarded')} balance={balance_before_ck}->{points_after.get('balance')} db_plans={_table_count(db, 'uc_care_plans', uid)} db_checkins={_table_count(db, 'uc_checkins', uid)}",
        )

        # 3.4 提交意见反馈
        fb = support.uc(api, token, "POST", "/feedback", {"category": "account", "content": "隐私链路联调反馈：这条反馈用于验证「我的反馈」数据删除是否彻底。", "contact": ""})
        db_fb_cnt = _uid_count(db, "uc_feedback", uid)
        rec.check("数据产生④：提交意见反馈成功并落库（POST /user-center/feedback → 201；uc_feedback 该用户 1 行）",
                  fb["status"] == 201 and db_fb_cnt == 1,
                  expected="201; uc_feedback=1", actual=f"status={fb['status']} db_feedback={db_fb_cnt}")

        # 3.5 数据汇总：接口计数 == 数据库逐表计数
        summ0 = support.uc(api, token, "GET", "/privacy/data-summary")
        s0 = summ0["data"] or {}
        s0_items = {it["key"]: it for it in (s0.get("items") or []) if isinstance(it, dict)}
        db_counts0 = {
            "reports": _uid_count(db, "uc_reports", uid),
            "favorites": _uid_count(db, "uc_favorites", uid),
            "checkins": _uid_count(db, "uc_checkins", uid),
            "notifications": _uid_count(db, "uc_notifications", uid),
            "feedback": _uid_count(db, "uc_feedback", uid),
        }
        db_plans0 = _uid_count(db, "uc_care_plans", uid)
        rec.check(
            "数据存储核对（删除前）：GET /user-center/privacy/data-summary 的 reports/favorites/checkins/notifications/feedback 计数、plans_count、all_count 与数据库逐表计数完全一致，且本次造数每类均 ≥1",
            summ0["status"] == 200 and all(int(s0_items.get(k, {}).get("count") if s0_items.get(k, {}).get("count") is not None else -1) == v for k, v in db_counts0.items())
            and int(s0.get("plans_count") or 0) == db_plans0 == 1
            and int(s0.get("all_count") or 0) == sum(db_counts0.values())
            and all(v >= 1 for v in db_counts0.values()) and "不在本页删除范围" in (s0.get("note") or ""),
            expected="接口每项计数 == DB 计数（每类 ≥1）；plans_count=1；all_count=sum；note 说明积分/优惠券/会员不在此删除范围",
            actual=f"api={ {k: (s0_items.get(k) or {}).get('count') for k in db_counts0} } plans={s0.get('plans_count')} all={s0.get('all_count')} | db={db_counts0} plans={db_plans0} | note={str(s0.get('note'))[:40]}",
        )
        ov1 = support.uc(api, token, "GET", "/overview")["data"] or {}
        rec.check(
            "个人中心与数据库同步：overview.stats 的 reports/favorites/checkin_days 与数据库一致（reports=1、favorites=1、checkin_days=1）",
            dig(ov1, "stats", "reports") == db_counts0["reports"] == 1
            and dig(ov1, "stats", "favorites") == db_counts0["favorites"] == 1
            and dig(ov1, "stats", "checkin_days") == db_counts0["checkins"] == 1,
            expected="overview reports=1 favorites=1 checkin_days=1",
            actual=f"overview reports={dig(ov1, 'stats', 'reports')} favorites={dig(ov1, 'stats', 'favorites')} checkin_days={dig(ov1, 'stats', 'checkin_days')}",
        )
        balance_pre_delete = int(points_after.get("balance") or 0)
        ledger_pre_delete = _uid_count(db, "uc_point_ledger", uid)

        # ------------------------------------------------------------ 4. 查询授权（造数后再次读取）
        cons1 = support.uc(api, token, "GET", "/privacy/consents")["data"] or {}
        c1_items = {it["type"]: it for it in (cons1.get("items") or []) if isinstance(it, dict)}
        rec.check(
            "查询授权（撤回前）：GET /user-center/privacy/consents 显示已开通 4 项（含敏感个人信息、营销消息），granted_count=4、required_granted=true，与数据库一致",
            cons1.get("granted_count") == 4 and cons1.get("required_granted") is True
            and c1_items.get("sensitive_personal_info", {}).get("granted") is True
            and c1_items.get("marketing_messages", {}).get("granted") is True
            and _table_count(db, "uc_privacy_consents", uid) == 4,
            expected="granted_count=4; sensitive_personal_info/marketing_messages granted=true; DB 授权行=4",
            actual=f"granted_count={cons1.get('granted_count')} required_granted={cons1.get('required_granted')} db_rows={_table_count(db, 'uc_privacy_consents', uid)} items={support.dumps([(it['type'], it['granted']) for it in (cons1.get('items') or [])], 200)}",
        )

        # ------------------------------------------------------------ 5. 撤回授权
        rev = support.uc(api, token, "PUT", "/privacy/consents/marketing_messages", {"granted": False})
        rd = rev["data"] or {}
        db_mkt = db.one("select granted, granted_at, revoked_at, updated_at from uc_privacy_consents where user_id = %s and consent_type = 'marketing_messages'", (uid,))
        rec.check(
            "撤回可选授权：PUT /user-center/privacy/consents/marketing_messages {granted:false} 返回 200，consent.granted=false、revoked_at 非空，summary.granted_count 由 4 → 3，数据库同步（granted=false）",
            rev["status"] == 200 and dig(rd, "consent", "granted") is False and dig(rd, "consent", "revoked_at")
            and dig(rd, "summary", "granted_count") == 3 and dig(rd, "summary", "required_granted") is True
            and db_mkt is not None and db_mkt["granted"] is False and db_mkt["revoked_at"] is not None,
            expected="200; granted=false; revoked_at 非空; granted_count=3; required_granted=true; DB granted=false",
            actual=f"status={rev['status']} consent={support.dumps(rd.get('consent'), 260)} summary_count={dig(rd, 'summary', 'granted_count')} db={support.dumps(db_mkt, 180)}",
        )
        cons2 = support.uc(api, token, "GET", "/privacy/consents")["data"] or {}
        c2_items = {it["type"]: it for it in (cons2.get("items") or []) if isinstance(it, dict)}
        rec.check(
            "撤回后查询：GET /user-center/privacy/consents 中 marketing_messages granted=false、其余授权保持（隐私政策/用户协议/敏感个人信息为 true，统计授权为 false）",
            c2_items.get("marketing_messages", {}).get("granted") is False
            and c2_items.get("privacy_policy", {}).get("granted") is True and c2_items.get("terms_of_service", {}).get("granted") is True
            and c2_items.get("sensitive_personal_info", {}).get("granted") is True and c2_items.get("analytics_cookies", {}).get("granted") is False
            and cons2.get("granted_count") == 3,
            expected="marketing=false; privacy=true; terms=true; sensitive=true; analytics=false; granted_count=3",
            actual=support.dumps([(k, v.get("granted")) for k, v in c2_items.items()], 260),
        )
        req_rev = support.uc(api, token, "PUT", "/privacy/consents/privacy_policy", {"granted": False})
        db_pp = db.one("select granted, revoked_at from uc_privacy_consents where user_id = %s and consent_type = 'privacy_policy'", (uid,))
        rec.check(
            "必需授权不可撤回：PUT /user-center/privacy/consents/privacy_policy {granted:false} 被拒（409 REQUIRED_CONSENT），数据库 granted 仍为 true、revoked_at 为空",
            req_rev["status"] == 409 and support.err_code(req_rev["payload"]) == "REQUIRED_CONSENT"
            and db_pp is not None and db_pp["granted"] is True and db_pp["revoked_at"] is None,
            expected="409 REQUIRED_CONSENT; DB privacy_policy granted=true/revoked_at=null",
            actual=f"status={req_rev['status']} code={support.err_code(req_rev['payload'])} db={support.dumps(db_pp, 160)} msg={support.dumps(req_rev['payload'], 160)}",
        )
        req_unknown = support.uc(api, token, "PUT", "/privacy/consents/not_a_real_type", {"granted": True})
        rec.check("未知授权类型被拒：PUT /user-center/privacy/consents/not_a_real_type → 404 CONSENT_TYPE_NOT_FOUND",
                  req_unknown["status"] == 404 and support.err_code(req_unknown["payload"]) == "CONSENT_TYPE_NOT_FOUND",
                  expected="404 CONSENT_TYPE_NOT_FOUND",
                  actual=f"status={req_unknown['status']} code={support.err_code(req_unknown['payload'])}")

        # ------------------------------------------------------------ 6. 删除数据（按范围：reports）
        other_reports_before = int(db.scalar("select count(*) from uc_reports where user_id <> %s", (uid,)) or 0)
        del_rep = support.uc(api, token, "POST", "/privacy/data-deletion", {"scopes": ["reports"]})
        dr = del_rep["data"] or {}
        rec.check(
            "删除指定数据（范围：我的发质报告）：POST /user-center/privacy/data-deletion {scopes:['reports']} 返回 200，deleted_counts.reports=1，request_id 非空，completed_at 非空",
            del_rep["status"] == 200 and (dr.get("deleted_counts") or {}).get("reports") == 1 and bool(dr.get("request_id"))
            and bool(dr.get("completed_at")) and dr.get("scopes") == ["reports"],
            expected="200; deleted_counts={reports:1}; scopes=['reports']; request_id/completed_at 非空",
            actual=f"status={del_rep['status']} data={support.dumps(dr, 260)}",
        )
        rep_after = support.uc(api, token, "GET", "/reports")["data"] or {}
        summ1 = support.uc(api, token, "GET", "/privacy/data-summary")["data"] or {}
        s1_items = {it["key"]: it for it in (summ1.get("items") or []) if isinstance(it, dict)}
        ov2 = support.uc(api, token, "GET", "/overview")["data"] or {}
        rec.check(
            "报告删除生效且双向一致：uc_reports 该用户 0 行；GET /reports total=0；data-summary reports=0、all_count 减少 1；个人中心 overview.stats.reports=0；收藏/打卡/反馈/通知等其他数据保持不变",
            _uid_count(db, "uc_reports", uid) == 0 and int(rep_after.get("total") or 0) == 0 and not (rep_after.get("items") or [])
            and int(s1_items.get("reports", {}).get("count") or 0) == 0
            and int(summ1.get("all_count") or -1) == int(s0.get("all_count") or 0) - 1
            and dig(ov2, "stats", "reports") == 0 and dig(ov2, "stats", "favorites") == 1 and dig(ov2, "stats", "checkin_days") == 1
            and _uid_count(db, "uc_favorites", uid) == 1 and _uid_count(db, "uc_checkins", uid) == 1 and _uid_count(db, "uc_feedback", uid) == 1,
            expected="uc_reports=0; reports.total=0; data-summary.reports=0; all_count=-1; overview.reports=0; favorites=1; checkin_days=1; DB favorites/checkins/feedback 不变",
            actual=f"db_reports={_uid_count(db, 'uc_reports', uid)} api_total={rep_after.get('total')} summary_reports={s1_items.get('reports', {}).get('count')} all_count={summ1.get('all_count')} (was {s0.get('all_count')}) overview.reports={dig(ov2, 'stats', 'reports')} favorites={dig(ov2, 'stats', 'favorites')} checkin_days={dig(ov2, 'stats', 'checkin_days')}",
        )
        req_row1 = db.one("select id, scopes, deleted_counts, status, completed_at from uc_data_deletion_requests where user_id = %s and id = %s", (uid, dr.get("request_id")))
        rec.check(
            "删除请求留痕：uc_data_deletion_requests 有对应记录（status=completed、scopes=['reports']、deleted_counts.reports=1、completed_at 非空）",
            req_row1 is not None and req_row1["status"] == "completed" and list(req_row1["scopes"] or []) == ["reports"]
            and int((req_row1["deleted_counts"] or {}).get("reports") or 0) == 1 and req_row1["completed_at"] is not None,
            expected="uc_data_deletion_requests: completed/reports/1/completed_at 非空",
            actual=support.dumps({k: (str(v) if not isinstance(v, (int, float, bool, type(None))) else v) for k, v in (req_row1 or {}).items()}, 260),
        )
        others_after = int(db.scalar("select count(*) from uc_reports where user_id <> %s", (uid,)) or 0)
        rec.check("删除只作用于当前用户：其他用户的 uc_reports 行数保持不变",
                  others_after == other_reports_before,
                  expected=f"other_reports={other_reports_before}", actual=f"other_reports={others_after}")

        # ------------------------------------------------------------ 6b. 删除数据（范围：all）
        del_all = support.uc(api, token, "POST", "/privacy/data-deletion", {"scopes": ["all"]})
        da = del_all["data"] or {}
        dcounts = da.get("deleted_counts") or {}
        rec.check(
            "删除全部可删个人数据：POST /user-center/privacy/data-deletion {scopes:['all']} 返回 200，scopes 展开为 5 类，deleted_counts 与删除前数据库计数完全吻合（favorites=1、checkins=1、plans=1、feedback=1、notifications=删除前通知数、reports=0）",
            del_all["status"] == 200 and list(da.get("scopes") or []) == ["reports", "favorites", "checkins", "notifications", "feedback"]
            and int(dcounts.get("favorites") or 0) == 1 and int(dcounts.get("checkins") or 0) == 1 and int(dcounts.get("plans") or 0) == 1
            and int(dcounts.get("feedback") or 0) == 1 and int(dcounts.get("reports") or 0) == 0
            and int(dcounts.get("notifications") or 0) == db_counts0["notifications"],
            expected=f"200; scopes 5 类; deleted_counts.favorites=1/checkins=1/plans=1/feedback=1/reports=0/notifications={db_counts0['notifications']}",
            actual=f"status={del_all['status']} scopes={da.get('scopes')} deleted_counts={support.dumps(dcounts, 260)}",
        )
        db_zero = {
            "uc_reports": _uid_count(db, "uc_reports", uid),
            "uc_favorites": _uid_count(db, "uc_favorites", uid),
            "uc_care_plans": _uid_count(db, "uc_care_plans", uid),
            "uc_care_tasks(plan)": int(db.scalar("select count(*) from uc_care_tasks where plan_id = %s", (plan_id,)) or 0) if plan_id else 0,
            "uc_checkins": _uid_count(db, "uc_checkins", uid),
            "uc_notifications": _uid_count(db, "uc_notifications", uid),
            "uc_feedback": _uid_count(db, "uc_feedback", uid),
        }
        rec.check(
            "删除结果数据库验证：该用户的报告/收藏/养护计划/21 天任务/打卡/通知/反馈在数据库中全部为 0 行（含关联任务表）",
            all(v == 0 for v in db_zero.values()),
            expected="全部 0 行", actual=support.dumps(db_zero, 320),
        )
        plans_after = support.uc(api, token, "GET", "/plans")["data"] or {}
        api_zero = {
            "reports": int((support.uc(api, token, "GET", "/reports")["data"] or {}).get("total") or 0),
            "favorites": int((support.uc(api, token, "GET", "/favorites")["data"] or {}).get("total") or 0),
            "plans": len(plans_after.get("history") or []) + (1 if plans_after.get("active_plan") else 0),
            "feedback": len((support.uc(api, token, "GET", "/feedback")["data"] or {}).get("items") or []),
            "notifications": len((support.uc(api, token, "GET", "/notifications")["data"] or {}).get("items") or []),
        }
        summ2 = support.uc(api, token, "GET", "/privacy/data-summary")["data"] or {}
        ov3 = support.uc(api, token, "GET", "/overview")["data"] or {}
        rec.check(
            "删除结果接口验证（页面同步）：reports/favorites/feedback/notifications/plans 列表全部为空，data-summary 全部计数为 0、plans_count=0、all_count=0；个人中心 overview.stats 的 reports=0、favorites=0、checkin_days=0",
            all(v == 0 for v in api_zero.values()) and int(summ2.get("all_count") if summ2.get("all_count") is not None else -1) == 0
            and int(summ2.get("plans_count") or 0) == 0 and all(int((it or {}).get("count") or 0) == 0 for it in (summ2.get("items") or []))
            and dig(ov3, "stats", "reports") == 0 and dig(ov3, "stats", "favorites") == 0 and dig(ov3, "stats", "checkin_days") == 0,
            expected="接口列表全空；data-summary 全 0；overview reports/favorites/checkin_days=0",
            actual=f"api={api_zero} summary_all={summ2.get('all_count')} plans={summ2.get('plans_count')} overview={support.dumps(dig(ov3, 'stats') or {}, 200)}",
        )
        db_after_all = db.one("select count(*) as n from uc_data_deletion_requests where user_id = %s and status = 'completed'", (uid,))
        rec.check("删除留痕累计：uc_data_deletion_requests 该用户 2 条 completed 记录（范围删除 reports + 全量 all）",
                  int((db_after_all or {}).get("n") or 0) == 2,
                  expected="2 条 completed 删除请求", actual=f"rows={(db_after_all or {}).get('n')}")

        # 保留项按页面说明：已到账蜜豆与奖励记录保留
        points_keep = support.uc(api, token, "GET", "/points")["data"] or {}
        ledger_keep = _uid_count(db, "uc_point_ledger", uid)
        acct_keep = _uid_count(db, "uc_point_accounts", uid)
        rec.check(
            "删除范围与页面说明一致：蜜豆账户与积分流水不在数据删除范围（uc_point_accounts=1、uc_point_ledger 行数不变、余额不变）；详情页 note 已明确提示",
            acct_keep == 1 and ledger_keep == ledger_pre_delete and int(points_keep.get("balance") or 0) == balance_pre_delete
            and "不在本页删除范围" in (summ2.get("note") or ""),
            expected=f"uc_point_accounts=1; uc_point_ledger={ledger_pre_delete}; balance={balance_pre_delete}; note 含提示",
            actual=f"point_accounts={acct_keep} ledger={ledger_keep} balance={points_keep.get('balance')} note={str(summ2.get('note'))[:48]}",
        )

        # ------------------------------------------------------------ 7. 注销账号 → 验证彻底删除
        bad_pw = support.uc(api, token, "POST", "/account/delete", {"password": "WrongPass@123", "confirmation": CONFIRM})
        rec.check("注销账号校验密码：POST /user-center/account/delete 错误密码 → 400 INVALID_PASSWORD，账号与数据不变",
                  bad_pw["status"] == 400 and support.err_code(bad_pw["payload"]) == "INVALID_PASSWORD"
                  and _uid_count(db, "uc_users", uid) == 1,
                  expected="400 INVALID_PASSWORD; uc_users 仍为 1",
                  actual=f"status={bad_pw['status']} code={support.err_code(bad_pw['payload'])} users={_uid_count(db, 'uc_users', uid)}")
        bad_cf = support.uc(api, token, "POST", "/account/delete", {"password": PASSWORD, "confirmation": "我要注销"})
        rec.check("注销账号校验确认语：错误确认语 → 400 CONFIRMATION_MISMATCH，账号与数据不变",
                  bad_cf["status"] == 400 and support.err_code(bad_cf["payload"]) == "CONFIRMATION_MISMATCH"
                  and _uid_count(db, "uc_users", uid) == 1,
                  expected="400 CONFIRMATION_MISMATCH; uc_users 仍为 1",
                  actual=f"status={bad_cf['status']} code={support.err_code(bad_cf['payload'])} users={_uid_count(db, 'uc_users', uid)}")

        pre_delete_rows = {t: _uid_count(db, t, uid) for t in _tables_for_user(uid)}
        del_acct = support.uc(api, token, "POST", "/account/delete", {"password": PASSWORD, "confirmation": CONFIRM})
        dac = del_acct["data"] or {}
        dac_counts = dac.get("deleted_counts") or {}
        deleted_account = del_acct["status"] == 200
        rec.check(
            "注销账号成功：POST /user-center/account/delete 正确密码+「确认注销」→ 200，返回 request_id、deleted_counts、completed_at；deleted_counts.user=1 且与注销前数据库行数一致（tokens/point_accounts/point_ledger/privacy_consents/data_deletion_requests/notifications/user_coupons）",
            del_acct["status"] == 200 and bool(dac.get("request_id")) and bool(dac.get("completed_at"))
            and int(dac_counts.get("user") or 0) == 1
            and int(dac_counts.get("tokens") or 0) == pre_delete_rows["uc_tokens"]
            and int(dac_counts.get("point_account") or 0) == pre_delete_rows["uc_point_accounts"] == 1
            and int(dac_counts.get("point_ledger") or 0) == pre_delete_rows["uc_point_ledger"]
            and int(dac_counts.get("privacy_consents") or 0) == pre_delete_rows["uc_privacy_consents"]
            and int(dac_counts.get("data_deletion_requests") or 0) == pre_delete_rows["uc_data_deletion_requests"] == 2
            and int(dac_counts.get("notifications") or 0) == pre_delete_rows["uc_notifications"]
            and int(dac_counts.get("user_coupons") or 0) == pre_delete_rows["uc_user_coupons"],
            expected=f"200; request_id/completed_at 非空; deleted_counts.user=1; tokens={pre_delete_rows['uc_tokens']}; point_account=1; point_ledger={pre_delete_rows['uc_point_ledger']}; privacy_consents={pre_delete_rows['uc_privacy_consents']}; data_deletion_requests=2; user_coupons={pre_delete_rows['uc_user_coupons']}",
            actual=f"status={del_acct['status']} request_id={dac.get('request_id')} deleted_counts={support.dumps(dac_counts, 380)} pre_rows={support.dumps({k: v for k, v in pre_delete_rows.items() if v}, 260)}",
        )

        # 数据库验证：该用户在所有表消失
        leftover = {t: _uid_count(db, t, uid) for t in _tables_for_user(uid)}
        removed = {k: v for k, v in leftover.items() if v}
        audit_row = db.one("select id, deleted_counts, created_at from uc_account_deletion_audit where id = %s", (dac.get("request_id"),)) if dac.get("request_id") else None
        rec.check(
            "注销结果数据库验证：uc_users 及 tokens/favorites/reports/point_accounts/point_ledger/user_coupons/memberships/care_plans/checkins/streak_reward_claims/notifications/feedback/privacy_consents/data_deletion_requests/invite_codes/verification_codes 中该用户 0 行；uc_account_deletion_audit 有对应审计记录（deleted_counts.user=1）",
            not removed and audit_row is not None and int((audit_row["deleted_counts"] or {}).get("user") or 0) == 1,
            expected="全部用户表 0 行；审计表 1 行",
            actual=f"leftover={support.dumps(removed, 200) if removed else 'none'} audit_id={audit_row['id'] if audit_row else None} audit_user={dig(audit_row or {}, 'deleted_counts', 'user')}",
        )
        rec.check(
            "审计记录与实际删除行数一致：审计 deleted_counts 中的 user/tokens/point_account/point_ledger/privacy_consents/data_deletion_requests 与注销前数据库行数一致",
            audit_row is not None and all(
                int((audit_row["deleted_counts"] or {}).get(k) or 0) == v
                for k, v in (("user", 1), ("tokens", pre_delete_rows["uc_tokens"]), ("point_account", 1),
                             ("point_ledger", pre_delete_rows["uc_point_ledger"]), ("privacy_consents", pre_delete_rows["uc_privacy_consents"]),
                             ("data_deletion_requests", 2), ("notifications", pre_delete_rows["uc_notifications"]),
                             ("user_coupons", pre_delete_rows["uc_user_coupons"]))
            ),
            expected="审计行数与注销前数据库一致",
            actual=support.dumps(dac_counts, 380),
        )

        # 接口验证：旧令牌失效、无法登录
        ov_dead = support.uc(api, token, "GET", "/overview")
        login_dead = flows.login(api, account["account"], PASSWORD)
        rec.check(
            "注销结果接口验证：旧令牌访问 GET /user-center/overview → 401；POST /api/v1/auth/login 原账号 → 401（账号已不存在，无法再登录）",
            ov_dead["status"] == 401 and login_dead["status"] == 401,
            expected="overview 401; login 401",
            actual=f"overview_status={ov_dead['status']} code={support.err_code(ov_dead['payload'])} login_status={login_dead['status']} code={support.err_code(login_dead['payload'])}",
        )
        rec.check(
            "删除仅限本人数据：其他用户（主联调账号）数据不受影响 —— 该用户删除后 uc_reports 中其他用户行数 = 注销前其他用户行数",
            int(db.scalar("select count(*) from uc_reports where user_id <> %s", (uid,)) or 0) == others_after,
            expected=f"other_reports={others_after}",
            actual=f"other_reports={int(db.scalar('select count(*) from uc_reports where user_id <> %s', (uid,)) or 0)}",
        )

        rec.end("链路十走通：注册授权 → 数据真实入库 → 授权查询 → 撤回可选授权(必需授权受保护) → 按范围与全量删除 → 数据库/接口/个人中心三方验证一致 → 注销账号彻底清除并留审计")
    except Exception as exc:  # noqa: BLE001
        rec.check("链路十执行未抛出未预期异常", False, expected="链路执行完成", actual=f"{type(exc).__name__}: {exc}")
        rec.end(f"异常中止：{type(exc).__name__}: {exc}")
    finally:
        if token and uid and not deleted_account:
            # 兜底清理：先删除可删数据，再注销账号
            try:
                support.uc(api, token, "POST", "/privacy/data-deletion", {"scopes": ["all"]})
            except Exception:  # noqa: BLE001
                pass
            try:
                support.uc(api, token, "POST", "/account/delete", {"password": PASSWORD, "confirmation": CONFIRM})
            except Exception:  # noqa: BLE001
                pass
