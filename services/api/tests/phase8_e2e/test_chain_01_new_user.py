"""链路一：新用户使用 —— 进入首页 → 授权与登录 → 建立个人资料 → 保存数据库 → 个人中心同步。

说明（统一入口契约）：基础域 ``/api/v1/auth/*`` 是唯一登录入口，登录令牌同时可访问统一的
``/api/v1/user-center/*``（个人中心由桥接依赖识别外部身份，首次访问时幂等开通 uc_users）。
"""
from __future__ import annotations

from . import flows, support
from .harness import dig, unwrap


def test_chain_01_new_user(api, db, rec, state):
    rec.begin("chain-01", "链路一：新用户使用",
              "进入首页 → 授权与登录 → 建立个人资料 → 保存数据库 → 个人中心同步")
    try:
        # 1. 进入首页：网关健康 + 首页所需的元配置接口
        h1, p1, _ = api.call("GET", "/health/ready")
        h2, p2, _ = api.call("GET", "/api/v1/meta/config")
        cfg = unwrap(p2) or {}
        rec.check("进入首页：健康检查与站点配置可访问", h1 == 200 and h2 == 200 and bool(cfg.get("app_name")),
                  expected="GET /health/ready=200 且 /api/v1/meta/config 返回 app_name",
                  actual=f"ready={h1} config={h2} app={cfg.get('app_name')} version={cfg.get('version')}")

        # 2. 授权与注册（基础域 users + user_consents）
        u = flows.register_user(api, "phase8.user01", "链路一新蜜")
        uid = u.get("user_id")
        rec.check("授权勾选后注册成功并返回令牌", u["status"] == 200 and bool(u.get("token")) and bool(uid),
                  expected="POST /auth/register 200，返回 access_token 与 user.id",
                  actual=f"status={u['status']} token={'yes' if u.get('token') else 'no'} user_id={uid}",
                  evidence={"payload": u["payload"]})
        db_user = db.one("select * from users where id = %s", (uid,)) if uid else None
        rec.check("注册写入数据库 users 表（昵称/邮箱一致）",
                  bool(db_user) and db_user.get("nickname") == "链路一新蜜" and db_user.get("email") == u["account"],
                  expected="users 行存在，nickname=链路一新蜜，email=注册账号",
                  actual=f"users_row={db_user is not None} nickname={db_user.get('nickname') if db_user else None} email={db_user.get('email') if db_user else None}",
                  evidence={"db_user": db_user})
        dup = flows.register_user(api, "phase8.user01", "链路一新蜜")
        rec.check("同一账号重复注册被拒绝", dup["status"] in (400, 409, 422),
                  expected="400/409/422", actual=f"status={dup['status']} body={support.dumps(dup['payload'], 200)}")

        # 3. 登录（统一入口：基础域账号密码登录，令牌两域通用）
        li = flows.login(api, u["account"], flows.PASSWORD)
        rec.check("密码登录成功", li["status"] == 200 and bool(li.get("token")), expected="POST /auth/login 200 返回令牌",
                  actual=f"status={li['status']} token={'yes' if li.get('token') else 'no'}")
        token = li.get("token") or u["token"]
        uc_overview = support.uc(api, token, "GET", "/user-center/overview")
        rec.check("统一登录令牌可访问个人中心（同源身份）",
                  uc_overview["status"] == 200 and dig(uc_overview.get("payload"), "user", "id") == uid,
                  expected="GET /user-center/overview 200 且 user.id = 基础域用户 id",
                  actual=f"status={uc_overview['status']} user_id={dig(uc_overview.get('payload'), 'user', 'id')}")
        me_via_token = api.call("GET", "/api/v1/users/me", token=token)
        rec.check("同一令牌可访问基础域资料", me_via_token[0] == 200,
                  expected="GET /api/v1/users/me = 200", actual=f"status={me_via_token[0]}")

        # 首次进入个人中心后，uc_users 已幂等开通且昵称与基础域一致
        db_uc = db.one("select * from uc_users where id = %s", (uid,)) if uid else None
        rec.check("首次进入个人中心即幂等开通账户（uc_users 昵称与基础域一致）",
                  bool(db_uc) and db_uc.get("nickname") == "链路一新蜜",
                  expected="uc_users 行存在且 nickname=链路一新蜜",
                  actual=f"uc_users_row={db_uc is not None} nickname={db_uc.get('nickname') if db_uc else None}")

        # 4. 建立个人资料 → 保存数据库（基础域）
        prof = {"nickname": "改名后的小蜜", "gender": "female", "birth_year": 1998, "city": "杭州", "bio": "链路一联调签名"}
        st, body, _ = api.call("PUT", "/api/v1/users/me", token=token, json_body=prof)
        rec.check("PUT /users/me 保存个人资料成功", st == 200, expected="200", actual=f"status={st} body={support.dumps(body, 200)}")
        got = unwrap(api.call("GET", "/api/v1/users/me", token=token)[1]) or {}
        db_after = db.one("select * from users where id = %s", (uid,)) or {}
        db_prof = db.one("select * from user_profiles where user_id = %s", (uid,)) or {}
        rec.check("个人资料写入数据库 user_profiles（gender/birth_year/city/bio）",
                  db_prof.get("gender") == "female" and db_prof.get("birth_year") == 1998 and db_prof.get("city") == "杭州" and db_prof.get("bio") == "链路一联调签名",
                  expected="gender=female birth_year=1998 city=杭州 bio=链路一联调签名",
                  actual=f"gender={db_prof.get('gender')} birth_year={db_prof.get('birth_year')} city={db_prof.get('city')} bio={db_prof.get('bio')}")
        rec.check("users.nickname 已更新且 GET /users/me 与数据库一致",
                  db_after.get("nickname") == "改名后的小蜜" and dig(got, "user", "nickname") == "改名后的小蜜",
                  expected="DB 与接口昵称均为 改名后的小蜜",
                  actual=f"db={db_after.get('nickname')} api={dig(got, 'user', 'nickname')} profile={support.dumps(got.get('profile'), 200)}",
                  evidence={"users_me": got})

        # 5. 个人中心同步（基础域改动 → 用户中心字段与页面口径）
        uc_prof = support.uc(api, token, "GET", "/user-center/profile")
        uc_user = uc_prof["payload"].get("user", {}) if isinstance(uc_prof["payload"], dict) else {}
        rec.check("个人中心 profile 同步基础资料改动（昵称/性别/生日/签名）",
                  uc_prof["status"] == 200 and uc_user.get("nickname") == "改名后的小蜜"
                  and uc_user.get("gender") == "female" and uc_user.get("birthday") == "1998-01-01"
                  and uc_user.get("bio") == "链路一联调签名",
                  expected="昵称=改名后的小蜜，gender=female，birthday=1998-01-01，bio=链路一联调签名",
                  actual=f"status={uc_prof['status']} user={support.dumps({k: uc_user.get(k) for k in ('nickname', 'gender', 'birthday', 'bio', 'hair_type')}, 400)}")
        db_uc1 = db.one("select nickname, gender, birthday, bio from uc_users where id = %s", (uid,)) or {}
        rec.check("个人中心资料同步结果已落库 uc_users",
                  db_uc1.get("nickname") == "改名后的小蜜" and db_uc1.get("gender") == "female"
                  and str(db_uc1.get("birthday"))[:10] == "1998-01-01" and db_uc1.get("bio") == "链路一联调签名",
                  expected="uc_users.nickname=改名后的小蜜 gender=female birthday=1998-01-01 bio=链路一联调签名",
                  actual=f"row={support.dumps({k: str(v) for k, v in db_uc1.items()}, 300)}")
        ov = support.uc(api, token, "GET", "/user-center/overview")
        rec.check("个人中心 overview 用户资料同步基础资料改动",
                  ov["status"] == 200 and ov["payload"].get("user", {}).get("nickname") == "改名后的小蜜",
                  expected="overview.user.nickname=改名后的小蜜", actual=f"status={ov['status']} nickname={ov['payload'].get('user', {}).get('nickname') if isinstance(ov['payload'], dict) else None}")

        # 6. 反向：个人中心修改资料 → 基础域同步
        patch = support.uc(api, token, "PATCH", "/user-center/profile", {"nickname": "中心侧改名", "hair_type": "fine", "bio": "中心侧签名"})
        rec.check("用户中心 PATCH /profile 修改成功", patch["status"] == 200 and patch["payload"].get("user", {}).get("nickname") == "中心侧改名",
                  expected="200 且返回更新后资料", actual=f"status={patch['status']} user={support.dumps(patch['payload'].get('user'), 260)}")
        uc_me = support.uc(api, token, "GET", "/user-center/profile")
        rec.check("用户中心修改后的资料在用户中心内回读一致",
                  (uc_me["payload"].get("user") or {}).get("nickname") == "中心侧改名" and (uc_me["payload"].get("user") or {}).get("hair_type") == "fine",
                  expected="回读 nickname=中心侧改名 hair_type=fine", actual=support.dumps(uc_me["payload"].get("user"), 260))
        base_me = unwrap(api.call("GET", "/api/v1/users/me", token=token)[1]) or {}
        rec.check("个人中心修改资料反向同步到基础域",
                  dig(base_me, "user", "nickname") == "中心侧改名" and dig(base_me, "profile", "bio") == "中心侧签名",
                  expected="GET /users/me 返回 nickname=中心侧改名，profile.bio=中心侧签名",
                  actual=f"nickname={dig(base_me, 'user', 'nickname')} bio={dig(base_me, 'profile', 'bio')}")
        db_base = db.one("select u.nickname, p.bio, p.gender, p.birth_year from users u left join user_profiles p on p.user_id = u.id where u.id = %s", (uid,)) or {}
        rec.check("反向同步已落库基础域 users.nickname / user_profiles.bio",
                  db_base.get("nickname") == "中心侧改名" and db_base.get("bio") == "中心侧签名",
                  expected="users.nickname=中心侧改名 user_profiles.bio=中心侧签名",
                  actual=f"row={support.dumps(db_base, 200)}")
        db_uc2 = db.one("select nickname, hair_type, bio from uc_users where id = %s", (uid,)) or {}
        rec.check("用户中心资料变更已落库 uc_users", db_uc2.get("nickname") == "中心侧改名" and db_uc2.get("bio") == "中心侧签名" and db_uc2.get("hair_type") == "fine",
                  expected="uc_users.nickname=中心侧改名 bio=中心侧签名 hair_type=fine", actual=support.dumps(db_uc2, 200))

        # 7. 个人中心初始权益与同意记录
        ov2 = support.uc(api, token, "GET", "/user-center/overview")
        stats = ov2["payload"].get("stats", {}) if isinstance(ov2["payload"], dict) else {}
        acct = db.one("select * from uc_point_accounts where user_id = %s", (uid,)) or {}
        ledger = db.query("select * from uc_point_ledger where user_id = %s order by created_at", (uid,))
        welcome = [x for x in ledger if x.get("entry_type") == "welcome"]
        rec.check("新用户欢迎蜜豆到账（API=DB=100）",
                  stats.get("points_balance") == 100 and acct.get("balance") == 100 and any(w.get("amount") == 100 for w in welcome),
                  expected="overview.stats.points_balance=100，uc_point_accounts.balance=100，流水含 welcome +100",
                  actual=f"api_balance={stats.get('points_balance')} db_balance={acct.get('balance')} welcome_entries={[w.get('amount') for w in welcome]}")
        notif = db.query("select title, category from uc_notifications where user_id = %s", (uid,))
        rec.check("新用户欢迎通知已入库", len(notif) >= 1, expected="uc_notifications 至少 1 条欢迎通知", actual=f"count={len(notif)} titles={[n.get('title') for n in notif]}")
        cons = support.uc(api, token, "GET", "/user-center/privacy/consents")
        items = cons["payload"].get("items", []) if isinstance(cons["payload"], dict) else []
        cmap = {i.get("type"): i for i in items if isinstance(i, dict)}
        db_cons = db.query("select consent_type, version, granted from uc_privacy_consents where user_id = %s", (uid,))
        rec.check("用户中心同意记录：privacy_policy / terms_of_service 已授权",
                  cmap.get("privacy_policy", {}).get("granted") is True and cmap.get("terms_of_service", {}).get("granted") is True
                  and any(c["consent_type"] == "privacy_policy" and c["granted"] for c in db_cons),
                  expected="privacy_policy 与 terms_of_service granted=true，并写入 uc_privacy_consents",
                  actual=f"api={[(i.get('type'), i.get('granted')) for i in items]} db={[(c['consent_type'], c['granted']) for c in db_cons]}")
        fcons = db.query("select consent_type, version, granted from user_consents where user_id = %s", (uid,))
        fmap = {c["consent_type"]: c for c in fcons}
        rec.check("基础域同意记录随注册写入 user_consents",
                  fmap.get("privacy_policy", {}).get("granted") is True and fmap.get("terms_of_service", {}).get("granted") is True,
                  expected="user_consents 含 privacy_policy / terms_of_service granted=true",
                  actual=f"types={sorted(fmap)} granted={ {k: v.get('granted') for k, v in fmap.items()} }")

        state["user01"] = {"user_id": uid, "token": token, "account": u["account"], "nickname": "中心侧改名"}
    except Exception as exc:  # noqa: BLE001
        rec.step("链路一执行未中断", False, expected="无异常", actual=repr(exc)[:500])
    finally:
        rec.end("链路一：首页/注册/登录/资料落库/个人中心双向同步/初始权益全部走通")
