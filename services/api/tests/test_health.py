"""健康检查与系统元信息测试。"""
from __future__ import annotations

from conftest import unwrap


def test_health_live(client):
    resp = client.get("/health/live")
    assert resp.status_code == 200
    assert resp.json()["status"] == "ok"


def test_health_ready_checks_database_pgvector_redis(client):
    resp = client.get("/health/ready")
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["status"] == "ok"
    checks = body["checks"]
    assert checks["database"]["ok"] is True
    assert checks["pgvector"]["ok"] is True
    assert checks["pgvector"]["version"]
    assert checks["redis"]["ok"] is True
    assert checks["redis"]["message"] == "PONG"


def test_meta_config_exposes_mode_and_request_id(client):
    resp = client.get("/api/v1/meta/config")
    assert resp.status_code == 200
    assert resp.headers.get("X-Request-ID")
    data = unwrap(resp)["data"]
    assert data["mode"] == "demo"
    assert data["features"]["demo_mode"] is True
    assert data["features"]["wechat_login"] is False
    assert data["features"]["ai_analysis"] is False
    assert data["timezone"] == "Asia/Shanghai"


def test_unknown_route_returns_unified_error(client):
    resp = client.get("/api/v1/not-exist")
    assert resp.status_code == 404
    body = unwrap(resp)
    assert body["code"] == 40400
    assert body["message"] == "接口不存在"


def test_request_id_is_echoed(client):
    resp = client.get("/health/live", headers={"X-Request-ID": "pytest-trace-001"})
    assert resp.status_code == 200
    assert resp.headers["X-Request-ID"] == "pytest-trace-001"
    assert resp.headers["X-Content-Type-Options"] == "nosniff"
