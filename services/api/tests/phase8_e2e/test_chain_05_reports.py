"""链路五：报告管理 —— 生成报告 → 历史报告 → 报告详情 → 报告对比 → 趋势分析 → 删除报告。"""
from __future__ import annotations

from . import harness, support
from .harness import dig


def test_chain_05_report_management(api, db, rec, state):
    rec.begin("chain-05", "链路五：报告管理",
              "生成报告 → 历史报告 → 报告详情 → 报告对比 → 趋势分析 → 删除报告")
    try:
        u = support.primary_user(api, state)
        token = u["token"]
        uid = u["user_id"]
        first_id = state.get("uc_report_id")
        if not first_id:
            rec.step("前置报告来自链路二", False, expected="已有第一份个人中心报告", actual="缺失")
            return

        # ---------- 1. 生成第二份报告（同一用户再次完成一次 AI 分析） ----------
        q2 = harness.default_questionnaire(notes="phase8 E2E：第二份报告，近期作息改善，出油减少。")
        q2.update({"scalp_oiliness": "normal", "dandruff": "none", "sleep_hours": "7_to_8", "stress_level": "low", "care_goals": ["volume", "scalp_soothing"]})
        res2 = support.run_uc_analysis(api, token, q2, nickname="蜜友小禾")
        aid2 = res2.get("analysis_id")
        rec.check("再次发起 AI 分析并完成（第二份报告来源）",
                  bool(aid2) and res2.get("terminal") and res2.get("report_status") == 200,
                  expected="第二次分析到达终态且报告 200", actual=f"analysis_id={aid2} terminal={res2.get('terminal')} state={(res2.get('snapshot') or {}).get('state')} report_status={res2.get('report_status')}")
        pc2 = res2.get("personal_center") if isinstance(res2.get("personal_center"), dict) else {}
        second_id = pc2.get("id")
        rec.check("第二份报告生成并投影到个人中心（uc_reports 新增一行）",
                  bool(second_id) and second_id != first_id, expected="新 uc_report.id ≠ 第一份", actual=f"second_id={second_id} first_id={first_id}")
        db_cnt = db.scalar("select count(*) from uc_reports where user_id = %s", (uid,))
        rec.check("个人中心报告表 uc_reports 共 2 条", db_cnt == 2, expected="2", actual=f"db_count={db_cnt}")
        state["uc_report_id_2"] = second_id
        state["analysis_id_2"] = aid2
        state["uc_report_payload_2"] = pc2

        # ---------- 2. 历史报告 ----------
        hist = support.uc(api, token, "GET", "/user-center/reports")
        items = (hist["payload"] or {}).get("items", []) if isinstance(hist["payload"], dict) else []
        ids = [i.get("id") for i in items]
        rec.check("历史报告列表返回 2 份且包含新旧两份报告",
                  hist["status"] == 200 and len(items) == 2 and set(ids) == {first_id, second_id},
                  expected=f"items=2 且 id 集合为 {{{first_id}, {second_id}}}", actual=f"status={hist['status']} total={(hist['payload'] or {}).get('total') if isinstance(hist['payload'], dict) else None} ids={ids}")
        rec.check("历史报告摘要字段齐全（标题/日期/综合分/指标项）",
                  all(i.get("title") and i.get("report_date") and isinstance(i.get("overall_score"), int) and len(i.get("metric_items") or []) == 6 for i in items),
                  expected="每份摘要含 title/report_date/overall_score/metric_items(6)", actual=support.dumps([{k: i.get(k) for k in ("title", "report_date", "overall_score")} for i in items], 320))

        # ---------- 3. 报告详情 ----------
        d1 = support.uc(api, token, "GET", f"/user-center/reports/{first_id}")
        r1 = dig(d1["payload"], "report") or {}
        rec.check("报告详情接口返回完整内容（综合分 + 6 维度指标 + 摘要 + 建议 + 来源）",
                  d1["status"] == 200 and r1.get("id") == first_id and isinstance(r1.get("metrics"), dict) and len(r1["metrics"]) == 6
                  and bool(r1.get("summary")) and isinstance(r1.get("recommendations"), list),
                  expected="200；report.id 一致；metrics 6 项；summary 非空；recommendations 为列表",
                  actual=f"status={d1['status']} metrics={support.dumps(r1.get('metrics'), 200)} rec_len={len(r1.get('recommendations') or [])} source={r1.get('source')}")
        row1 = db.one("select id, title, overall_score, metrics, summary, recommendations, source, source_ref from uc_reports where id = %s", (first_id,)) or {}
        rec.check("报告详情与数据库一致（分数/指标/建议逐项比对）",
                  row1 and r1.get("overall_score") == row1.get("overall_score") and r1.get("metrics") == row1.get("metrics") and r1.get("recommendations") == (row1.get("recommendations") or []),
                  expected="接口返回的 overall_score/metrics/recommendations 与 uc_reports 行完全一致",
                  actual=f"api_score={r1.get('overall_score')} db_score={row1.get('overall_score')} metrics_equal={r1.get('metrics') == row1.get('metrics')} recs_api={len(r1.get('recommendations') or [])} recs_db={len(row1.get('recommendations') or [])}")

        # ---------- 4. 报告对比 ----------
        cmp_ = support.uc(api, token, "GET", "/user-center/reports/compare", params={"base_id": first_id, "target_id": second_id})
        cd = cmp_["payload"] if isinstance(cmp_["payload"], dict) else {}
        base_s = cd.get("base") or {}
        tgt_s = cd.get("target") or {}
        metric_rows = cd.get("metrics") or []
        rec.check("报告对比接口返回两份报告与 6 维度差异",
                  cmp_["status"] == 200 and base_s.get("id") == first_id and tgt_s.get("id") == second_id and len(metric_rows) == 6,
                  expected=f"200；base.id={first_id} target.id={second_id} metrics 6 行", actual=f"status={cmp_['status']} base={base_s.get('id')} target={tgt_s.get('id')} metrics={len(metric_rows)}")
        row2 = db.one("select id, overall_score, metrics from uc_reports where id = %s", (second_id,)) or {}
        r1m = row1.get("metrics") or {}
        r2m = row2.get("metrics") or {}
        delta_ok = all((m.get("target") == r2m.get(m.get("key")) and m.get("base") == r1m.get(m.get("key")) and m.get("delta") == (m.get("target") - m.get("base"))) for m in metric_rows)
        ov = cd.get("overall") or {}
        rec.check("对比结果与数据库逐项一致：每个指标 delta = target − base，overall.delta 同口径",
                  delta_ok and ov.get("base") == row1.get("overall_score") and ov.get("target") == row2.get("overall_score")
                  and ov.get("delta") == (row2.get("overall_score") - row1.get("overall_score")),
                  expected="6 个 metrics.delta 与 overall.delta 均等于库中 target−base",
                  actual=f"delta_ok={delta_ok} overall={support.dumps(ov, 260)} metrics={support.dumps([(m.get('key'), m.get('delta')) for m in metric_rows], 200)}")
        rec.check("对比结论含文字洞察（insights 非空）与方向标签",
                  isinstance(cd.get("insights"), list) and len(cd.get("insights") or []) >= 1 and bool(ov.get("direction_label")),
                  expected="insights ≥1 且 overall.direction_label 非空", actual=f"insights={support.dumps(cd.get('insights'), 220)} direction={ov.get('direction_label')}")
        bad = support.uc(api, token, "GET", "/user-center/reports/compare", params={"base_id": first_id, "target_id": first_id})
        rec.check("对比同一份报告被拒绝（SAME_REPORT 400）", bad["status"] == 400 and support.err_code(bad["payload"]) == "SAME_REPORT",
                  expected="400 SAME_REPORT", actual=f"status={bad['status']} code={support.err_code(bad['payload'])}")

        # ---------- 5. 趋势分析 ----------
        tr = support.uc(api, token, "GET", "/user-center/hair-trends", params={"metric": "overall"})
        td = tr["payload"] if isinstance(tr["payload"], dict) else {}
        pts = td.get("points") or []
        rec.check("发质趋势（综合评分）：2 个数据点、顺序为旧→新、delta 与库一致",
                  tr["status"] == 200 and td.get("report_count") == 2 and len(pts) == 2
                  and [p.get("report_id") for p in pts] == [first_id, second_id]
                  and td.get("first", {}).get("value") == row1.get("overall_score") and td.get("latest", {}).get("value") == row2.get("overall_score")
                  and td.get("delta") == (row2.get("overall_score") - row1.get("overall_score")),
                  expected=f"report_count=2，points 顺序 [{first_id}, {second_id}]，first/latest/delta 与 uc_reports 一致",
                  actual=f"status={tr['status']} count={td.get('report_count')} points={support.dumps(pts, 300)} delta={td.get('delta')} direction={td.get('direction_label')}")
        rec.check("趋势接口给出方向判断与可用指标列表（7 项）",
                  td.get("direction") in ("up", "down", "flat") and len(td.get("available_metrics") or []) == 7
                  and td.get("average") == round((row1.get("overall_score") + row2.get("overall_score")) / 2, 1),
                  expected="direction ∈ up/down/flat；available_metrics=7；average=两报告均值", actual=f"direction={td.get('direction')} metrics={len(td.get('available_metrics') or [])} avg={td.get('average')} best={support.dumps(td.get('best'), 160)} worst={support.dumps(td.get('worst'), 160)}")
        tr_m = support.uc(api, token, "GET", "/user-center/hair-trends", params={"metric": "moisture"})
        tdm = tr_m["payload"] if isinstance(tr_m["payload"], dict) else {}
        rec.check("趋势分析支持切换维度（moisture 维度值来自 uc_reports.metrics）",
                  tr_m["status"] == 200 and [p.get("value") for p in tdm.get("points", [])] == [r1m.get("moisture"), r2m.get("moisture")],
                  expected=f"points 值 = [{r1m.get('moisture')}, {r2m.get('moisture')}]", actual=f"values={[p.get('value') for p in tdm.get('points', [])]} delta={tdm.get('delta')} label={tdm.get('metric_label')}")
        tr_bad = support.uc(api, token, "GET", "/user-center/hair-trends", params={"metric": "not_a_metric"})
        rec.check("趋势接口拒绝非法指标（INVALID_METRIC 400）", tr_bad["status"] == 400 and support.err_code(tr_bad["payload"]) == "INVALID_METRIC",
                  expected="400 INVALID_METRIC", actual=f"status={tr_bad['status']} code={support.err_code(tr_bad['payload'])}")

        # ---------- 6. 删除报告 ----------
        del_try = api.call("DELETE", f"/api/v1/user-center/reports/{first_id}", token=token)
        rec.check("报告支持单条删除（DELETE /user-center/reports/{id}）", del_try[0] in (200, 204),
                  expected="200/204 且指定报告被删除，其余报告保留",
                  actual=f"HTTP {del_try[0]}；个人中心路由未提供任何单条删除/更新报告的接口（只有列表、详情、对比、趋势与隐私中心按类别删除）")
        if del_try[0] in (200, 204):
            after1 = db.scalar("select count(*) from uc_reports where user_id = %s", (uid,))
            rec.check("单条删除后剩余 1 份报告", after1 == 1, expected="1", actual=f"remaining={after1}")
        # 系统实际可用的删除通道：隐私中心按数据类别删除「报告」
        before_uc = db.scalar("select count(*) from uc_reports where user_id = %s", (uid,))
        before_ai = db.scalar("select count(*) from reports where analysis_id in (%s, %s)", (state.get("analysis_id"), aid2))
        dres = support.uc(api, token, "POST", "/user-center/privacy/data-deletion", body={"scopes": ["reports"]})
        dd = dres["payload"] if isinstance(dres["payload"], dict) else {}
        after_uc = db.scalar("select count(*) from uc_reports where user_id = %s", (uid,))
        after_ai = db.scalar("select count(*) from reports where analysis_id in (%s, %s)", (state.get("analysis_id"), aid2))
        rec.check("通过隐私中心删除「reports」数据类别成功：uc_reports 中该用户报告清零",
                  dres["status"] == 200 and (dd.get("deleted_counts") or {}).get("reports", 0) == before_uc and after_uc == 0,
                  expected=f"200；deleted_counts.reports={before_uc}；删除后 uc_reports=0", actual=f"status={dres['status']} deleted_counts={support.dumps(dd.get('deleted_counts'), 200)} after_uc={after_uc} before={before_uc}")
        rec.check("删除报告后个人中心同步更新：列表为空、概览 stats.reports=0、详情不可访问",
                  support.uc(api, token, "GET", "/user-center/reports")["payload"].get("total") == 0
                  and support.uc(api, token, "GET", "/user-center/overview")["payload"].get("stats", {}).get("reports") == 0
                  and support.uc(api, token, "GET", f"/user-center/reports/{first_id}")["status"] == 404,
                  expected="GET /reports total=0；overview.stats.reports=0；旧报告详情 404",
                  actual=f"list_total={support.uc(api, token, 'GET', '/user-center/reports')['payload'].get('total')} stats={support.uc(api, token, 'GET', '/user-center/overview')['payload'].get('stats', {}).get('reports')} detail={support.uc(api, token, 'GET', f'/user-center/reports/{first_id}')['status']}")
        anon_status = api.call("GET", f"/api/v1/analyses/{state.get('analysis_id')}/report")[0]
        rec.check("删除个人中心报告后，AI 分析原始报告（第三阶段 reports 表 / 匿名报告接口）是否已同步清除",
                  after_ai == 0,
                  expected="删除用户报告数据后，来源分析报告不应再保留（隐私删除应覆盖派生数据源）",
                  actual=f"uc_reports: {before_uc}→{after_uc}；第三阶段 reports 表仍有 {after_ai} 行（删除前 {before_ai} 行）；匿名接口 /api/v1/analyses/{state.get('analysis_id')}/report 仍可读取 = {anon_status == 200}")
        state["reports_deleted"] = True
    except Exception as exc:  # noqa: BLE001
        rec.step("链路五执行未中断", False, expected="无异常", actual=repr(exc)[:500])
    finally:
        rec.end("链路五：生成→历史→详情→对比→趋势→删除报告")
