"""Phase 3 user-center routes use the existing isolated SQLite fixtures."""
from datetime import timedelta
import secrets

from sqlalchemy import select

from app.user_center import care_service
from app.user_center.models import UCPointLedger
from app.user_center.schemas import CheckinCreateIn, PlanCreateIn
from tests.test_user_center import TODAY, ctx, make_user

ROOT = "/api/v1/user-center"


def test_owner_only_edit_export_and_pause(ctx, monkeypatch):
    monkeypatch.setattr("app.core.config.settings.RATE_LIMIT_ENABLED", False)
    client = ctx.client
    a, account = make_user(client, "honey_alpha")
    b, _ = make_user(client, "honey_beta")
    created = client.post(ROOT + "/plans", headers=a, json={"title": "自选计划", "goal": "oil_control"})
    plan_id = created.json()["plan"]["id"]
    path = ROOT + "/plans/" + plan_id
    assert client.patch(path, headers=b, json={"status": "paused"}).status_code == 404
    assert client.patch(path, headers=a, json={"status": "paused"}).json()["plan"]["status"] == "paused"
    assert client.get(ROOT + "/plans", headers=a).json()["active_plan"] is None
    assert client.patch(path, headers=a, json={"status": "active"}).json()["plan"]["completed_days"] == 0
    data = client.post(ROOT + "/checkins", headers=a, json={"note": "洗发"}).json()
    path = ROOT + "/checkins/" + data["checkin"]["id"]
    note = secrets.token_hex(20)
    assert client.patch(path, headers=b, json={"note": "越权"}).status_code == 404
    assert client.patch(path, headers=a, json={"note": note, "points_awarded": 999}).status_code == 422
    assert client.patch(path, headers=a, json={"note": note}).json()["checkin"]["note"] == note
    assert client.post(ROOT + "/checkins", headers=a, json={"note": note}).status_code == 409
    with ctx.db.session() as session:
        ledger = list(session.scalars(select(UCPointLedger).where(UCPointLedger.user_id == account["user"]["id"])))
        assert len(ledger) == 2  # registration + exactly one daily award
    assert client.get(ROOT + "/privacy/export").status_code == 401
    export = client.get(ROOT + "/privacy/export", headers=a)
    assert export.status_code == 200
    assert "no-store" in export.headers["cache-control"]
    assert "password" not in export.text and "token" not in export.text
    assert export.json()["checkins"][0]["note"] == note
    assert export.json()["plans"][0]["id"] == plan_id
    assert not export.json()["has_more"]
    assert note not in client.get(ROOT + "/privacy/export", headers=b).text
    assert client.get(ROOT + "/privacy/export?page=2", headers=a).json()["checkins"] == []


def test_missing_days_do_not_count_as_completed(ctx):
    _, data = make_user(ctx.client, "honey_delta")
    uid = data["user"]["id"]
    with ctx.db.session() as session:
        care_service.create_plan(session, uid, PlanCreateIn(title="自评", goal="repair_damage"), TODAY - timedelta(days=20))
        row = care_service.create_checkin(session, uid, CheckinCreateIn(note="仅最后一天"), TODAY)
        assert row["plan"]["completed_days"] == 1
        result = care_service.list_plans(session, uid, TODAY + timedelta(days=1))
        assert result["history"][0]["status"] == "ended"
        assert result["history"][0]["completed_days"] == 1


def test_daily_tasks_replaced_isolated_and_erased(ctx, monkeypatch):
    client = ctx.client
    a, _ = make_user(client, "honey_a1")
    b, _ = make_user(client, "honey_b1")
    path = ROOT + "/checkins/tasks"
    assert client.get(path).status_code == 401
    assert client.get(path, headers=a).json() == {"done": []}
    for _ in range(2):
        assert client.put(path, headers=a, json={"done": ["wash", "wash"]}).json() == {"done": ["wash"]}
    assert client.put(path, headers=a, json={"done": [" "]}).status_code == 422
    assert client.get(path, headers=b).json() == {"done": []}
    assert client.get(path, headers=a).json() == {"done": ["wash"]}
    assert not client.get(ROOT + "/checkins/today", headers=a).json()["checked_in"]
    with monkeypatch.context() as patch:
        patch.setattr(care_service, "local_today", lambda: TODAY + timedelta(days=1))
        assert client.get(path, headers=a).json() == {"done": []}
    assert client.post(ROOT + "/privacy/data-deletion", headers=a, json={"scopes": ["checkins"]}).status_code == 200
    assert client.get(path, headers=a).json() == {"done": []}
