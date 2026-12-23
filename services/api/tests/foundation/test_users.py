"""用户资料、偏好、授权接口测试。"""
from __future__ import annotations

from conftest import auth_header, unwrap


def make_user(client, account="13900139000", nickname="小蜜用户"):
    resp = client.post(
        "/api/v1/auth/register",
        json={"account": account, "password": "HairBee@2026", "nickname": nickname, "consent_privacy": True},
    )
    assert resp.status_code == 200, resp.text
    return unwrap(resp)["data"]["token"]["access_token"]


def test_me_requires_token(client):
    resp = client.get("/api/v1/users/me")
    assert resp.status_code == 401
    assert unwrap(resp)["code"] == 40100

    bad = client.get("/api/v1/users/me", headers=auth_header("not-a-jwt"))
    assert bad.status_code == 401
    assert unwrap(bad)["code"] == 40102


def test_update_profile_and_read_back(client):
    token = make_user(client)
    headers = auth_header(token)
    me = unwrap(client.get("/api/v1/users/me", headers=headers))["data"]
    assert me["user"]["nickname"] == "小蜜用户"
    assert me["profile"]["city"] is None

    patch = client.patch(
        "/api/v1/users/me",
        json={"nickname": "发质探索者", "city": "宁夏中卫", "gender": "female", "birth_year": 2000, "bio": "关注温和洗护"},
        headers=headers,
    )
    assert patch.status_code == 200, patch.text
    data = unwrap(patch)["data"]
    assert data["user"]["nickname"] == "发质探索者"
    assert data["profile"]["city"] == "宁夏中卫"
    assert data["profile"]["bio"] == "关注温和洗护"

    # PUT 别名（兼容微信小程序不支持 PATCH）
    put_resp = client.put("/api/v1/users/me", json={"city": "宁夏银川"}, headers=headers)
    assert put_resp.status_code == 200, put_resp.text
    assert unwrap(put_resp)["data"]["profile"]["city"] == "宁夏银川"

    empty = client.patch("/api/v1/users/me", json={}, headers=headers)
    assert empty.status_code == 422


def test_preferences_get_put_and_validation(client):
    token = make_user(client, account="13900139001")
    headers = auth_header(token)

    initial = unwrap(client.get("/api/v1/users/me/preferences", headers=headers))["data"]
    assert initial["excluded_ingredients"] == []
    assert initial["fragrance_free"] is False

    put = client.put(
        "/api/v1/users/me/preferences",
        json={
            "fragrance_preference": "清淡花香",
            "fragrance_free": True,
            "excluded_ingredients": ["水杨酸", " 水杨酸 ", "香精"],
            "excluded_brands": ["演示品牌 A"],
            "budget_min": 5000,
            "budget_max": 15000,
            "other_needs": "希望泡沫细腻",
        },
        headers=headers,
    )
    assert put.status_code == 200, put.text
    prefs = unwrap(put)["data"]
    assert prefs["fragrance_free"] is True
    assert prefs["excluded_ingredients"] == ["水杨酸", "香精"]
    assert prefs["budget_min"] == 5000 and prefs["budget_max"] == 15000

    bad = client.put(
        "/api/v1/users/me/preferences", json={"budget_min": 20000, "budget_max": 10000}, headers=headers
    )
    assert bad.status_code == 422

    # 持久化验证
    again = unwrap(client.get("/api/v1/users/me/preferences", headers=headers))["data"]
    assert again["fragrance_preference"] == "清淡花香"
    assert again["other_needs"] == "希望泡沫细腻"


def test_consents_grant_and_revoke(client):
    token = make_user(client, account="13900139002")
    headers = auth_header(token)

    initial = unwrap(client.get("/api/v1/users/me/consents", headers=headers))["data"]
    types = {c["consent_type"] for c in initial}
    assert {"privacy_policy", "terms_of_service"} <= types

    grant = client.post(
        "/api/v1/users/me/consents",
        json={"consent_type": "photo_processing", "version": "1.0", "granted": True},
        headers=headers,
    )
    assert grant.status_code == 200
    assert unwrap(grant)["data"]["granted"] is True

    revoke = client.post(
        "/api/v1/users/me/consents",
        json={"consent_type": "photo_processing", "version": "1.0", "granted": False},
        headers=headers,
    )
    assert revoke.status_code == 200
    data = unwrap(revoke)["data"]
    assert data["granted"] is False
    assert data["revoked_at"] is not None

    invalid = client.post(
        "/api/v1/users/me/consents", json={"consent_type": "unknown_type", "granted": True}, headers=headers
    )
    assert invalid.status_code == 422
