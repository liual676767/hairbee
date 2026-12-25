"""链路八：后台运营 —— 后台新增商品 → 商品审核 → 商品入库 → 推荐系统召回 → 用户端展示。

走第七阶段 OPC 运营后台的 `/api/v1/ops/products`（管理员 JWT）对第四阶段推荐商品库
`reco_products` 做一次真实的新增（pending 待审核）→ 审核通过（approved）→ 用户端
`/api/v1/products` 列表/详情可见 → `/api/v1/recommendations` 混合召回命中新商品 → 最后下架
（is_active=false），保证整套用例可重复运行。
"""
from __future__ import annotations

import uuid

from . import support
from .harness import dig


def _ops(api, token, method, path, body=None, params=None):
    status, payload, _ = api.call(method, "/api/v1/ops" + path, token=token, json_body=body, params=params)
    return {"status": status, "payload": payload}


def _ops_code(payload):
    if isinstance(payload, dict):
        detail = payload.get("detail")
        if isinstance(detail, dict):
            return detail.get("code")
        if "code" in payload:
            return payload.get("code")
    return None


def _recall_profile():
    """可控画像：无警告信号、无特殊人群、预算 100 元 strict、目标控油+蓬松。"""
    return {
        "age_range": "25_34",
        "gender": "female",
        "hair_type": "straight_fine",
        "scalp_oiliness": "oily",
        "dandruff": "none",
        "scalp_itching": "none",
        "scalp_sensitivity": "none",
        "hair_loss": "none",
        "chemical_treatment": [],
        "fragrance_preference": "fragrance_free",
        "special_conditions": [],
        "warning_signs": [],
        "care_goals": ["oil_control", "volume"],
        "budget_min": 0,
        "budget_max": 100,
        "excluded_ingredients": [],
        "preferred_ingredients": [],
        "excluded_brands": [],
        "excluded_categories": [],
        "notes": "控油 蓬松 油性头皮 洗发水",
    }


def _run_reco(api, profile, token, limit=3):
    # 统一入口：推荐身份来自登录用户（user_key 由服务端强制为登录用户 id）
    r = support.reco(api, "POST", "/recommendations", token=token, json_body={
        "profile": profile,
        "options": {"limit": limit, "budget_mode": "strict", "include_trace": True},
    })
    data = r.get("data") if isinstance(r.get("data"), dict) else {}
    cands = dig(data, "trace", "scoring", "candidates") or []
    return r, data, cands


def test_chain_08_admin_product_pipeline(api, db, rec, state):
    rec.begin("chain-08", "链路八：后台运营",
              "后台新增商品 → 商品审核 → 商品入库 → 推荐系统召回 → 用户端展示")
    suffix = uuid.uuid4().hex[:8]
    tag = f"P8{suffix}"
    name = f"蜜测 联调控油蓬松洗发水 {tag}"
    brand = "蜜测实验室（联调演示品牌）"
    brand_code = f"MICE{tag.upper()}"
    product_row_id = None
    archived = False
    try:
        support.primary_user(api, state)
        admin_t = support.admin_token(api, state)
        ensured = support.ensure_dataset(api, state, "product", tag="phase8-product")
        version_id = ensured.get("version_id")
        rec.check("准备：当前已发布商品版本可用（链路三联调版本复用）", bool(version_id) and bool(admin_t),
                  expected="存在已发布 product 版本且管理员可登录", actual=f"version_id={version_id} admin_token={'yes' if admin_t else 'no'}")
        if not version_id or not admin_t:
            rec.end("缺少已发布商品版本或管理员令牌，链路八中止")
            return

        # 0. 后台可读运营目录（商品管理模块 + 审核状态字段）
        cat = _ops(api, admin_t, "GET", "/catalog")
        cp = cat["payload"] if isinstance(cat["payload"], dict) else {}
        resources = cp.get("resources") or {}
        prod_cfg = resources.get("products") or {}
        field_keys = {f.get("key") for f in prod_cfg.get("fields") or [] if isinstance(f, dict)}
        rec.check("后台运营目录可读：GET /api/v1/ops/catalog 返回 200，含「商品管理(products)」模块及 review_status/is_active/price_cents 等审核与商品字段",
                  cat["status"] == 200 and prod_cfg.get("label") == "商品管理"
                  and {"name", "brand", "category", "price_cents", "review_status", "is_active"}.issubset(field_keys),
                  expected="200; resources.products{label:商品管理, fields 含 name/brand/category/price_cents/review_status/is_active}",
                  actual=f"status={cat['status']} label={prod_cfg.get('label')} fields={len(field_keys)} editable={prod_cfg.get('readonly') is False}")

        db_approved_before = int(db.scalar(
            "select count(*) from reco_products where dataset_version_id = %s and review_status = 'approved' and is_active", (version_id,)) or 0)
        idx_before = int(db.scalar("select index_version from reco_index_meta where dataset_type = 'product'") or 0)

        # 1. 后台新增商品（提交待审核 pending）
        payload = {
            "name": name,
            "brand": brand,
            "brand_code": brand_code,
            "category": "shampoo",
            "price_cents": 6900,
            "net_content_ml": 400,
            "target_hair_types": ["straight_fine", "straight_medium", "wavy"],
            "target_scalp_types": ["oily", "very_oily"],
            "efficacy_tags": ["oil_control", "volume", "gentle_cleanse"],
            "free_from": ["silicone", "paraben", "fragrance"],
            "fragrance_level": "none",
            "ph_value": 5.5,
            "irritation_risk": "low",
            "cautions_tags": [],
            "claim_type": "ordinary",
            "claim_text": "控油蓬松，温和清洁油性头皮（联调演示商品，非真实销售商品）",
            "registration_no": f"粤G妆网备字2026{tag}",
            "registration_status": "filed",
            "age_min": 16,
            "usage": "湿发后取适量揉搓起泡，按摩头皮 1-2 分钟后清水冲净；联调演示用法。",
            "cautions": "仅供外部使用，避免接触眼睛；联调演示商品，不用于真实销售。",
            "description": f"联调专用演示商品：控油蓬松洗发水，针对油性头皮与细软发质，含控油与蓬松功效标签，{tag}。",
            "review_status": "pending",
            "is_active": True,
        }
        created = _ops(api, admin_t, "POST", "/products", body=payload)
        cbody = created["payload"] if isinstance(created["payload"], dict) else {}
        product_row_id = cbody.get("id")
        p_uid = cbody.get("product_uid")
        sync1 = cbody.get("sync") or {}
        rec.check("后台新增商品成功：POST /api/v1/ops/products 返回 201，生成 product_uid 与主键，review_status=pending 进入待审核队列",
                  created["status"] == 201 and bool(product_row_id) and isinstance(p_uid, str) and p_uid.startswith("ops-")
                  and cbody.get("name") == name and cbody.get("review_status") == "pending"
                  and cbody.get("dataset_version_id") == version_id,
                  # 说明：ops 响应由 _project_row 按目录白名单投影（不序列化原始行），
                  # products 目录未声明 created_at，故不对该字段断言。
                  expected="201; id/product_uid 非空(product_uid 以 ops- 开头); review_status=pending; dataset_version_id=当前版本",
                  actual=f"status={created['status']} code={_ops_code(created['payload'])} message={str(cbody.get('detail') or cbody.get('message') or '')[:200]} row_id={product_row_id} uid={p_uid} name={cbody.get('name')} review_status={cbody.get('review_status')} version={cbody.get('dataset_version_id')} expect_version={version_id}")

        if created["status"] != 201 or not product_row_id:
            support.dumps(created["payload"], 600)
            rec.end(f"后台新增商品失败（HTTP {created['status']} / {_ops_code(created['payload'])}），后续链路中止")
            return

        db_new = db.one("select id, product_uid, name, brand_code, price_cents, review_status, is_active, is_demo, data_source, dataset_version_id, search_text, (search_vector is not null) as has_search_vector from reco_products where id = %s", (product_row_id,))
        rec.check("商品提交落库：reco_products 新增 1 行（pending），data_source=admin、is_demo=false、dataset_version_id=当前版本，search_text 含控油关键词且 search_vector 已生成",
                  bool(db_new) and db_new["review_status"] == "pending" and db_new["is_active"] is True
                  and db_new["is_demo"] is False and db_new["data_source"] == "admin"
                  and int(db_new["dataset_version_id"]) == int(version_id)
                  and "控油" in (db_new.get("search_text") or "") and db_new.get("has_search_vector") is True,
                  expected="reco_products 行: pending/active/admin/非demo/当前版本/含控油/search_vector 非空",
                  actual=support.dumps({k: str(v)[:80] for k, v in (db_new or {}).items() if k != 'search_text'}, 420))
        rec.check("新增即触发入库索引刷新：ops create 返回的 sync 为 ready、index_version 递增 +1、已审核数量仍为基线（pending 不入索引）",
                  sync1.get("status") == "ready" and sync1.get("dataset_version_id") == version_id
                  and int(sync1.get("index_version") or 0) == idx_before + 1
                  and int(dig(sync1, "detail", "products_approved") or -1) == db_approved_before,
                  expected=f"sync.status=ready; index_version={idx_before + 1}; detail.products_approved={db_approved_before}",
                  actual=f"sync.status={sync1.get('status')} index_version={sync1.get('index_version')} detail.products_approved={dig(sync1, 'detail', 'products_approved')} msg={support.dumps(sync1, 260)[:260] if not sync1 else ''}")
        audit_rows = int(db.scalar("select count(*) from audit_logs where resource = 'products' and resource_id = %s and action = 'ops.products.create'", (str(product_row_id),)) or 0)
        rec.check("后台操作留痕：audit_logs 新增 ops.products.create 审计记录（resource=products）", audit_rows >= 1,
                  expected="audit_logs ≥1 条 ops.products.create", actual=f"audit_rows={audit_rows}")

        # 2. 待审核期间：用户端不可见、推荐不召回
        kw = tag
        pub_pending = support.reco(api, "GET", "/products", params={"keyword": kw, "page": 1, "page_size": 20})
        pdata = pub_pending.get("data") or {}
        detail_pending = support.reco(api, "GET", f"/products/{p_uid}")
        rec.check("审核前用户端不可见：GET /api/v1/products?keyword=… 返回 total=0；GET /api/v1/products/{product_uid} 返回 404 RECO_PRODUCT_NOT_FOUND",
                  pub_pending["status"] == 200 and pdata.get("total") == 0 and not (pdata.get("items") or [])
                  and detail_pending["status"] == 404,
                  expected="列表 total=0；详情 404",
                  actual=f"list_status={pub_pending['status']} total={pdata.get('total')} detail_status={detail_pending['status']} detail_code={support.err_code(detail_pending['payload'])}")

        profile = _recall_profile()
        primary = support.primary_user(api, state)
        user_key = primary["user_id"]
        user_token = primary["token"]
        r_pending, d_pending, cands_pending = _run_reco(api, profile, user_token)
        pending_uids = [c.get("product_uid") for c in cands_pending]
        rec.check("审核前推荐不召回：pending 商品不在 POST /api/v1/recommendations 的召回评分候选中，候选池仍=已审核商品数（不含待审核）",
                  r_pending["status"] == 201 and p_uid not in pending_uids
                  and dig(d_pending, "data_policy", "candidate_pool_size") == db_approved_before
                  and dig(d_pending, "data_policy", "approved_only") is True,
                  expected=f"201; candidate_pool_size={db_approved_before}; 不含 {p_uid}",
                  actual=f"status={r_pending['status']} pool={dig(d_pending, 'data_policy', 'candidate_pool_size')} in_candidates={p_uid in pending_uids} allowed={dig(d_pending, 'data_policy', 'allowed_after_hard_filter')}")

        # 3. 后台审核通过
        upd = _ops(api, admin_t, "PUT", f"/products/{product_row_id}", body={"review_status": "approved"})
        ubody = upd["payload"] if isinstance(upd["payload"], dict) else {}
        sync2 = ubody.get("sync") or {}
        rec.check("后台审核通过：PUT /api/v1/ops/products/{id} {review_status:approved} 返回 200，商品状态变为 approved，sync 索引刷新且已审核数量 +1",
                  upd["status"] == 200 and ubody.get("review_status") == "approved"
                  and sync2.get("status") == "ready" and int(sync2.get("index_version") or 0) == idx_before + 2
                  and int(dig(sync2, "detail", "products_approved") or -1) == db_approved_before + 1,
                  expected=f"200; review_status=approved; index_version={idx_before + 2}; detail.products_approved={db_approved_before + 1}",
                  actual=f"status={upd['status']} code={_ops_code(upd['payload'])} review_status={ubody.get('review_status')} index_version={sync2.get('index_version')} approved={dig(sync2, 'detail', 'products_approved')}")
        db_after = db.one("select review_status, is_active, updated_at from reco_products where id = %s", (product_row_id,))
        rec.check("审核结果落库：reco_products.review_status='approved'、is_active=true，updated_at 非空",
                  bool(db_after) and db_after["review_status"] == "approved" and db_after["is_active"] is True and db_after["updated_at"] is not None,
                  expected="db review_status=approved, is_active=true", actual=support.dumps(db_after, 200))
        upd_audit = int(db.scalar("select count(*) from audit_logs where resource = 'products' and resource_id = %s and action = 'ops.products.update'", (str(product_row_id),)) or 0)
        rec.check("审核动作留痕：audit_logs 新增 ops.products.update 审计记录", upd_audit >= 1,
                  expected="audit_logs ≥1 条 ops.products.update", actual=f"update_audit_rows={upd_audit}")

        # 4. 商品入库 → 用户端展示
        db_idx = int(db.scalar("select index_version from reco_index_meta where dataset_type = 'product'") or -1)
        db_cnt = int(db.scalar("select count(*) from reco_products where dataset_version_id = %s and review_status = 'approved' and is_active", (version_id,)) or 0)
        rec.check("商品入库状态一致：数据库已审核在架商品数 = 基线+1，reco_index_meta.index_version 与接口 sync 返回一致（+2）",
                  db_cnt == db_approved_before + 1 and db_idx == idx_before + 2,
                  expected=f"db approved={db_approved_before + 1}; index_version={idx_before + 2}",
                  actual=f"db_approved={db_cnt} index_version={db_idx}")

        prod_detail = support.reco(api, "GET", f"/products/{p_uid}")
        pd = prod_detail.get("data") or {}
        pv = pd.get("product") or {}
        rec.check("审核后用户端商品详情可见：GET /api/v1/products/{product_uid} 返回 200，名称/品牌/价格/功效/适用头皮与后台录入一致，is_demo=false",
                  prod_detail["status"] == 200 and pv.get("product_uid") == p_uid and pv.get("name") == name
                  and pv.get("brand") == brand and pv.get("price_cents") == 6900 and pv.get("price_yuan") == 69.0
                  and pv.get("category") == "shampoo" and "oil_control" in (pv.get("efficacy_tags") or [])
                  and "oily" in (pv.get("target_scalp_types") or []) and pv.get("is_demo") is False
                  and int(pv.get("age_min") or 0) == 16 and pv.get("net_content_ml") == 400,
                  expected="200; product{product_uid,name,brand,price_cents:6900,category:shampoo,effects含oil_control,target_scalp_types含oily,is_demo:false}",
                  actual=f"status={prod_detail['status']} uid={pv.get('product_uid')} name={pv.get('name')} price={pv.get('price_cents')} category={pv.get('category')} is_demo={pv.get('is_demo')} msg={support.err_code(prod_detail['payload'])}")

        pub_after = support.reco(api, "GET", "/products", params={"keyword": kw, "page": 1, "page_size": 20})
        ad = pub_after.get("data") or {}
        aitems = ad.get("items") or []
        rec.check("审核后用户端商品列表可见：GET /api/v1/products?keyword=… 返回 total=1，条目 product_uid/名称/价格/品牌与后台录入一致，且 dataset.is_demo_dataset=false",
                  pub_after["status"] == 200 and ad.get("total") == 1 and len(aitems) == 1
                  and aitems[0].get("product_uid") == p_uid and aitems[0].get("name") == name
                  and aitems[0].get("price_cents") == 6900 and aitems[0].get("brand") == brand
                  and dig(ad, "dataset", "is_demo_dataset") is False,
                  expected="200; total=1; items[0]=新增商品; dataset.is_demo_dataset=false",
                  actual=f"status={pub_after['status']} total={ad.get('total')} first={support.dumps(aitems[0] if aitems else {}, 300)} is_demo_dataset={dig(ad, 'dataset', 'is_demo_dataset')}")

        pub_filter = support.reco(api, "GET", "/products", params={"category": "shampoo", "brand_code": brand_code, "efficacy": "oil_control", "max_price": 100})
        fd = pub_filter.get("data") or {}
        rec.check("审核后用户端筛选可见：按 category=shampoo & brand_code & efficacy=oil_control & max_price=100 组合筛选返回该商品",
                  pub_filter["status"] == 200 and fd.get("total") == 1 and dig(fd, "items", "0", "product_uid") == p_uid,
                  expected="筛选 total=1 且命中新增商品", actual=f"status={pub_filter['status']} total={fd.get('total')} item_uid={dig(fd, 'items', '0', 'product_uid')}")

        # 5. 推荐系统召回命中新商品
        r_after, d_after, cands_after = _run_reco(api, profile, user_token)
        hit = next((c for c in cands_after if c.get("product_uid") == p_uid), None)
        hit_recall = (hit or {}).get("recall") or {}
        rec_sources = hit_recall.get("sources") or []
        rec.check("审核后推荐系统召回新商品：POST /api/v1/recommendations 返回 201，trace.scoring.candidates 含新 product_uid，其 recall 记录显示命中来源（lexical 词法召回），候选池=基线+1",
                  r_after["status"] == 201 and hit is not None
                  and "lexical" in rec_sources and hit_recall.get("lexical_rank") is not None
                  and dig(d_after, "data_policy", "candidate_pool_size") == db_approved_before + 1
                  and hit.get("name") == name,
                  expected=f"201; candidates 含 {p_uid}(name={name})；recall.sources 含 lexical 且 lexical_rank 非空；candidate_pool_size={db_approved_before + 1}",
                  actual=f"status={r_after['status']} pool={dig(d_after, 'data_policy', 'candidate_pool_size')} candidates_scored={len(cands_after)} hit={'yes' if hit else 'no'}"
                  + (f" sources={rec_sources} lexical_rank={hit_recall.get('lexical_rank')} final_score={hit.get('final_score')} rank_before={hit.get('rank_before_diversity')}" if hit else f" candidate_uids={[c.get('product_uid') for c in cands_after][:8]} notices={dig(d_after, 'trace', 'notices')} excluded_hit={[e for e in (dig(d_after, 'trace', 'hard_filter', 'exclusions') or []) if e.get('product_uid') == p_uid][:1]}"))
        returned_uids = [dig(it, "product", "product_uid") for it in (d_after.get("recommendations") or [])]
        if hit is not None and p_uid not in returned_uids:
            rec.step("补充观察：新商品已进入召回评分候选，但未进入 Top3 展示（Top3=" + ",".join(str(x) for x in returned_uids) + "，属排序结果而非链路故障）", True,
                     expected="召回命中即可；Top3 受评分与多样性约束",
                     actual=f"hit_final_score={hit.get('final_score')} rank_before={hit.get('rank_before_diversity')}")
        elif hit is not None:
            rec.step("补充观察：新商品进入召回评分候选并进入 Top3", True, expected="—", actual=f"top3={returned_uids}")

        # 6. 下架（清理 + 验证下架后用户端不可见）。审核状态枚举为 pending/approved/rejected/needs_changes，
        #    没有 archived；下架通过 is_active=false 完成，review_status 保持 approved。
        arch = _ops(api, admin_t, "PUT", f"/products/{product_row_id}", body={"is_active": False})
        abody = arch["payload"] if isinstance(arch["payload"], dict) else {}
        archived = arch["status"] == 200 and abody.get("review_status") == "approved" and abody.get("is_active") is False
        d_gone = support.reco(api, "GET", f"/products/{p_uid}")
        l_gone = support.reco(api, "GET", "/products", params={"keyword": kw})
        db_cnt_final = int(db.scalar("select count(*) from reco_products where dataset_version_id = %s and review_status = 'approved' and is_active", (version_id,)) or 0)
        rec.check("下架后用户端同步不可见：PUT is_active=false 成功（review_status 保持 approved），列表 total=0、详情 404，数据库已审核在架商品数回到基线",
                  archived and l_gone["status"] == 200 and (l_gone.get("data") or {}).get("total") == 0
                  and d_gone["status"] == 404 and db_cnt_final == db_approved_before,
                  expected=f"is_active=false ok; list total=0; detail 404; db approved&active={db_approved_before}",
                  actual=f"put_status={arch['status']} review_status={abody.get('review_status')} is_active={abody.get('is_active')} list_total={(l_gone.get('data') or {}).get('total')} detail_status={d_gone['status']} db_approved={db_cnt_final}")

        rec.end("链路八走通：新增(pending) → 审核(approved) → 入库索引刷新 → 用户端列表/详情可见 → 推荐召回命中 → 下架（is_active=false）")
    except Exception as exc:  # noqa: BLE001
        rec.check("链路八执行未抛出未预期异常", False, expected="链路执行完成", actual=f"{type(exc).__name__}: {exc}")
        rec.end(f"异常中止：{type(exc).__name__}: {exc}")
    finally:
        if product_row_id and not archived:
            try:
                _ops(api, support.admin_token(api, state), "PUT", f"/products/{product_row_id}", body={"is_active": False})
            except Exception:  # noqa: BLE001
                pass
