"""链路四：AI 顾问 —— 读取授权报告 → 多轮咨询 → 检索商品 → 解释推荐 → 调整预算 → 重新推荐。

说明：第八阶段时服务端尚无「AI 顾问会话」接口，本用例当时用于验证该缺口。Round 2 起 Agent B
已按冻结契约 §2.2-1 交付 ``POST /api/v1/advisor/messages``（主控在统一入口挂载），因此这里先验证
该端点真实可用，再用系统中真实存在的推荐引擎多轮会话能力（同一 user_key 连续请求、调整预算后
重新推荐）验证「咨询→检索→解释→调预算→重推」的后半段链路。
"""
from __future__ import annotations

from . import flows, harness, support
from .harness import dig, unwrap


def test_chain_04_advisor(api, db, rec, state):
    rec.begin("chain-04", "链路四：AI 顾问",
              "读取授权报告 → 多轮咨询 → 检索商品 → 解释推荐 → 调整预算 → 重新推荐")
    try:
        u = support.primary_user(api, state)
        token = u["token"]
        uid = u["user_id"]
        report_id = state.get("uc_report_id")
        profile = state.get("reco_profile")
        user_key = state.get("reco_user_key")
        if not report_id or not profile:
            rec.step("前置数据来自链路二/三", False, expected="链路二/三已产出报告与画像", actual=f"report_id={report_id} has_profile={bool(profile)}")
            return

        # ---------- 1. 读取授权报告 ----------
        detail = support.uc(api, token, "GET", f"/user-center/reports/{report_id}")
        rep = dig(detail["payload"], "report") or detail["payload"]
        rec.check("顾问可读取当前登录用户已授权的报告（本人报告 200）",
                  detail["status"] == 200 and isinstance(rep, dict) and rep.get("id") == report_id and bool(rep.get("summary")),
                  expected=f"GET /user-center/reports/{report_id} 200 且 report.id 一致",
                  actual=f"status={detail['status']} id={rep.get('id') if isinstance(rep, dict) else None} title={rep.get('title') if isinstance(rep, dict) else None} metrics={len(rep.get('metrics') or {}) if isinstance(rep, dict) else 0}")
        # 未授权用户不能读取他人报告
        other = flows.register_user(api, "phase8.intruder", "路人甲")
        other_token = other.get("token")
        other_read = support.uc(api, other_token, "GET", f"/user-center/reports/{report_id}") if other_token else {"status": None, "payload": None}
        code = support.err_code(other_read["payload"])
        rec.check("未授权用户无法读取他人报告（IDOR 防护）",
                  other_token is not None and other_read["status"] in (403, 404) and code in ("REPORT_NOT_FOUND", "FORBIDDEN", "NOT_FOUND"),
                  expected="他人访问返回 403/404，error.code=REPORT_NOT_FOUND", actual=f"status={other_read['status']} code={code}")
        state["other_user"] = other

        # ---------- 2. 多轮咨询能力探明 ----------
        oapi_status, oapi, _ = api.call("GET", "/openapi.json")
        paths = list((oapi or {}).get("paths", {}).keys()) if isinstance(oapi, dict) else []
        advisor_paths = [p for p in paths if any(k in p.lower() for k in ("advisor", "consult", "conversation", "chat"))]
        rec.check("AI 顾问后端提供多轮咨询/对话接口（真实可调用）",
                  len(advisor_paths) >= 1,
                  expected="OpenAPI 存在 /advisor 或 /consult 或 /chat 等会话接口，可接收用户提问并返回回答",
                  actual=f"OpenAPI 共 {len(paths)} 条路径，匹配 advisor/consult/conversation/chat 的路径 = {advisor_paths or '无'}")
        # Round 2 起服务端已提供冻结契约端点 /api/v1/advisor/messages（Agent B 交付，
        # 主控在统一入口挂载）。历史上探测的 /advisor/chat、/advisor/consult、/consult
        # 从未实现，属过时假设，保留只会产生永久噪声。
        advisor_probe = "/api/v1/advisor/messages"
        st, payload, _ = api.call(
            "POST", advisor_probe, token=token, json_body={"text": "我的头皮偏油，预算 100 元内怎么选？"}
        )
        reply = (payload or {}).get("reply") if isinstance(payload, dict) else None
        rec.check(
            f"顾问会话端点 {advisor_probe} 可用",
            st == 200 and isinstance(reply, dict),
            expected="200 且返回 reply 对象（冻结契约 §2.2-1）",
            actual=f"HTTP {st}；reply 为对象={isinstance(reply, dict)}",
        )

        # ---------- 3. 以推荐引擎多轮会话代替：第 1 轮（读取画像 + 解释推荐） ----------
        r1 = support.reco(api, "POST", "/recommendations", token=token, json_body={
            "user_key": user_key, "profile": profile,
            "options": {"limit": 3, "budget_mode": "strict", "include_trace": True},
        })
        d1 = r1.get("data") if isinstance(r1.get("data"), dict) else {}
        recs1 = d1.get("recommendations") or []
        rec.check("第 1 轮咨询：依据授权报告派生的画像给出推荐", r1["status"] == 201 and len(recs1) == 3,
                  expected="201 且返回 3 个推荐", actual=f"status={r1['status']} n={len(recs1)} rec_id={d1.get('recommendation_id')}")
        if r1["status"] != 201 or len(recs1) != 3:
            return
        rec_id_1 = d1.get("recommendation_id")
        r1_ids = [dig(x, "product", "product_uid") for x in recs1]
        r1_prices = [float(dig(x, "product", "price_yuan") or 0) for x in recs1]
        # 同一 user_key 的历史会话记录可追回
        hist1 = support.reco(api, "GET", "/recommendations", token=token, params={"user_key": user_key, "limit": 20})
        hist1_items = (hist1.get("data") or {}).get("items") or []
        rec.check("多轮会话共享同一 user_key 的推荐历史（第 1 轮记录可查）",
                  any(i.get("recommendation_id") == rec_id_1 for i in hist1_items),
                  expected="GET /recommendations?user_key 包含第 1 轮 recommendation_id", actual=f"history_total={len(hist1_items)}")

        # ---------- 4. 检索商品 ----------
        first = recs1[0]
        p1 = first.get("product") or {}
        kw = (p1.get("name") or "")[:2]
        by_kw = support.reco(api, "GET", "/products", params={"keyword": kw, "page_size": 50})
        kw_data = by_kw.get("data") if isinstance(by_kw.get("data"), dict) else {}
        kw_items = kw_data.get("items") or []
        rec.check("顾问按关键词检索商品库（检索到商品且仅来自已发布已审核商品）",
                  by_kw["status"] == 200 and kw_data.get("total", 0) >= 1 and any(p1.get("product_uid") in (i.get("product_uid"), i.get("id")) for i in kw_items),
                  expected=f"GET /products?keyword={kw} 返回 ≥1 条且包含首推商品 {p1.get('product_uid')}",
                  actual=f"status={by_kw['status']} total={kw_data.get('total')} uids={[i.get('product_uid') for i in kw_items][:6]}")
        cat = p1.get("category")
        by_cat = support.reco(api, "GET", "/products", params={"category": cat, "page_size": 100})
        cat_items = (by_cat.get("data") or {}).get("items") or [] if isinstance(by_cat.get("data"), dict) else []
        rec.check("顾问按品类检索商品库（同品类商品全部命中该品类）",
                  by_cat["status"] == 200 and len(cat_items) >= 1 and all(i.get("category") == cat for i in cat_items),
                  expected=f"GET /products?category={cat} 200 且 category 一致", actual=f"status={by_cat['status']} n={len(cat_items)}")
        detail_p = support.reco(api, "GET", f"/products/{p1.get('product_uid')}")
        rec.check("检索到的商品可打开详情（成分/用法/注意事项齐全）",
                  detail_p["status"] == 200 and isinstance(dig(detail_p.get("data"), "product"), dict) and bool(dig(detail_p.get("data"), "product", "ingredients")),
                  expected="GET /products/{uid} 200 且 product.ingredients 非空",
                  actual=f"status={detail_p['status']} ingredients={len(dig(detail_p.get('data'), 'product', 'ingredients') or [])}")

        # ---------- 5. 解释推荐 ----------
        exp = support.reco(api, "GET", f"/recommendations/{rec_id_1}", token=token)
        exp_raw = exp.get("data") if isinstance(exp.get("data"), dict) else {}
        # 详情接口返回 {recommendation_id, ..., response: <推荐响应快照>}，推荐列表在 response.recommendations
        exp_data = exp_raw.get("response") if isinstance(exp_raw.get("response"), dict) else exp_raw
        exp_recs = exp_data.get("recommendations") or []
        why_ok = all(len(x.get("why_recommended") or []) >= 1 and len(x.get("dimension_scores") or []) >= 3 for x in exp_recs) and len(exp_recs) == 3
        rec.check("顾问解释推荐：快照含每条推荐的中文理由与维度得分",
                  exp["status"] == 200 and why_ok,
                  expected="GET /recommendations/{id} 200，3/3 条含 why_recommended 与 dimension_scores",
                  actual=f"status={exp['status']} n={len(exp_recs)} why_counts={[len(x.get('why_recommended') or []) for x in exp_recs]} why_top1={support.dumps((exp_recs[0].get('why_recommended') if exp_recs else []), 260)}")
        rec.check("顾问解释包含可读的中文理由文本（非占位符）",
                  exp_recs and all(isinstance(w, str) and len(w) >= 8 for w in (exp_recs[0].get("why_recommended") or [])),
                  expected="第一条推荐的 why_recommended 为 ≥8 字的中文字符串", actual=support.dumps((exp_recs[0].get("why_recommended") if exp_recs else [])[:2], 240))

        # ---------- 6. 调整预算 → 重新推荐 ----------
        new_budget = 60.0
        profile2 = dict(profile)
        profile2["budget_max"] = new_budget
        r2 = support.reco(api, "POST", "/recommendations", token=token, json_body={
            "user_key": user_key, "profile": profile2,
            "options": {"limit": 3, "budget_mode": "strict", "include_trace": True},
        })
        d2 = r2.get("data") if isinstance(r2.get("data"), dict) else {}
        recs2 = d2.get("recommendations") or []
        rec.check("调整预算后重新推荐成功（新 recommendation_id，新的 3 条结果）",
                  r2["status"] == 201 and bool(d2.get("recommendation_id")) and d2.get("recommendation_id") != rec_id_1 and len(recs2) == 3,
                  expected="201，新 recommendation_id ≠ 第 1 轮，3 条推荐", actual=f"status={r2['status']} old_id={rec_id_1} new_id={d2.get('recommendation_id')} n={len(recs2)}")
        r2_prices = [float(dig(x, "product", "price_yuan") or 0) for x in recs2]
        rec_id_2 = d2.get("recommendation_id")
        rec.check("新预算严格生效：调整后所有推荐商品价格 ≤ ¥60",
                  len(recs2) == 3 and all(p <= new_budget for p in r2_prices),
                  expected="3 条推荐价格均 ≤ 60", actual=f"prices={r2_prices}")
        trace2 = d2.get("trace") or {}
        hard2 = trace2.get("hard_filter") or {}
        rec.check("重推 trace 记录新预算与新增的被预算排除商品",
                  isinstance(hard2.get("budget"), dict) and float(hard2["budget"].get("max_yuan") or 0) == new_budget and (hard2.get("by_reason") or {}).get("BUDGET_EXCEEDED", 0) >= 1,
                  expected="trace.hard_filter.budget.max_yuan=60 且 BUDGET_EXCEEDED ≥1", actual=f"budget={support.dumps(hard2.get('budget'), 160)} by_reason={hard2.get('by_reason')}")
        rec.check("预算收紧后推荐结果确实变化（与第 1 轮 Top3 不完全相同且更便宜）",
                  [dig(x, "product", "product_uid") for x in recs2] != r1_ids and max(r2_prices) < max(r1_prices),
                  expected="Top3 集合变化且最高价下降", actual=f"r1={list(zip(r1_ids, r1_prices))} r2={[(dig(x, 'product', 'product_uid'), p) for x, p in zip(recs2, r2_prices)]}")
        # 落库校验第 2 轮推荐记录
        db_r2 = db.one("select id, user_key, request_json from reco_recommendations where id = %s", (rec_id_2,)) if rec_id_2 else None
        req_blob = str((db_r2 or {}).get("request_json") or "")
        rec.check("第 2 轮推荐（调整预算后）已落库且请求参数含 budget_max=60",
                  bool(db_r2) and db_r2.get("user_key") == user_key and ("60" in req_blob),
                  expected="reco_recommendations 新行存在且 request_json 含预算 60", actual=f"db_row={'yes' if db_r2 else 'no'} request_has_60={'60' in req_blob}")
        rec.check("第 2 轮推荐理由同步更新（预算匹配理由出现新预算值）",
                  all(len(x.get("why_recommended") or []) >= 1 for x in recs2)
                  and any("60" in str(w) for x in recs2 for w in (x.get("why_recommended") or []))
                  and d1.get("profile_summary") != d2.get("profile_summary"),
                  expected="why_recommended 中出现 『60』 的预算匹配理由，profile_summary 反映调整", actual=f"why_sample={support.dumps([(x.get('why_recommended') or [])[:2] for x in recs2[:1]], 420)} summary2={support.dumps(d2.get('profile_summary'), 220)}")

        # ---------- 7. 重新推荐结果与数据库/详情仍一致（链路闭环） ----------
        db_ok = True
        for x in recs2:
            p = x.get("product") or {}
            row = db.one("select product_uid, name, price_cents, review_status, is_active from reco_products where id = %s", (p.get("id"),))
            if not row or row.get("product_uid") != p.get("product_uid") or row.get("review_status") != "approved" or not row.get("is_active"):
                db_ok = False
        rec.check("重推结果仍全部来自数据库已发布已审核且未超新预算的真实商品", db_ok and len(recs2) == 3,
                  expected="3/3 数据库行 approved+active 且与返回一致", actual=f"db_ok={db_ok} n={len(recs2)}")
        state["advisor_rounds"] = {"round1": rec_id_1, "round2": rec_id_2, "r1_ids": r1_ids, "r2_ids": [dig(x, "product", "product_uid") for x in recs2], "r2_prices": r2_prices}
    except Exception as exc:  # noqa: BLE001
        rec.step("链路四执行未中断", False, expected="无异常", actual=repr(exc)[:500])
    finally:
        rec.end("链路四：授权报告→多轮咨询→检索→解释→调预算→重推")
