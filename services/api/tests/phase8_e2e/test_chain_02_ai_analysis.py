"""链路二：AI 发质分析 —— 上传 → 质检 → 问卷 → 提交 → 图像分析 → 知识库检索 → 发质档案 → 报告保存。"""
from __future__ import annotations

from . import flows, harness, support
from .harness import dig, unwrap

BASE = "/api/v1/user-center/analyses"


def test_chain_02_ai_analysis(api, db, rec, state):
    rec.begin("chain-02", "链路二：AI 发质分析",
              "照片上传 → 质量检查 → 问卷填写 → 任务提交 → 图像分析 → 知识库检索 → 发质档案生成 → 报告保存")
    try:
        u = support.primary_user(api, state)
        token = u["token"]
        uid = u["user_id"]
        q = harness.default_questionnaire(notes="phase8 E2E：最近熬夜较多，希望改善发根扁塌。")

        # 1. 建立分析任务
        st, snap, _ = api.call("POST", BASE, token=token, json_body={"nickname": "蜜友小禾"})
        aid = snap.get("id") if isinstance(snap, dict) else None
        rec.check("登录用户创建分析任务并绑定归属", st == 201 and bool(aid) and snap.get("state") == "draft",
                  expected="POST /user-center/analyses 201，返回 id 且 state=draft",
                  actual=f"status={st} id={aid} state={snap.get('state') if isinstance(snap, dict) else None}")
        link = db.one("select user_id from integration_analysis_links where analysis_id = %s", (aid,)) if aid else None
        row = db.one("select state from analyses where id = %s", (aid,)) if aid else None
        rec.check("任务归属写入数据库（integration_analysis_links + analyses）",
                  bool(link) and link.get("user_id") == uid and row is not None,
                  expected=f"link.user_id={uid} 且 analyses 行存在", actual=f"link={link} analyses={row}")
        state["analysis_id"] = aid
        state["analysis_links"] = str(aid)

        # 2. 质量检查：不合格照片被拦截
        bad_bytes = api.call("POST", f"{BASE}/{aid}/photos", token=token, params={"view_type": "top"},
                             files={"file": ("bad.bin", b"phase8-not-an-image-content", "image/jpeg")})
        tiny = api.call("POST", f"{BASE}/{aid}/photos", token=token, params={"view_type": "top"},
                        files={"file": ("tiny.jpg", harness.make_photo(seed=7, size=(64, 64)), "image/jpeg")})
        tiny_body = tiny[1] if isinstance(tiny[1], dict) else {}
        tiny_photo = tiny_body.get("photo") if isinstance(tiny_body.get("photo"), dict) else None
        if not isinstance(tiny_photo, dict):
            # 上传接口返回分析快照：照片列表在 photos[]（按创建时间升序），最后一张即刚上传的照片
            tiny_photos = tiny_body.get("photos") if isinstance(tiny_body.get("photos"), list) else []
            tiny_photo = tiny_photos[-1] if tiny_photos and isinstance(tiny_photos[-1], dict) else tiny_body
        tiny_rejected = tiny[0] not in (200, 201) or tiny_photo.get("quality_passed") is False
        rec.check("质量检查拦截非图片文件", bad_bytes[0] not in (200, 201),
                  expected="上传非图片字节返回 4xx", actual=f"status={bad_bytes[0]} body={support.dumps(bad_bytes[1], 160)}")
        # 若非图片上传意外成功，需清理该照片，避免干扰后续合法照片数量校验
        if bad_bytes[0] in (200, 201):
            bid = dig(bad_bytes[1], "photo", "id") or dig(bad_bytes[1], "photos", "0", "id")
            if bid:
                api.call("DELETE", f"{BASE}/{aid}/photos/{bid}", token=token)
        rec.check("质量检查拦截低分辨率照片（不通过质检）", tiny_rejected,
                  expected="64×64 照片被拒收，或入库但 quality_passed=false",
                  actual=f"status={tiny[0]} quality_passed={tiny_photo.get('quality_passed')} body={support.dumps(tiny[1], 220)}")
        if tiny[0] in (200, 201) and tiny_photo.get("id"):
            api.call("DELETE", f"{BASE}/{aid}/photos/{tiny_photo.get('id')}", token=token)
        good_count = db.scalar("select count(*) from photos where analysis_id = %s and quality_passed = true", (aid,))
        rec.check("不合格照片未写入有效照片（数据库 quality_passed=true 数为 0）", good_count == 0,
                  expected="0", actual=f"quality_passed_true_count={good_count}")

        # 3. 上传合格照片（top + hairline）
        top = api.call("POST", f"{BASE}/{aid}/photos", token=token, params={"view_type": "top"},
                       files={"file": ("top.jpg", harness.make_photo(seed=1), "image/jpeg")})
        hair = api.call("POST", f"{BASE}/{aid}/photos", token=token, params={"view_type": "hairline"},
                        files={"file": ("hairline.jpg", harness.make_photo(seed=2), "image/jpeg")})
        rec.check("上传头顶与发际线两张合格照片通过质检", top[0] == 201 and hair[0] == 201,
                  expected="两张均 201", actual=f"top={top[0]} hairline={hair[0]}")
        ph = db.query("select view_type, quality_status, quality_passed, width, height from photos where analysis_id = %s order by view_type", (aid,))
        rec.check("照片质检结果落库（2 张 pass，宽高记录）", len(ph) == 2 and all(p["quality_passed"] for p in ph) and all((p.get("width") or 0) >= 600 for p in ph),
                  expected="photos 表 2 行，quality_passed=true，width>=600", actual=support.dumps(ph, 400))
        s_after = api.call("GET", f"{BASE}/{aid}", token=token)[1]
        rec.check("上传后快照 photos_ready=true 且 missing_views 为空",
                  isinstance(s_after, dict) and s_after.get("photos_ready") is True and not s_after.get("missing_views"),
                  expected="photos_ready=true missing_views=[]", actual=f"photos_ready={s_after.get('photos_ready') if isinstance(s_after, dict) else None} missing={s_after.get('missing_views') if isinstance(s_after, dict) else None}")

        # 4. 问卷填写
        saved = api.call("PUT", f"{BASE}/{aid}/questionnaire", token=token, json_body=q)
        qrow = db.one("select payload from questionnaires where analysis_id = %s", (aid,)) or {}
        payload_q = qrow.get("payload") if isinstance(qrow.get("payload"), dict) else {}
        rec.check("问卷保存成功并写入数据库", saved[0] == 200 and payload_q.get("notes") == q["notes"],
                  expected="PUT questionnaire 200，questionnaires.payload.notes 与提交一致",
                  actual=f"status={saved[0]} db_notes={payload_q.get('notes')}")
        rec.check("问卷提交后任务进入可开始状态（questionnaire_submitted=true, can_start=true）",
                  saved[0] == 200 and isinstance(saved[1], dict) and saved[1].get("questionnaire_submitted") is True and saved[1].get("can_start") is True,
                  expected="questionnaire_submitted=true can_start=true",
                  actual=f"questionnaire_submitted={saved[1].get('questionnaire_submitted') if isinstance(saved[1], dict) else None} can_start={saved[1].get('can_start') if isinstance(saved[1], dict) else None}")

        # 5. 任务提交 → 图像分析（多智能体）
        started = api.call("POST", f"{BASE}/{aid}/start", token=token)
        rec.check("提交分析任务返回 202 并进入队列", started[0] == 202,
                  expected="202", actual=f"status={started[0]} state={started[1].get('state') if isinstance(started[1], dict) else None}")
        deadline_state = None
        for _ in range(1):
            pass
        # 轮询至终态
        import time as _time
        snap = {}
        observed: list = []
        t_end = _time.monotonic() + 180.0
        while _time.monotonic() < t_end:
            s3, p3, _ = api.call("GET", f"{BASE}/{aid}", token=token)
            if s3 == 200 and isinstance(p3, dict):
                snap = p3
                pair = (str(p3.get("state")), int((p3.get("progress") or {}).get("percent", 0) or 0))
                if not observed or observed[-1] != pair:
                    observed.append(pair)
                if pair[0] in flows.TERMINAL_ANALYSIS_STATES:
                    break
            _time.sleep(0.5)
        terminal_state = snap.get("state")
        rec.check("多智能体分析运行至完成态（completed / completed_degraded）",
                  terminal_state in ("completed", "completed_degraded") and bool(snap.get("completed_at")),
                  expected="state=completed*，completed_at 非空", actual=f"state={terminal_state} completed_at={snap.get('completed_at')} observed={observed}",
                  evidence={"progress": snap.get("progress"), "error": snap.get("error_message")})
        db_a = db.one("select state, completed_at, error_code from analyses where id = %s", (aid,)) or {}
        rec.check("analyses 表状态与完成时间已更新", db_a.get("state") == terminal_state and db_a.get("completed_at") is not None,
                  expected=f"analyses.state={terminal_state} completed_at 非空", actual=f"state={db_a.get('state')} completed_at={db_a.get('completed_at')} error={db_a.get('error_code')}")
        runs = db.query("select agent, step, status from agent_runs where analysis_id = %s order by started_at", (aid,))
        agents = sorted({r["agent"] for r in runs if r.get("agent")})
        success_runs = [r for r in runs if r.get("status") in ("success", "succeeded", "ok", "completed")]
        rec.check("多智能体运行记录落库（OrchestratorAgent 等多 Agent 成功执行）",
                  len(runs) >= 3 and len(agents) >= 2 and len(success_runs) >= 1,
                  expected="agent_runs ≥3 条、≥2 个 Agent、存在成功记录", actual=f"runs={len(runs)} agents={agents} statuses={sorted({r['status'] for r in runs})}",
                  evidence={"runs": runs[:12]})
        calls = db.query("select agent, modality, provider, model, status from ai_calls where analysis_id = %s", (aid,))
        failed_calls = [c for c in calls if c.get("status") not in ("success", "succeeded", "ok")]
        rec.check("模型调用记录落库且无失败调用", len(calls) >= 1 and not failed_calls,
                  expected="ai_calls ≥1 且所有 status=success", actual=f"calls={len(calls)} failed={failed_calls[:3]} agents={sorted({c['agent'] for c in calls})}",
                  evidence={"calls": calls[:10]})
        ev = db.query("select event, from_state, to_state from state_events where analysis_id = %s order by created_at", (aid,))
        rec.check("状态流转事件完整记录（start → 完成）", len(ev) >= 4 and any(e["event"] == "start" for e in ev),
                  expected="state_events ≥4 条且包含 start 事件", actual=f"events={[(e['event'], e['to_state']) for e in ev][:12]}")

        # 6. 读取报告（同时触发个人中心历史投影）
        rep = api.call("GET", f"{BASE}/{aid}/report", token=token)
        bundle = rep[1] if isinstance(rep[1], dict) else {}
        report = bundle.get("report") if isinstance(bundle.get("report"), dict) else {}
        content = support.content_of(report)
        state["report_id"] = report.get("id")
        state["report_payload"] = report
        state["report_content"] = content
        rec.check("报告接口返回成功并包含结构化报告", rep[0] == 200 and bool(report.get("id")) and isinstance(content, dict) and bool(content.get("hair_profile")),
                  expected="GET .../report 200，report.id 存在，content.hair_profile 非空",
                  actual=f"status={rep[0]} report_id={report.get('id')} content_keys={sorted(content.keys())[:16]}")
        hp = content.get("hair_profile") or {}
        rec.check("发质档案生成：hair_profile 关键字段齐全",
                  all(k in hp for k in ("summary", "scalp_type", "hair_quality", "hair_loss_risk", "oiliness_score")) and bool(hp.get("summary")),
                  expected="hair_profile 含 summary/scalp_type/hair_quality/hair_loss_risk/oiliness_score",
                  actual=support.dumps(hp, 480))
        retrieval = content.get("retrieval") or {}
        sys_sources = retrieval.get("sources") or []
        rec.check("知识库检索发生且报告带引用来源（retrieval.sources 非空）",
                  isinstance(retrieval, dict) and len(sys_sources) >= 1 and bool(retrieval.get("mode")),
                  expected="retrieval.sources ≥1 条，含 id/title/score", actual=f"mode={retrieval.get('mode')} degraded={retrieval.get('degraded')} sources={support.dumps(sys_sources, 420)}",
                  evidence={"retrieval_meta": retrieval.get("meta")})
        analysis_recs = content.get("recommendations") or {}
        rec.check("AI 护理建议生成（routine 护理步骤与成分指导）",
                  isinstance(analysis_recs, dict) and len(analysis_recs.get("routine") or []) >= 2,
                  expected="content.recommendations.routine ≥2 步", actual=f"routine_steps={len(analysis_recs.get('routine') or []) if isinstance(analysis_recs, dict) else 0} keys={list(analysis_recs.keys()) if isinstance(analysis_recs, dict) else type(analysis_recs).__name__}")
        rrow = db.one("select id, status, version, length(markdown) as md_len, length(content_json::text) as cj_len from reports where analysis_id = %s", (aid,)) or {}
        rec.check("报告保存到数据库 reports 表（status=final，正文与 Markdown 非空）",
                  bool(rrow) and rrow.get("status") == "final" and (rrow.get("md_len") or 0) > 50 and (rrow.get("cj_len") or 0) > 100,
                  expected="reports 行存在 status=final，markdown/content 非空", actual=support.dumps(rrow, 260))

        # 7. 报告投影到个人中心（个人中心同步）
        pc = bundle.get("personal_center") if isinstance(bundle.get("personal_center"), dict) else {}
        state["uc_report_id"] = pc.get("id")
        ucrow = db.one("select id, title, source, source_ref, overall_score, metrics, recommendations from uc_reports where source_ref = %s", (aid,))
        rec.check("报告保存后同步投影到个人中心 uc_reports（id 一致、来源 ai_analysis）",
                  bool(ucrow) and ucrow.get("source_ref") == aid and bool(pc.get("id")) and pc.get("id") == ucrow.get("id"),
                  expected="uc_reports 行 source_ref=analysis_id，接口 personal_center.id 与库一致",
                  actual=f"uc_row={'yes' if ucrow else 'no'} source={ucrow.get('source') if ucrow else None} pc_id={pc.get('id')} db_id={ucrow.get('id') if ucrow else None} overall={ucrow.get('overall_score') if ucrow else None} metrics={support.dumps(ucrow.get('metrics') if ucrow else None, 200)}")
        rec.check("同步到个人中心的报告含六个维度指标与综合评分",
                  bool(ucrow) and isinstance(ucrow.get("metrics"), dict) and len(ucrow.get("metrics") or {}) == 6 and (ucrow.get("overall_score") or 0) > 0,
                  expected="metrics 6 项，overall_score>0", actual=f"metrics={support.dumps(ucrow.get('metrics') if ucrow else None, 240)} overall={ucrow.get('overall_score') if ucrow else None}")
        recs_pc = ucrow.get("recommendations") if ucrow else None
        rec.check("同步到个人中心的报告保留护理建议（recommendations 非空）",
                  isinstance(recs_pc, list) and len(recs_pc) >= 1,
                  expected="uc_reports.recommendations 至少 1 条（由 AI 报告投影）", actual=f"type={type(recs_pc).__name__} len={len(recs_pc) if isinstance(recs_pc, list) else 'n/a'} sample={support.dumps(recs_pc[:2] if isinstance(recs_pc, list) else recs_pc, 260)}")
        hist = support.uc(api, token, "GET", "/user-center/reports")
        hist_items = hist["payload"].get("items", []) if isinstance(hist["payload"], dict) else []
        rec.check("个人中心历史报告列表出现新报告", hist["status"] == 200 and any(i.get("id") == ucrow.get("id") or i.get("source_ref") == aid for i in hist_items if isinstance(i, dict)),
                  expected="GET /user-center/reports items 包含该报告", actual=f"status={hist['status']} total={hist['payload'].get('total') if isinstance(hist['payload'], dict) else None} ids={[i.get('id') for i in hist_items][:5]}")
        ov = support.uc(api, token, "GET", "/user-center/overview")
        stats = ov["payload"].get("stats", {}) if isinstance(ov["payload"], dict) else {}
        rec.check("个人中心概览 stats.reports 同步更新", stats.get("reports") == 1, expected="1", actual=f"stats.reports={stats.get('reports')}")
        ulist = support.uc(api, token, "GET", "/user-center/analyses")
        uitems = ulist["payload"].get("items", []) if isinstance(ulist["payload"], dict) else []
        rec.check("个人中心我的分析任务列表包含该任务", any(i.get("id") == aid for i in uitems if isinstance(i, dict)),
                  expected=f"GET /user-center/analyses items 包含 {aid}", actual=f"total={ulist['payload'].get('total') if isinstance(ulist['payload'], dict) else None} ids={[i.get('id') for i in uitems][:4]}")
    except Exception as exc:  # noqa: BLE001
        rec.step("链路二执行未中断", False, expected="无异常", actual=repr(exc)[:500])
    finally:
        rec.end("链路二：上传→质检→问卷→多智能体分析→检索→档案→报告→个人中心投影")
