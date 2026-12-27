"""Explicit opt-in, no truncation. Run only on an isolated PostgreSQL database."""
import os
import secrets

import pytest
from fastapi.testclient import TestClient


@pytest.mark.skipif(os.environ.get("HB3_SESSION_TEST") != "isolated", reason="isolated PostgreSQL required")
def test_unified_account_sessions_and_care():
    from app.main import app

    root = "/api/v1/user-center"
    auth = "/api/v1/auth"
    account = secrets.token_hex(12) + "@example.invalid"
    password = "Hb3-" + secrets.token_urlsafe(16)
    credentials = {"account": account, "password": password}

    def headers(pair):
        return {"Authorization": "Bearer " + pair["access_token"]}

    def token(response):
        assert response.status_code == 200, response.status_code
        return response.json()["data"]["token"]

    with TestClient(app) as client:
        first = token(client.post(auth + "/register", json={**credentials, "nickname": "test", "consent_privacy": True}))
        a = headers(first)
        assert client.patch(root + "/profile", headers=a, json={"nickname": "同步"}).status_code == 200
        assert client.post(root + "/plans", headers=a, json={"title": "洗发", "goal": "oil_control"}).status_code == 201
        assert client.put(root + "/checkins/tasks", headers=a, json={"done": ["wash"]}).status_code == 200
        assert client.post(root + "/checkins", headers=a, json={"note": "自评"}).status_code == 201
        assert client.post(root + "/checkins", headers=a, json={"note": "自评"}).status_code == 409
        second = token(client.post(auth + "/login", json=credentials))
        b = headers(second)
        assert client.get(root + "/profile", headers=b).json()["user"]["nickname"] == "同步"
        assert client.get(root + "/checkins/tasks", headers=b).json()["done"] == ["wash"]
        assert client.get(root + "/checkins/today", headers=b).json()["checked_in"]
        assert client.get(root + "/privacy/export", headers=b).json()["daily_tasks"][0]["done"] == ["wash"]
        refresh = {"refresh_token": first["refresh_token"]}
        third = token(client.post(auth + "/refresh", json=refresh))
        assert client.post(auth + "/refresh", json=refresh).status_code == 401
        for path in (root + "/profile", "/api/v1/users/me"):
            assert client.get(path, headers=a).status_code == 401
            assert client.get(path, headers=headers(third)).status_code == 200
        assert client.post(auth + "/logout", headers=headers(third), json={}).status_code == 200
        assert client.get(root + "/profile", headers=headers(third)).status_code == 401
        assert client.get(root + "/profile", headers=b).status_code == 200
        deleted = client.post(root + "/account/delete", headers=b, json={"password": password, "confirmation": "确认注销"})
        assert deleted.status_code == 200, deleted.status_code
        assert client.get(root + "/profile", headers=b).status_code == 401
        assert client.post(auth + "/login", json=credentials).status_code == 401
