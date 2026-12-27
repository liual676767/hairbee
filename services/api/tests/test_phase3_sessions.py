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

@pytest.mark.skipif(os.environ.get("HB3_SESSION_TEST") != "isolated", reason="isolated PostgreSQL required")
def test_ownership_and_withdrawal():
    from app.main import app

    root = "/api/v1/user-center"
    consent = root + "/privacy/consents/sensitive_personal_info"
    with TestClient(app) as client:
        identities = []
        try:
            for _ in range(2):
                password = "Hb3-" + secrets.token_urlsafe(16)
                response = client.post("/api/v1/auth/register", json={
                    "account": secrets.token_hex(12) + "@example.invalid",
                    "password": password, "nickname": "test", "consent_privacy": True,
                })
                assert response.status_code == 200
                token = response.json()["data"]["token"]["access_token"]
                identities.append(({"Authorization": "Bearer " + token}, password))
            a, b = (row[0] for row in identities)
            from app.user_center import advisor_history
            from app.integration.auth_bridge import resolve_foundation_user
            from fastapi import HTTPException
            # The unified auth bridge materializes uc_users upon first account request.
            assert client.get(root + "/profile", headers=a).status_code == 200
            assert client.put(consent, headers=a, json={"granted": True}).status_code == 200
            owner = str(resolve_foundation_user(a["Authorization"].split()[1])["id"])
            thread = "test_session_001"
            ax = {**a, "X-Advisor-Session": thread}
            bx = {**b, "X-Advisor-Session": thread}
            messages = [{"role": "user", "text": "fixture"}, {"role": "assistant", "text": "fixture"}]
            advisor_history.append(client.app.state.db, owner, thread, [], messages)
            chat = "/api/v1/advisor/messages"
            assert client.get(chat, headers=ax).json()["messages"] == messages
            assert client.get(chat, headers=bx).json()["messages"] == []
            assert client.get(chat, headers={**a, "X-Advisor-Session":"another_session"}).json()["messages"] == []
            assert client.get("/api/v1/advisor/sessions", headers=a).json()["items"][0]["id"] == thread
            assert client.get(root + "/privacy/export", headers=a).json()["advisor_sessions"][0]["messages"] == messages
            assert not client.delete(chat, headers=bx).json()["deleted"]
            assert client.delete(chat, headers=ax).json()["deleted"]
            assert client.get(chat, headers=ax).json()["messages"] == []
            with pytest.raises(HTTPException) as stale:
                advisor_history.append(client.app.state.db, owner, thread, messages, messages)
            assert stale.value.status_code == 409
            journal = root + "/care-journal"
            day = client.get(journal, headers=a).json()["today"]
            entry = {"day": day, "washed": False, "product": "自用", "experience": "测试", "oil": "约一天"}
            assert client.put(journal, headers=a, json=entry).status_code == 404
            for user in (a, b):
                assert client.post(root + "/checkins", headers=user, json={}).status_code == 201
            assert client.put(journal, headers=a, json={**entry, "day": "2000-01-01"}).status_code == 409
            assert client.put(journal, headers=a, json={**entry, "product": "x"*101}).status_code == 422
            assert client.put(journal, headers=a, json=entry).status_code == 200
            entry["experience"] = "修改"
            assert client.put(journal, headers=a, json=entry).status_code == 200
            assert client.get(journal, headers=b).json()["items"] == []
            assert client.delete(journal + "/" + day, headers=b).status_code == 200
            assert client.get(journal, headers=a).json()["items"] == [entry]
            assert client.get(root + "/privacy/export", headers=a).json()["care_journal"] == [entry]
            assert client.delete(journal + "/" + day, headers=a).status_code == 200
            assert client.get(journal, headers=a).json()["items"] == []
            assert client.get(root + "/checkins/today", headers=a).json()["checked_in"]
            assert client.put(consent, headers=a, json={"granted": True}).status_code == 200
            task = client.post(root + "/analyses", headers=a, json={})
            assert task.status_code == 201
            from sqlalchemy import text
            from app.integration.analysis_router import _engine

            aid = task.json()["id"]
            url = root + "/analyses/" + aid
            link = text("SELECT version_tag, submitted_payload FROM ops_analysis_questionnaire_links "
                        "WHERE analysis_id=:aid")
            with _engine().connect() as conn:
                version, initial = conn.execute(link, {"aid": aid}).one()
                assert version and initial == {}
            answers = {
                "age_range": "unknown", "hair_type": "unknown", "scalp_oiliness": "oily",
                "wash_frequency": "daily", "dandruff": "mild", "scalp_itching": "none",
                "scalp_sensitivity": "none", "hair_loss": "unsure", "hair_loss_duration": "unknown",
                "thinning_areas": ["unknown"], "chemical_treatment": ["unknown"],
                "warning_signs": ["unknown"], "sleep_hours": "unknown", "stress_level": "low",
                "diet_pattern": "unknown", "care_goals": ["oil_control"], "notes": "private",
            }
            assert client.put(url + "/questionnaire", headers=a, json=answers).status_code == 200
            with _engine().connect() as conn:
                after, data = conn.execute(link, {"aid": aid}).one()
                assert version == after and data["care_goals"] == ["oil_control"]
                assert "notes" not in data and "hair_loss" not in data
            assert client.get(url, headers=b).status_code == 404
            assert client.post(url + "/cancel", headers=b).status_code == 404
            assert client.delete(url + "/photos/unknown", headers=b).status_code == 404
            assert client.get(url, headers=a).status_code == 200
            assert client.put(consent, headers=a, json={"granted": False}).status_code == 200
            assert client.post(root + "/analyses", headers=a, json={}).status_code == 403
        finally:
            for headers, password in identities:
                result = client.post(root + "/account/delete", headers=headers,
                                     json={"password": password, "confirmation": "确认注销"})
                assert result.status_code == 200
        with _engine().connect() as conn:
            assert conn.execute(link, {"aid": aid}).first() is None
