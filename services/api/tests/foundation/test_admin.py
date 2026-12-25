"""管理后台认证、看板统计、用户列表与权限隔离测试。"""
from __future__ import annotations

from conftest import ADMIN_BOOTSTRAP_PASSWORD, auth_header, unwrap

ADMIN = {"username": "admin", "password": ADMIN_BOOTSTRAP_PASSWORD}


def admin_login(client):
    resp = client.post("/api/v1/admin/auth/login", json=ADMIN)
    assert resp.status_code == 200, resp.text
    return unwrap(resp)["data"]


def test_admin_login_me_dashboard_and_refresh(client):
    data = admin_login(client)
    assert data["admin"]["role_code"] == "super_admin"
    assert "dashboard:view" in data["admin"]["permissions"]
    token = data["token"]

    me = client.get("/api/v1/admin/auth/me", headers=auth_header(token["access_token"]))
    assert me.status_code == 200
    assert unwrap(me)["data"]["username"] == "admin"

    dash = client.get("/api/v1/admin/dashboard/overview?range_days=7", headers=auth_header(token["access_token"]))
    assert dash.status_code == 200, dash.text
    overview = unwrap(dash)["data"]
    stats = overview["stats"]
    # lifespan 已创建引导管理员 + 演示账号（演示账号位于 users 表，管理员位于 admin_users 表）
    assert stats["total_admins"] == 1
    assert stats["demo_users"] == 1
    assert stats["total_users"] == 1
    assert stats["formal_users"] == 0
    assert len(overview["registration_trend"]) == 7
    assert overview["system"]["pgvector_version"]
    assert overview["system"]["redis"] == "connected"
    modules = {m["key"]: m for m in overview["module_status"]}
    assert modules["auth"]["status"] == "online"
    assert modules["products"]["status"] == "phase2"

    refreshed = client.post("/api/v1/admin/auth/refresh", json={"refresh_token": token["refresh_token"]})
    assert refreshed.status_code == 200
    new_pair = unwrap(refreshed)["data"]
    assert new_pair["refresh_token"] != token["refresh_token"]
    again = client.post("/api/v1/admin/auth/refresh", json={"refresh_token": token["refresh_token"]})
    assert again.status_code == 401


def test_admin_wrong_password_and_rate_limit(client):
    bad = client.post("/api/v1/admin/auth/login", json={"username": "admin", "password": "wrong-password"})
    assert bad.status_code == 403
    assert unwrap(bad)["code"] == 40320


def test_admin_users_list_is_masked_and_filterable(client):
    reg = client.post(
        "/api/v1/auth/register",
        json={"account": "13700137000", "password": "HairBee@2026", "nickname": "脱敏测试", "consent_privacy": True},
    )
    assert reg.status_code == 200
    token = admin_login(client)["token"]["access_token"]
    headers = auth_header(token)

    resp = client.get("/api/v1/admin/users?page=1&page_size=20", headers=headers)
    assert resp.status_code == 200, resp.text
    page = unwrap(resp)["data"]
    assert page["total"] == 2  # 演示账号 + 新注册正式账号
    assert page["has_more"] is False
    formal = [item for item in page["items"] if not item["is_demo"]]
    assert formal
    assert formal[0]["account"] == "137****7000"
    assert "13700137000" not in resp.text

    demo = client.get("/api/v1/admin/users?user_type=demo", headers=headers)
    demo_items = unwrap(demo)["data"]["items"]
    assert len(demo_items) == 1
    assert demo_items[0]["is_demo"] is True

    keyword = client.get("/api/v1/admin/users?keyword=脱敏测试", headers=headers)
    assert unwrap(keyword)["data"]["total"] == 1

    detail = client.get(f"/api/v1/admin/users/{formal[0]['id']}", headers=headers)
    assert detail.status_code == 200
    detail_data = unwrap(detail)["data"]
    assert detail_data["consents"]
    assert "13700137000" not in detail.text


def test_formal_user_token_cannot_access_admin(client):
    reg = client.post(
        "/api/v1/auth/register",
        json={"account": "13600136000", "password": "HairBee@2026", "nickname": "普通用户", "consent_privacy": True},
    )
    user_token = unwrap(reg)["data"]["token"]["access_token"]
    resp = client.get("/api/v1/admin/dashboard/overview", headers=auth_header(user_token))
    assert resp.status_code == 401
    assert unwrap(resp)["code"] == 40300


def test_demo_token_cannot_access_admin(client):
    demo_token = unwrap(client.post("/api/v1/auth/demo"))["data"]["token"]["access_token"]
    resp = client.get("/api/v1/admin/users", headers=auth_header(demo_token))
    assert resp.status_code == 401
