"""链路三：精准推荐 —— 读取发质档案 → 成分过滤 → 预算过滤 → 向量召回 → 排序 → Top3 → 推荐理由。"""
from __future__ import annotations

from . import harness, support
from .harness import dig, unwrap


def test_chain_03_recommendation(api, db, rec, state):
    rec.begin("chain-03", "链路三：精准推荐",
              "读取发质档案 → 成分过滤 → 预算过滤 → 向量召回 → 推荐排序 → Top3 商品 → 推荐理由展示")
    try:
        u = support.primary_user(api, state)
        uid = u["user_id"]
        admin = support.admin_token(api, state)
        aid = state.get("analysis_id")

        # 0. 商品数据集就绪（若尚未发布则走导入→审核→发布）
        ensured = support.ensure_dataset(api, state, "product", tag="phase8-product")
        version_id = ensured.get("version_id")
        rec.check("推荐商品数据集已发布（本次联调导入/复用）", bool(version_id),
                  expected="存在已发布 product 版本", actual=f"version_id={version_id} reused={ensured.get('reused')}")
        db_approved = db.scalar("select count(*) from reco_products where dataset_version_id = %s and review_status = 'approved' and is_active", (version_id,))
        rec.check("商品库审核通过数量与数据库一致（31 条演示商品）", db_approved == 31,
                  expected="31", actual=f"db_approved={db_approved}")

        # 1. 读取发质档案（来自链路二：数据库 questionnaires + reports.hair_profile）
        qrow = db.one("select payload from questionnaires where analysis_id = %s", (aid,)) if aid else None
        answers = (qrow or {}).get("payload") or {}
        report = state.get("report_payload") or {}
        hp = support.content_of(report).get("hair_profile") or {}
        rec.check("读取发质档案：问卷答案 + hair_profile 均来自数据库",
                  bool(answers.get("scalp_oiliness")) and bool(answers.get("hair_type")) and bool(hp.get("summary")),
                  expected="questionnaires.payload.scalp_oiliness/hair_type 与 hair_profile.summary 非空",
                  actual=f"scalp_oiliness={answers.get('scalp_oiliness')} hair_type={answers.get('hair_type')} summary_len={len(hp.get('summary') or '')}")
        profile = dict(answers)
        profile.update({
            "budget_min": 0,
            "budget_max": 100,
            "excluded_ingredients": ["硅油"],
            "diagnosis_notes": (hp.get("summary") or "")[:200],
        })
        state["reco_profile"] = profile
        state["reco_user_key"] = uid
        token = u["token"]

        # 2. 发起推荐（统一入口：推荐身份=登录用户，仅能读写自己的推荐记录）
        r = support.reco(api, "POST", "/recommendations", token=token, json_body={
            "user_key": state["reco_user_key"], "profile": profile,
            "options": {"limit": 3, "budget_mode": "strict", "include_trace": True},
        })
        data = r.get("data")
        rec.check("推荐接口调用成功（201 + 标准 envelope）", r["status"] == 201 and isinstance(data, dict),
                  expected="POST /api/v1/recommendations → 201", actual=f"status={r['status']} code={r.get('payload', {}).get('code') if isinstance(r.get('payload'), dict) else None} msg={str(r.get('payload', {}).get('message') if isinstance(r.get('payload'), dict) else '')[:120]}")
        if not isinstance(data, dict) or r["status"] != 201:
            rec.step("推荐结果可用于后续断言", False, expected="返回 data", actual=support.dumps(r.get("payload"), 400))
            return
        state["reco_recommendation_id"] = data.get("recommendation_id")
        state["reco_data"] = data
        recs = data.get("recommendations") or []
        trace = data.get("trace") or {}
        policy = data.get("data_policy") or {}

        # 3. 数据来源策略
        rec.check("推荐全部来自数据库已发布且审核通过的商品（非 LLM 生成）",
                  policy.get("all_results_from_product_db") is True and policy.get("approved_only") is True
                  and policy.get("llm_generated_products") is False and policy.get("dataset_version_id") == version_id,
                  expected="all_results_from_product_db=true approved_only=true llm_generated_products=false dataset_version_id=当前版本",
                  actual=f"source_table={policy.get('source_table')} dataset={policy.get('dataset_version_id')} approved_only={policy.get('approved_only')} llm={policy.get('llm_generated_products')} explanation={policy.get('explanation_source')}")
        rec.check("候选中召回池 = 数据库已发布商品总数（31）", policy.get("candidate_pool_size") == db_approved == 31,
                  expected="31", actual=f"candidate_pool_size={policy.get('candidate_pool_size')} db={db_approved}")

        # 4. 成分过滤 & 预算过滤
        hard = trace.get("hard_filter") or {}
        by_reason = hard.get("by_reason") or {}
        exclusions = hard.get("exclusions") or []
        budget_excl = [e for e in exclusions if any(r0.get("code") == "BUDGET_EXCEEDED" for r0 in (e.get("reasons") or []))]
        ing_excl = [e for e in exclusions if any(r0.get("code") == "INGREDIENT_EXCLUDED" for r0 in (e.get("reasons") or []))]
        rec.check("成分过滤生效：列出被排除成分并剔除对应商品（硅油）",
                  by_reason.get("INGREDIENT_EXCLUDED", 0) >= 1 and len(ing_excl) >= 1
                  and any("硅油" in str((t.get("raw") or t.get("label") or t)) for t in ((hard.get("effective_exclusions") or {}).get("user_terms") or [])),
                  expected="by_reason.INGREDIENT_EXCLUDED ≥1，exclusions 含 INGREDIENT_EXCLUDED 原因，user_terms 含 硅油",
                  actual=f"by_reason={by_reason} ing_excluded={len(ing_excl)} terms={support.dumps((hard.get('effective_exclusions') or {}).get('user_terms'), 220)}")
        rec.check("预算过滤生效：超过 ¥100 的商品在严格模式下全部被排除",
                  by_reason.get("BUDGET_EXCEEDED", 0) >= 1 and len(budget_excl) >= 1
                  and all(float(e.get("price_yuan") or 0) > 100 for e in budget_excl),
                  expected="by_reason.BUDGET_EXCEEDED ≥1，且每条被预算排除的商品价格 > 100",
                  actual=f"by_reason={by_reason} budget_excluded={len(budget_excl)} prices={sorted({e.get('price_yuan') for e in budget_excl})[:12]}")
        # 与数据库交叉验证：被排除商品确实属于排除原因
        ing_uids = [e.get("product_uid") for e in ing_excl]
        db_ing = db.query("""select distinct p.product_uid from reco_products p join reco_product_ingredients i on i.product_id = p.id
                             where p.dataset_version_id = %s and i.canonical_group = 'silicone' and p.price_cents <= 10000""", (version_id,)) if ing_uids else []
        db_ing_uids = sorted(x["product_uid"] for x in db_ing)
        # INGREDIENT_EXCLUDED 可能同时包含 >100 元的硅油商品；只验证被成分排除的商品确实含硅油
        ing_rows_ok = True
        for e in ing_excl:
            el = db.one("""select count(*) as n from reco_product_ingredients i join reco_products p on p.id = i.product_id
                           where p.product_uid = %s and i.canonical_group = 'silicone'""", (e.get("product_uid"),))
            if not el or el.get("n", 0) < 1:
                ing_rows_ok = False
        rec.check("被成分排除的每个商品在数据库中确实含硅油成分", ing_rows_ok and len(ing_excl) >= 1,
                  expected="每个 INGREDIENT_EXCLUDED 商品在 reco_product_ingredients 存在 canonical_group='silicone'",
                  actual=f"excluded={[(e.get('product_uid'), e.get('price_yuan')) for e in ing_excl]}")
        allowed = hard.get("allowed")
        total_approved = hard.get("total_approved")
        rec.check("allowed + excluded == total_approved 且 allowed == 通过硬过滤候选数",
                  isinstance(allowed, int) and isinstance(total_approved, int) and isinstance(hard.get("excluded"), int)
                  and allowed + hard["excluded"] == total_approved and hard["excluded"] == len(exclusions),
                  expected="allowed + excluded == total_approved == 31", actual=f"allowed={allowed} excluded={hard.get('excluded')} total={total_approved} exclusions_len={len(exclusions)}")
        # strict 模式预算约束：返回商品全部 ≤ 100
        prices = [float((x.get("product") or {}).get("price_yuan") or 0) for x in recs]
        rec.check("返回的推荐商品均满足预算上限（≤ ¥100）", all(p <= 100 for p in prices) and len(prices) == 3,
                  expected="3 个商品价格均 ≤ 100", actual=f"prices={prices}")
        # 推荐商品不得出现在任何排除名单里
        excluded_uids = {e.get("product_uid") for e in exclusions}
        rec_uids = [((x.get("product") or {}).get("product_uid")) for x in recs]
        rec.check("推荐的 3 个商品均不在硬过滤排除名单中", not (set(rec_uids) & excluded_uids),
                  expected="推荐 product_uid 与 exclusions 无交集", actual=f"rec={rec_uids} overlap={sorted(set(rec_uids) & excluded_uids)}")

        # 5. 向量召回
        recall_modes = []
        vec_ok = 0
        for x in recs:
            rc = x.get("recall") or {}
            sources = rc.get("sources") or []
            recall_modes.append({"sources": sources, "vector_rank": rc.get("vector_rank"), "rrf": rc.get("rrf_score")})
            if "vector" in sources and rc.get("vector_rank") is not None:
                vec_ok += 1
        rec.check("向量召回生效：Top3 均来自 pgvector 语义召回（recall.sources 含 vector）",
                  vec_ok == 3, expected="3/3 条召回来源含 vector 且 vector_rank 非空",
                  actual=f"details={support.dumps(recall_modes, 420)}")
        vec_meta = (trace.get("recall") or {})
        rec.check("trace.recall 记录向量召回元信息（provider/model/候选数）",
                  bool(vec_meta), expected="trace.recall 非空", actual=support.dumps(vec_meta, 420))

        # 6. 推荐排序
        scores = [float(x.get("final_score") or 0) for x in recs]
        rec.check("推荐排序：final_score 降序，rank 依次 1/2/3", scores == sorted(scores, reverse=True) and [x.get("rank") for x in recs] == [1, 2, 3],
                  expected="final_score 单调不增，rank=[1,2,3]", actual=f"scores={scores} ranks={[x.get('rank') for x in recs]}")
        scoring = trace.get("scoring") or {}
        rec.check("评分阶段对全部候选打分（candidates_scored ≥ 3）", int(scoring.get("candidates_scored") or 0) >= 3,
                  expected="candidates_scored ≥ 3", actual=f"candidates={scoring.get('candidates')} scored={scoring.get('candidates_scored')} formula={scoring.get('formula')}")
        # 通过 GET /recommendations/{id} 回读快照，确认持久化与返回一致
        snap = support.reco(api, "GET", f"/recommendations/{state['reco_recommendation_id']}", token=token)
        snap_data = snap.get("data") if isinstance(snap.get("data"), dict) else {}
        # 快照接口返回 {recommendation_id, ..., response: {recommendations: [...]}}；兼容扁平结构
        snap_body = snap_data.get("response") if isinstance(snap_data.get("response"), dict) else snap_data
        snap_recs = snap_body.get("recommendations") or []
        rec.check("推荐快照已持久化：按 ID 回读结果与生成时一致",
                  snap["status"] == 200 and len(snap_recs) == 3
                  and [((x.get("product") or {}).get("product_uid")) for x in snap_recs] == rec_uids
                  and [round(float(x.get("final_score") or 0), 6) for x in snap_recs] == [round(s, 6) for s in scores],
                  expected="GET /recommendations/{id} 200，Top3 商品与分数与生成时一致",
                  actual=f"status={snap['status']} snapshot_uids={[((x.get('product') or {}).get('product_uid')) for x in snap_recs]} generated_uids={rec_uids}")
        db_rec = db.one("select id, user_key, engine_version, dataset_version_id, index_version from reco_recommendations where id = %s", (state["reco_recommendation_id"],))
        rec.check("推荐记录落库 reco_recommendations（user_key/版本/数据集一致）",
                  bool(db_rec) and db_rec.get("user_key") == state["reco_user_key"] and db_rec.get("dataset_version_id") == version_id,
                  expected=f"reco_recommendations 行 user_key={state['reco_user_key']} dataset={version_id}", actual=support.dumps(db_rec, 300))
        hist = support.reco(api, "GET", "/recommendations", token=token, params={"user_key": state["reco_user_key"], "limit": 10})
        hist_items = (hist.get("data") or {}).get("items") if isinstance(hist.get("data"), dict) else []
        rec.check("历史推荐列表可按 user_key 查到本次推荐", hist["status"] == 200 and any(i.get("recommendation_id") == state["reco_recommendation_id"] for i in (hist_items or [])),
                  expected="GET /recommendations?user_key=... 包含 recommendation_id", actual=f"status={hist['status']} total={(hist.get('data') or {}).get('total') if isinstance(hist.get('data'), dict) else None}")

        # 7. Top3 商品与数据库/商品详情一致
        third_ok = True
        detail_notes = []
        for x in recs:
            p = x.get("product") or {}
            d = db.one("select id, product_uid, name, price_cents, review_status, is_active, dataset_version_id from reco_products where id = %s", (p.get("id"),))
            if not d or d.get("product_uid") != p.get("product_uid") or d.get("name") != p.get("name") or d.get("price_cents") != round(float(p.get("price_yuan") or 0) * 100) or d.get("review_status") != "approved" or not d.get("is_active"):
                third_ok = False
            nd = support.reco(api, "GET", f"/products/{p.get('product_uid')}")
            nd_data = nd.get("data") if isinstance(nd.get("data"), dict) else {}
            np = nd_data.get("product") or {}
            if nd["status"] != 200 or np.get("id") != p.get("id") or np.get("name") != p.get("name"):
                third_ok = False
            detail_notes.append({"uid": p.get("product_uid"), "name": p.get("name"), "price": p.get("price_yuan"), "detail_status": nd["status"]})
        rec.check("Top3 商品与数据库、商品详情接口三方一致（名称/价格/审核状态）", third_ok and len(recs) == 3,
                  expected="3 个商品均：DB 行 approved+active 且价格/名称一致，GET /products/{uid} 名称一致",
                  actual=support.dumps(detail_notes, 500))
        rec.check("Top3 数量与 data_policy.returned_count / returned_ids_verified_in_db 一致",
                  len(recs) == 3 and policy.get("returned_count") == 3 and policy.get("returned_ids_verified_in_db") is True,
                  expected="returned_count=3 returned_ids_verified_in_db=true", actual=f"recs={len(recs)} returned_count={policy.get('returned_count')} verified={policy.get('returned_ids_verified_in_db')}")

        # 8. 推荐理由展示
        reasons_ok = True
        why_sample = []
        for x in recs:
            why = x.get("why_recommended") or []
            dims = x.get("dimension_scores") or []
            top_dims = x.get("top_dimensions") or []
            matched = x.get("matched_factors")
            why_text = [w if isinstance(w, str) else str(w) for w in why]
            if len(why) < 1 or not all(t.strip() for t in why_text) or len(dims) < 3 or not isinstance(matched, list):
                reasons_ok = False
            why_sample.append({"uid": (x.get("product") or {}).get("product_uid"), "why_count": len(why), "why": why_text[:2], "top_dims": [d.get("label") or d.get("key") for d in top_dims][:3], "matched": len(matched or [])})
        rec.check("每个推荐商品都有推荐理由：why_recommended 非空 + 多维度评分 + matched_factors",
                  reasons_ok, expected="3/3：why_recommended ≥1 条非空文本，dimension_scores ≥3，matched_factors 为列表",
                  actual=support.dumps(why_sample, 620))
        rec.check("推荐理由来源为确定性模板（数据库字段 + 评分），非 LLM 生成",
                  policy.get("explanation_source") == "deterministic_template_from_db_fields_and_scores",
                  expected="explanation_source=deterministic_template_from_db_fields_and_scores", actual=f"explanation_source={policy.get('explanation_source')}")
        rec.check("推荐画像摘要回显用户约束（预算/排除成分/目标）",
                  isinstance(data.get("profile_summary"), (dict, str, list)) and bool(data.get("profile_summary")),
                  expected="profile_summary 非空", actual=support.dumps(data.get("profile_summary"), 320))
    except Exception as exc:  # noqa: BLE001
        rec.step("链路三执行未中断", False, expected="无异常", actual=repr(exc)[:500])
    finally:
        rec.end("链路三：档案→成分/预算过滤→向量召回→排序→Top3→理由")
