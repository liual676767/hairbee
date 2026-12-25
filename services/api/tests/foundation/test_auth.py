"""认证、令牌轮换、演示模式隔离与账号注销测试。"""
from __future__ import annotations

import secrets

from conftest import DEMO_USER_PASSWORD, auth_header, unwrap

USER = {
    "account": "13800138000",
    "password": "Hb-" + secrets.token_urlsafe(12),
    "nickname": "测试用户",
    "consent_privacy": True,
}


def register(client, **overrides):
    payload = {**USER, **overrides}
    return client.post("/api/v1/auth/register", json=payload)


def test_register_login_refresh_logout_flow(client):
    resp = register(client)
    assert resp.status_code == 200, resp.text
    data = unwrap(resp)["data"]
    assert data["user"]["user_no"].startswith("HX")
    assert data["user"]["is_demo"] is False
    assert data["token"]["access_token"]
    assert data["token"]["refresh_token"]

    # 重复注册
    dup = register(client)
    assert dup.status_code == 409
    assert unwrap(dup)["code"] == 40900

    # 错误密码
    bad = client.post("/api/v1/auth/login", json={"account": USER["account"], "password": "Wrong-" + secrets.token_hex(3)})
    assert bad.status_code == 401
    assert unwrap(bad)["code"] == 40100

    # 正确登录
    login = client.post("/api/v1/auth/login", json={"account": USER["account"], "password": USER["password"]})
    assert login.status_code == 200
    token = unwrap(login)["data"]["token"]

    me = client.get("/api/v1/users/me", headers=auth_header(token["access_token"]))
    assert me.status_code == 200
    assert unwrap(me)["data"]["user"]["nickname"] == "测试用户"

    # 刷新令牌并轮换
    refreshed = client.post("/api/v1/auth/refresh", json={"refresh_token": token["refresh_token"]})
    assert refreshed.status_code == 200, refreshed.text
    new_token = unwrap(refreshed)["data"]["token"]
    assert new_token["refresh_token"] != token["refresh_token"]

    # 旧 refresh 立即失效
    reuse = client.post("/api/v1/auth/refresh", json={"refresh_token": token["refresh_token"]})
    assert reuse.status_code == 401
    assert unwrap(reuse)["code"] == 40102

    # 登出后 refresh 失效
    logout = client.post(
        "/api/v1/auth/logout",
        json={"refresh_token": new_token["refresh_token"]},
        headers=auth_header(new_token["access_token"]),
    )
    assert logout.status_code == 200
    assert unwrap(logout)["data"]["revoked"] == 1
    after = client.post("/api/v1/auth/refresh", json={"refresh_token": new_token["refresh_token"]})
    assert after.status_code == 401


def test_register_validation(client):
    weak = register(client, password="12345678")
    assert weak.status_code == 422
    assert unwrap(weak)["code"] == 42200

    no_consent = register(client, consent_privacy=False)
    assert no_consent.status_code == 422

    bad_account = register(client, account="not-an-account")
    assert bad_account.status_code == 422


def test_email_registration_and_case_insensitive_login(client):
    resp = register(client, account="Tester@Example.com")
    assert resp.status_code == 200
    assert unwrap(resp)["data"]["user"]["email"] == "tester@example.com"
    login = client.post("/api/v1/auth/login", json={"account": "TESTER@example.com", "password": USER["password"]})
    assert login.status_code == 200


def test_demo_login_is_isolated_and_overview_requires_demo_account(client):
    resp = client.post("/api/v1/auth/demo")
    assert resp.status_code == 200, resp.text
    data = unwrap(resp)["data"]
    assert data["is_demo"] is True
    assert data["user"]["is_demo"] is True
    token = data["token"]["access_token"]

    overview = client.get("/api/v1/demo/overview", headers=auth_header(token))
    assert overview.status_code == 200, overview.text
    ov = unwrap(overview)["data"]
    assert ov["is_demo"] is True
    assert ov["data_label"] == "演示数据"
    assert len(ov["recommendations"]) == 3
    assert all(item["demo"] for item in ov["recommendations"])

    # 演示账号不能走正式登录入口：用真实的演示口令，必须被 403 拦下（而不是 401 密码错误）
    demo_login = client.post(
        "/api/v1/auth/login", json={"account": "demo@hairbee.local", "password": DEMO_USER_PASSWORD}
    )
    assert demo_login.status_code == 403

    # 正式注册用户不能读取演示快照
    reg = register(client)
    formal_token = unwrap(reg)["data"]["token"]["access_token"]
    forbidden = client.get("/api/v1/demo/overview", headers=auth_header(formal_token))
    assert forbidden.status_code == 403
    assert unwrap(forbidden)["code"] == 40310


def test_demo_account_cannot_delete(client):
    token = unwrap(client.post("/api/v1/auth/demo"))["data"]["token"]["access_token"]
    resp = client.request(
        "DELETE",
        "/api/v1/users/me",
        json={"confirm_text": "确认注销", "password": "Hb-" + secrets.token_urlsafe(12)},
        headers=auth_header(token),
    )
    assert resp.status_code == 403


def test_wechat_login_not_configured_returns_503(client):
    resp = client.post("/api/v1/auth/wechat", json={"code": "any-code"})
    assert resp.status_code == 503
    body = unwrap(resp)
    assert body["code"] == 50310
    assert "WECHAT_APP_ID" in body["message"]


def test_delete_account_anonymizes_and_invalidates_tokens(client):
    reg = register(client)
    token = unwrap(reg)["data"]["token"]
    headers = auth_header(token["access_token"])

    wrong = client.request(
        "DELETE",
        "/api/v1/users/me",
        json={"confirm_text": "确认注销", "password": "WrongPass123"},
        headers=headers,
    )
    assert wrong.status_code == 401

    bad_confirm = client.request(
        "DELETE",
        "/api/v1/users/me",
        json={"confirm_text": "注销", "password": USER["password"]},
        headers=headers,
    )
    assert bad_confirm.status_code == 422

    ok_resp = client.request(
        "DELETE",
        "/api/v1/users/me",
        json={"confirm_text": "确认注销", "password": USER["password"], "reason": "pytest"},
        headers=headers,
    )
    assert ok_resp.status_code == 200, ok_resp.text
    assert unwrap(ok_resp)["data"]["action"] == "relogin"

    # 注销后访问令牌与刷新令牌均失效，原账号无法再次登录
    assert client.get("/api/v1/users/me", headers=headers).status_code == 403
    assert client.post("/api/v1/auth/refresh", json={"refresh_token": token["refresh_token"]}).status_code == 401
    relogin = client.post("/api/v1/auth/login", json={"account": USER["account"], "password": USER["password"]})
    assert relogin.status_code == 401
