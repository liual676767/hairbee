"""Round 2 后续修复：报告删除与诚实性标注的验收测试。

覆盖
----
1. ``DELETE /api/v1/user-center/reports/{id}``：删除后列表不再包含该报告，其余保留；
2. 删除他人报告返回 404（不泄露存在性）；
3. 删除不存在 id 返回 404；
4. 报告详情带 ``projection.is_model_output == false`` 与 ``notice``（诚实性约束，
   见 INTERFACE_FREEZE §2.5：不得把确定性投影当作模型结论对外表述）；
5. 报告列表每项带 ``is_model_output == false``；
6. 未登录删除返回 401。
"""

from __future__ import annotations

from conftest import auth_header


def _write_report(client, token: str, title: str = "回归报告") -> str:
    """通过隐私中心之外的公开路径无法直接造 uc_reports，因此直接写库。

    个人中心的报告由 AI 分析链路投影产生；这里用种子/直接插入等价的最短路径，
    避免本用例依赖视觉模型或 stub（无密钥环境也能跑）。
    """
    from app.user_center.db import UCDatabase
    from app.user_center.models import UCReport, UCUser
    from datetime import date

    import os
    from sqlalchemy import select
    from sqlalchemy.orm import Session

    database = UCDatabase(os.getenv("UC_DATABASE_URL", "").strip() or _sync_url())
    with database.session() as session:
        access = token["access_token"] if isinstance(token, dict) else token
        # 通过 /auth/me 拿到本人 user_id 更稳妥，避免解码 JWT
        me = client.get("/api/v1/auth/me", headers=auth_header(token))
        assert me.status_code == 200, me.text
        me_body = me.json()
        user_id = (me_body.get("user") or me_body.get("data") or {}).get("id")
        assert user_id, me.text
        row = UCReport(
            user_id=user_id,
            title=title,
            source="seed_manual",
            source_ref=None,
            report_date=date.today(),
            overall_score=70,
            metrics={
                "moisture": 70,
                "elasticity": 68,
                "density": 72,
                "scalp_health": 66,
                "shine": 71,
                "frizz_control": 69,
            },
            summary="测试用报告",
            recommendations=[],
        )
        session.add(row)
        session.commit()
        return row.id


def _sync_url() -> str:
    from conftest import to_sync_url  # type: ignore[attr-defined]
    import os

    raw = os.getenv("RECO_TEST_DATABASE_URL") or os.getenv("TEST_DATABASE_URL") or ""
    return to_sync_url(raw) if raw else raw


def test_delete_own_report_removes_it(client, register_user):
    _user, token = register_user()
    report_id = _write_report(client, token, "待删除报告")
    headers = auth_header(token)

    before = client.get("/api/v1/user-center/reports", headers=headers)
    assert before.status_code == 200, before.text
    ids_before = [item["id"] for item in before.json()["items"]]
    assert report_id in ids_before

    deleted = client.delete(f"/api/v1/user-center/reports/{report_id}", headers=headers)
    assert deleted.status_code == 200, deleted.text
    body = deleted.json()
    assert body["deleted"]["id"] == report_id

    after = client.get("/api/v1/user-center/reports", headers=headers)
    assert after.status_code == 200
    ids_after = [item["id"] for item in after.json()["items"]]
    assert report_id not in ids_after

    detail = client.get(f"/api/v1/user-center/reports/{report_id}", headers=headers)
    assert detail.status_code == 404, detail.text


def test_delete_other_users_report_is_not_found(client, register_user):
    # register_user 夹具每次测试只给一个固定账号，这里直接用 HTTP 注册第二个账号。
    import uuid

    from conftest import TEST_ACCOUNT_PASSWORD

    _owner, owner_token = register_user()
    report_id = _write_report(client, owner_token, "他人报告")

    other = client.post(
        "/api/v1/auth/register",
        json={
            "account": f"138{uuid.uuid4().int % 100000000:08d}",
            "password": TEST_ACCOUNT_PASSWORD,
            "nickname": "他用户",
            "consent_privacy": True,
        },
    )
    assert other.status_code == 200, other.text
    other_token = other.json()["data"]["token"]

    resp = client.delete(f"/api/v1/user-center/reports/{report_id}", headers=auth_header(other_token))
    assert resp.status_code == 404, resp.text

    # 原属主仍可正常读取，确认未被误删
    still = client.get(f"/api/v1/user-center/reports/{report_id}", headers=auth_header(owner_token))
    assert still.status_code == 200, still.text


def test_delete_unknown_report_is_not_found(client, register_user):
    _user, token = register_user()
    resp = client.delete("/api/v1/user-center/reports/does-not-exist", headers=auth_header(token))
    assert resp.status_code == 404, resp.text


def test_delete_report_requires_auth(client):
    resp = client.delete("/api/v1/user-center/reports/whatever")
    assert resp.status_code == 401, resp.text


def test_report_detail_marks_non_model_output(client, register_user):
    _user, token = register_user()
    report_id = _write_report(client, token, "标注检查")
    resp = client.get(f"/api/v1/user-center/reports/{report_id}", headers=auth_header(token))
    assert resp.status_code == 200, resp.text
    report = resp.json()["report"]
    assert report["is_model_output"] is False
    projection = report["projection"]
    assert projection["is_model_output"] is False
    assert projection["notice"], "必须给出面向用户的说明文案"


def test_report_list_items_mark_non_model_output(client, register_user):
    _user, token = register_user()
    _write_report(client, token, "列表标注")
    resp = client.get("/api/v1/user-center/reports", headers=auth_header(token))
    assert resp.status_code == 200
    items = resp.json()["items"]
    assert items, "应至少有一条报告"
    for item in items:
        assert item["is_model_output"] is False
