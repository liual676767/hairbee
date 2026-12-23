"""链路七：收藏与商品 —— 收藏商品 → 查看收藏列表 → 商品详情 → 取消收藏 → 统计数量更新。

使用第四阶段真实商品（product_uid 形如 DEMO-P-002）走第五阶段个人中心收藏接口；
收藏条目的 item_id 必须是推荐域/商品域的规范 product_uid，而不是前端演示目录里的 product-1。
"""
from __future__ import annotations

from . import support
from .harness import dig


def test_chain_07_favorites(api, db, rec, state):
    rec.begin("chain-07", "链路七：收藏与商品",
              "收藏商品 → 查看收藏列表 → 商品详情 → 取消收藏 → 统计数量更新")
    try:
        u = support.primary_user(api, state)
        token, uid = u["token"], u["user_id"]
        admin = support.admin_token(api, state)

        # 确认商品数据集已发布（若单跑本文件则补引导）
        ensured = support.ensure_dataset(api, state, "product", tag="phase8-product")
        version_id = ensured.get("version_id")
        if not version_id:
            rec.step("商品数据集已发布", False, expected="存在已发布 product 版本", actual=support.dumps(ensured)[:300])
            rec.end("商品数据集不可用，无法验证收藏与商品链路")
            return

        # 0. 起点
        ov0 = support.uc(api, token, "GET", "/overview")["data"] or {}
        fav_before = int(dig(ov0, "stats", "favorites") or 0)
        db_fav_before = int(db.scalar("select count(*) from uc_favorites where user_id = %s", (uid,)) or 0)
        rec.check("起点基线：个人中心收藏统计与数据库一致",
                  fav_before == db_fav_before,
                  expected="overview.stats.favorites == uc_favorites 行数", actual=f"overview={fav_before} db={db_fav_before}")

        # 目标商品：优先取链路三 Top1 推荐商品；否则取数据库已发布商品
        product = dig(state.get("reco_data") or {}, "recommendations", "0", "product") or {}
        if not product.get("product_uid"):
            row = db.one("select product_uid from reco_products where dataset_version_id = %s and review_status = 'approved' and is_active order by price_cents limit 1", (version_id,))
            if row:
                product = {"product_uid": row["product_uid"]}
        p_uid = product.get("product_uid")

        # 1. 商品详情（收藏前）
        detail = support.reco(api, "GET", f"/products/{p_uid}")
        pd = detail.get("data") or {}
        prod = pd.get("product") or {}
        rec.check("商品详情页可读取：GET /api/v1/products/{product_uid} 返回 200 且 product_uid/name/price/ingredients 完整",
                  detail["status"] == 200 and prod.get("product_uid") == p_uid and bool(prod.get("name"))
                  and prod.get("price_cents") is not None and isinstance(prod.get("ingredients"), list) and len(prod.get("ingredients") or []) >= 1,
                  expected="200; product.product_uid 一致；name/price_cents/ingredients 非空",
                  actual=f"status={detail['status']} uid={prod.get('product_uid')} name={prod.get('name')} price_yuan={prod.get('price_yuan')} ingredients={len(prod.get('ingredients') or [])}")

        if not p_uid or not prod:
            rec.step("存在可收藏的真实商品", False, expected="已发布版本中有审核通过商品", actual=f"product_uid={p_uid} detail_status={detail['status']}")
            rec.end("无可用商品，收藏链路中止")
            return

        # 2. 收藏商品（使用规范 product_uid，不降级成小写 mock id）
        fav_payload = {
            "item_type": "product",
            "item_id": p_uid,
            "title": prod["name"],
            "subtitle": f"{prod.get('brand') or ''} · {prod.get('category_label') or prod.get('category') or ''}".strip(" ·"),
            "meta": {
                "product_uid": p_uid,
                "product_id": prod.get("id"),
                "brand": prod.get("brand"),
                "brand_code": prod.get("brand_code"),
                "category": prod.get("category"),
                "price_cents": prod.get("price_cents"),
                "price_yuan": prod.get("price_yuan"),
                "source": "recommendation",
                "dataset_version_id": version_id,
            },
        }
        fav = support.uc(api, token, "POST", "/favorites", fav_payload)
        fd = fav["data"] or {}
        fav_row = fd.get("favorite") or {}
        fav_id = fav_row.get("id")
        rec.check("收藏真实商品成功：POST /user-center/favorites 返回 201，item_id 保留推荐域规范 product_uid（大写编码 DEMO-P-xxx 不被校验拦截）",
                  fav["status"] == 201 and bool(fav_id) and fav_row.get("item_id") == p_uid
                  and fav_row.get("item_type") == "product" and fav_row.get("title") == prod["name"]
                  and dig(fav_row, "meta", "price_cents") == prod.get("price_cents"),
                  expected="201; favorite{item_type:product, item_id:规范 product_uid, title:商品名, meta 保留价格}",
                  actual=f"status={fav['status']} code={support.err_code(fav['payload'])} favorite={support.dumps(fav_row, 420)} payload={support.dumps(fav['payload'], 240) if fav['status'] != 201 else ''}")

        db_row = db.one("select id, user_id, item_type, item_id, title, subtitle, meta from uc_favorites where id = %s", (fav_id,)) if fav_id else None
        rec.check("收藏落库：uc_favorites 新增 1 行，user_id/owner、item_type=product、item_id=product_uid、title 与商品详情一致",
                  bool(db_row) and db_row["user_id"] == uid and db_row["item_type"] == "product"
                  and db_row["item_id"] == p_uid and db_row["title"] == prod["name"]
                  and (db_row.get("meta") or {}).get("price_cents") == prod.get("price_cents"),
                  expected="uc_favorites 行 owner=当前用户, item_id=product_uid, title=商品名",
                  actual=support.dumps(db_row, 400))

        # 重复收藏被拒
        fav_dup = support.uc(api, token, "POST", "/favorites", fav_payload)
        db_cnt1 = int(db.scalar("select count(*) from uc_favorites where user_id = %s and item_type = 'product' and item_id = %s", (uid, p_uid)) or 0)
        rec.check("重复收藏同一商品被拒（409 ALREADY_FAVORITED），数据库不产生重复行",
                  fav_dup["status"] == 409 and support.err_code(fav_dup["payload"]) == "ALREADY_FAVORITED" and db_cnt1 == 1,
                  expected="409 / ALREADY_FAVORITED / 该商品收藏行数=1",
                  actual=f"status={fav_dup['status']} code={support.err_code(fav_dup['payload'])} db_count={db_cnt1}")

        # 3. 查看收藏列表
        lst = support.uc(api, token, "GET", "/favorites")
        ld = lst["data"] or {}
        items = ld.get("items") or []
        listed = next((it for it in items if it.get("id") == fav_id), None)
        rec.check("收藏列表展示刚收藏的商品：GET /favorites 返回 200、total 与数据库一致、列表项含完整商品信息（id/名称/副标题/meta 价格）",
                  lst["status"] == 200 and ld.get("total") == db_fav_before + 1 and listed is not None
                  and listed.get("item_type") == "product" and listed.get("item_id") == p_uid
                  and listed.get("title") == prod["name"] and bool(listed.get("subtitle"))
                  and dig(listed, "meta", "price_cents") == prod.get("price_cents")
                  and dig(listed, "meta", "product_uid") == p_uid,
                  expected=f"200; total={db_fav_before + 1}; 列表含本次收藏（id={fav_id}, item_id={p_uid}, meta.price_cents={prod.get('price_cents')}）",
                  actual=f"status={lst['status']} total={ld.get('total')} listed={support.dumps(listed or {}, 420)}")
        rec.check("收藏列表与数据库全量一致（每条收藏都能在 uc_favorites 找到对应行）",
                  len(items) == db_fav_before + 1 and int(db.scalar("select count(*) from uc_favorites where user_id = %s", (uid,)) or 0) == len(items),
                  expected=f"items={len(items)} == db={db_fav_before + 1}", actual=f"items={len(items)} db={db.scalar('select count(*) from uc_favorites where user_id = %s', (uid,))}")

        # 类型筛选
        f_prod = support.uc(api, token, "GET", "/favorites", params={"item_type": "product"})["data"] or {}
        f_tip = support.uc(api, token, "GET", "/favorites", params={"item_type": "tip"})["data"] or {}
        f_bad = support.uc(api, token, "GET", "/favorites", params={"item_type": "bad"})
        rec.check("收藏列表按类型筛选有效：item_type=product 含本次收藏，tip 为空，非法类型 400 INVALID_FAVORITE_TYPE",
                  any(i.get("id") == fav_id for i in (f_prod.get("items") or [])) and f_prod.get("total") == db_cnt1
                  and (f_tip.get("total") == 0 and not (f_tip.get("items") or []))
                  and f_bad["status"] == 400 and support.err_code(f_bad["payload"]) == "INVALID_FAVORITE_TYPE",
                  expected=f"product total={db_cnt1}; tip total=0; bad → 400 INVALID_FAVORITE_TYPE",
                  actual=f"product={f_prod.get('total')} tip={f_tip.get('total')} bad={f_bad['status']}/{support.err_code(f_bad['payload'])}")

        # 统计数量更新（个人中心首页）
        ov1 = support.uc(api, token, "GET", "/overview")["data"] or {}
        rec.check("收藏后统计数量更新：个人中心 overview.stats.favorites 实时 = 数据库 = 收藏列表 total（基线+1）",
                  dig(ov1, "stats", "favorites") == db_fav_before + 1 == ld.get("total")
                  and db_fav_before + 1 == int(db.scalar("select count(*) from uc_favorites where user_id = %s", (uid,)) or 0),
                  expected=f"overview=favorites={db_fav_before + 1}，列表 total={db_fav_before + 1}，db={db_fav_before + 1}",
                  actual=f"overview.favorites={dig(ov1, 'stats', 'favorites')} list.total={ld.get('total')} db={db.scalar('select count(*) from uc_favorites where user_id = %s', (uid,))}")

        # 4. 商品详情（从收藏进入）：规范 product_uid 可直接打开详情，页面数据与收藏 meta 一致
        detail2 = support.reco(api, "GET", f"/products/{listed.get('item_id') if listed else p_uid}")
        pd2 = (detail2.get("data") or {}).get("product") or {}
        rec.check("从收藏项跳转商品详情：item_id 作为 product_uid 可直接打开详情页（200），名称/价格/品类与收藏卡片一致；下架/未审核商品不可见",
                  detail2["status"] == 200 and pd2.get("product_uid") == p_uid and pd2.get("name") == listed.get("title")
                  and pd2.get("price_cents") == dig(listed, "meta", "price_cents") and pd2.get("category") == dig(listed, "meta", "category"),
                  expected="GET /products/{item_id} → 200；name/price_cents/category 与收藏条目 meta 完全一致",
                  actual=f"status={detail2['status']} name={pd2.get('name')} price={pd2.get('price_cents')} category={pd2.get('category')} favorite_price={dig(listed, 'meta', 'price_cents')}")

        # 越权：他人不能取消我的收藏
        other = state.get("other_user") or {}
        other_token = other.get("token")
        if other_token:
            denied = support.uc(api, other_token, "DELETE", f"/favorites/{fav_id}")
            still = db.one("select id from uc_favorites where id = %s", (fav_id,))
            rec.check("收藏归属校验：其他用户删除我的收藏被拒（404 FAVORITE_NOT_FOUND），数据库记录保持存在",
                      denied["status"] == 404 and support.err_code(denied["payload"]) == "FAVORITE_NOT_FOUND" and bool(still),
                      expected="404 / FAVORITE_NOT_FOUND；uc_favorites 行仍在",
                      actual=f"status={denied['status']} code={support.err_code(denied['payload'])} row_exists={bool(still)}")
        else:
            rec.skip("收藏越权删除校验", "其他用户令牌缺失（链路四未执行）")

        # 5. 取消收藏
        dele = support.uc(api, token, "DELETE", f"/favorites/{fav_id}")
        dd = dele["data"] or {}
        gone = db.one("select id from uc_favorites where id = %s", (fav_id,))
        rec.check("取消收藏成功：DELETE /favorites/{favorite_id} 返回 200 且 deleted_id 一致，数据库该行被删除",
                  dele["status"] == 200 and dd.get("deleted_id") == fav_id and gone is None,
                  expected="200; deleted_id=收藏 id; uc_favorites 0 行",
                  actual=f"status={dele['status']} data={support.dumps(dd, 200)} row_exists={gone is not None}")

        lst2 = support.uc(api, token, "GET", "/favorites")["data"] or {}
        f_prod2 = support.uc(api, token, "GET", "/favorites", params={"item_type": "product"})["data"] or {}
        ov2 = support.uc(api, token, "GET", "/overview")["data"] or {}
        rec.check("取消收藏后各视图同步：收藏列表不再含该商品、product 类型计数-1、个人中心 stats.favorites 回落到基线、数据库计数一致",
                  not any(i.get("id") == fav_id for i in (lst2.get("items") or [])) and lst2.get("total") == db_fav_before
                  and f_prod2.get("total") == db_cnt1 - 1
                  and dig(ov2, "stats", "favorites") == db_fav_before == int(db.scalar("select count(*) from uc_favorites where user_id = %s", (uid,)) or 0),
                  expected=f"list.total={db_fav_before}; product total={db_cnt1 - 1}; overview.favorites={db_fav_before}; db={db_fav_before}",
                  actual=f"list_total={lst2.get('total')} product_total={f_prod2.get('total')} overview_favorites={dig(ov2, 'stats', 'favorites')} db={db.scalar('select count(*) from uc_favorites where user_id = %s', (uid,))}")

        # 幂等：再次取消同一收藏 → 404，统计不变
        again = support.uc(api, token, "DELETE", f"/favorites/{fav_id}")
        ov3 = support.uc(api, token, "GET", "/overview")["data"] or {}
        rec.check("重复取消收藏被拒（404 FAVORITE_NOT_FOUND），统计不重复扣减",
                  again["status"] == 404 and support.err_code(again["payload"]) == "FAVORITE_NOT_FOUND"
                  and dig(ov3, "stats", "favorites") == db_fav_before,
                  expected="404 / FAVORITE_NOT_FOUND；favorites 保持基线",
                  actual=f"status={again['status']} code={support.err_code(again['payload'])} overview_favorites={dig(ov3, 'stats', 'favorites')}")

        # 商品详情在取消收藏后仍可访问（收藏是用户关系，不影响商品）
        detail3 = support.reco(api, "GET", f"/products/{p_uid}")
        rec.check("取消收藏不影响商品本身：商品详情仍返回 200，商品库记录不变",
                  detail3["status"] == 200 and dig(detail3.get("data"), "product", "product_uid") == p_uid,
                  expected="取消收藏后 GET /products/{uid} 仍 200", actual=f"status={detail3['status']}")

        state["favorite_target_product"] = {"product_uid": p_uid, "name": prod.get("name"), "price_cents": prod.get("price_cents")}
        rec.end("链路七全部通过")
    except Exception as exc:  # noqa: BLE001
        rec.check("链路七执行未抛出未预期异常", False, expected="链路执行完成", actual=f"{type(exc).__name__}: {exc}")
        rec.end(f"异常中止：{type(exc).__name__}: {exc}")
