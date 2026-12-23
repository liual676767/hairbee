"""限流与安全工具单元测试。"""
from __future__ import annotations

from conftest import unwrap

from app.core.logging import mask_account, mask_text, mask_email, mask_phone


def test_login_rate_limit_returns_429(client):
    # conftest 中 RATE_LIMIT_LOGIN_PER_MINUTE=6
    for _ in range(6):
        resp = client.post("/api/v1/auth/login", json={"account": "13800138000", "password": "WrongPass123"})
        assert resp.status_code == 401
    blocked = client.post("/api/v1/auth/login", json={"account": "13800138000", "password": "WrongPass123"})
    assert blocked.status_code == 429
    body = unwrap(blocked)
    assert body["code"] == 42900
    assert blocked.headers.get("Retry-After")


def test_masking_helpers():
    assert mask_phone("13800138000") == "138****8000"
    assert mask_email("tester@example.com") == "t***@example.com"
    assert mask_account("13800138000") == "138****8000"
    text = mask_text("Authorization: Bearer abcdef.123.xyz phone 13800138000 mail a@b.com")
    assert "13800138000" not in text
    assert "Bearer abcdef.123.xyz" not in text
    assert "a@b.com" not in text
