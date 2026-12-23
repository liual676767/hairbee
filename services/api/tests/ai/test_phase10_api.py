"""第十阶段 API 测试：模型版本管理 / 商品反馈 / 评测 / 训练样本治理。"""
from __future__ import annotations

from fastapi.testclient import TestClient

from app.main import create_app

ADMIN = {"X-Admin-Token": "phase10-admin-token"}


def _client(configured_settings, stub) -> TestClient:
    settings = configured_settings.model_copy(update={"admin_token": "phase10-admin-token"})
    return TestClient(create_app(settings, http_transport=stub.transport()))


def test_model_versions_admin_auth_and_switch(configured_settings, stub):
    with _client(configured_settings, stub) as client:
        r = client.get("/api/v1/models/versions")
        assert r.status_code == 200, r.text
        items = r.json()["items"]
        assert {"text", "vision", "embedding"} <= {i["modality"] for i in items}
        text_default = next(i for i in items if i["modality"] == "text" and i["is_default"])
        assert text_default["model"] == "deepseek-v4-flash"

        body = {
            "modality": "text",
            "provider": text_default["provider"],
            "model": "deepseek-v4-flash",
            "version_label": "phase10-test-v2",
            "notes": "test only",
        }
        assert client.post("/api/v1/admin/models/versions", json=body).status_code == 401
        assert (
            client.post(
                "/api/v1/admin/models/versions", json=body, headers={"X-Admin-Token": "wrong"}
            ).status_code
            == 401
        )
        created = client.post("/api/v1/admin/models/versions", json=body, headers=ADMIN)
        assert created.status_code == 201, created.text
        vid = created.json()["item"]["id"]
        activated = client.post(f"/api/v1/admin/models/versions/{vid}/activate", headers=ADMIN)
        assert activated.status_code == 200, activated.text
        assert activated.json()["applied"]["model"] == "deepseek-v4-flash"
        listed = client.get("/api/v1/models/versions?modality=text").json()["items"]
        assert sum(1 for i in listed if i["is_default"] and i["modality"] == "text") == 1
        # 当前默认版本不可停用；切换后旧默认版本自动归档为 retired
        blocked = client.post(f"/api/v1/admin/models/versions/{vid}/retire", headers=ADMIN)
        assert blocked.status_code == 409
        old = next(i for i in listed if i["id"] != vid)
        assert all(i["status"] == "retired" for i in listed if i["id"] != vid)
        candidate = client.post(
            "/api/v1/admin/models/versions", json={**body, "version_label": "phase10-test-v3"}, headers=ADMIN
        )
        assert candidate.status_code == 201
        cid = candidate.json()["item"]["id"]
        retired = client.post(f"/api/v1/admin/models/versions/{cid}/retire", headers=ADMIN)
        assert retired.status_code == 200, retired.text


def test_admin_fail_closed_without_configured_token(configured_settings, stub):
    settings = configured_settings.model_copy(update={"admin_token": ""})
    with TestClient(create_app(settings, http_transport=stub.transport())) as client:
        r = client.get("/api/v1/admin/eval/samples", headers={"X-Admin-Token": "anything"})
        assert r.status_code == 503
        assert "ADMIN_TOKEN" in r.text


def test_product_feedback_roundtrip(configured_settings, stub):
    with _client(configured_settings, stub) as client:
        r = client.post(
            "/api/v1/product-feedback",
            json={"product_uid": "DEMO-P-001", "action": "dislike", "rating": 2, "comment": "太干"},
        )
        assert r.status_code == 201, r.text
        item = r.json()["item"]
        assert item["action"] == "dislike"
        listed = client.get("/api/v1/product-feedback?product_uid=DEMO-P-001")
        assert listed.status_code == 200
        assert listed.json()["count"] == 1
        bad = client.post("/api/v1/product-feedback", json={"product_uid": "NO-SUCH", "action": "like"})
        assert bad.status_code == 404


def test_eval_stub_run_via_api_and_live_fail_closed(configured_settings, stub):
    # 缺少视觉模型配置时 live 必须 fail-closed，不会悄悄降级成 stub 冒充 live
    live_settings = configured_settings.model_copy(
        update={"admin_token": "phase10-admin-token", "vision_api_key": ""}
    )
    with TestClient(create_app(live_settings, http_transport=stub.transport())) as client:
        live = client.post(
            "/api/v1/admin/eval/runs",
            json={"execution_mode": "live", "timeout_s": 5},
            headers=ADMIN,
        )
        assert live.status_code == 503, live.text
        assert "LIVE_MODE_NOT_CONFIGURED" in live.text

    with _client(configured_settings, stub) as client:
        r = client.post(
            "/api/v1/admin/eval/runs",
            json={"execution_mode": "stub", "timeout_s": 30},
            headers=ADMIN,
        )
        assert r.status_code == 201, r.text
        result = r.json()
        assert result["provenance"]["truthful_caveat"]
        metrics = result["metrics"]
        for key in (
            "structured_output_success_rate",
            "task_completion_rate",
            "knowledge_retrieval_relevance",
            "recommendation_rule_compliance_rate",
            "product_authenticity_rate",
            "user_budget_compliance_rate",
            "known_intolerance_filter_rate",
            "recommendation_explanation_consistency_rate",
            "avg_analysis_latency_ms",
            "p90_analysis_latency_ms",
            "cost_per_analysis_cny",
        ):
            assert key in metrics, key
        assert metrics["structured_output_success_rate"] == 1.0
        fetched = client.get(f"/api/v1/admin/eval/runs/{result['run_id']}", headers=ADMIN)
        assert fetched.status_code == 200
        assert fetched.json()["sample_count"] >= 8


def test_tuning_governance_flow_via_api(configured_settings, stub):
    with _client(configured_settings, stub) as client:
        base = {
            "task_type": "cross_validation",
            "input_data": {"questionnaire": {"scalp_oiliness": "oily"}, "note": "用户电话 13800138000"},
            "output_data": {"overall": "consistent", "topics": [], "summary": "问卷与照片表现一致"},
            "authorization_ref": "AUTH-2026-001",
            "authorized_by": "评测员甲",
            "consent_personal_data": True,
        }
        ids = []
        for i in range(4):
            r = client.post(
                "/api/v1/admin/tuning/samples",
                json={**base, "input_data": {**base["input_data"], "note": f"样本 {i}"}},
                headers=ADMIN,
            )
            assert r.status_code == 201, r.text
            sid = r.json()["item"]["id"]
            ids.append(sid)
            rev = client.post(
                f"/api/v1/admin/tuning/samples/{sid}/review",
                json={"decision": "approve", "reviewer": "审核员乙", "labels": ["油性头皮"]},
                headers=ADMIN,
            )
            assert rev.status_code == 200, rev.text
        pending = client.post(
            "/api/v1/admin/tuning/samples",
            json={**base, "input_data": {**base["input_data"], "note": "待审样本 13800138000"}},
            headers=ADMIN,
        )
        assert pending.status_code == 201

        ds = client.post(
            "/api/v1/admin/tuning/datasets",
            json={"version": "phase10-test-v1", "name": "p10", "seed": 7, "train_ratio": 0.75},
            headers=ADMIN,
        )
        assert ds.status_code == 201, ds.text
        body = ds.json()
        assert body["item"]["counts"]["train"] == 3 and body["item"]["counts"]["validation"] == 1
        exported = client.post("/api/v1/admin/tuning/datasets/phase10-test-v1/export", headers=ADMIN)
        assert exported.status_code == 200, exported.text
        files = exported.json()["files"]
        assert files["train"]["records"] == 3 and files["validation"]["records"] == 1

        bad = client.post(
            "/api/v1/admin/tuning/datasets/phase10-test-v1/comparison",
            json={"comparison": {"trained": True, "baseline": 0.7, "candidate": 0.8}},
            headers=ADMIN,
        )
        assert bad.status_code in (400, 422)
        ok = client.post(
            "/api/v1/admin/tuning/datasets/phase10-test-v1/comparison",
            json={"comparison": {"trained": False, "baseline": {"f1": 0.7}, "candidate": {"f1": 0.8}}},
            headers=ADMIN,
        )
        assert ok.status_code == 200, ok.text

        not_consented = client.post(
            "/api/v1/admin/tuning/samples",
            json={**base, "consent_personal_data": False},
            headers=ADMIN,
        )
        assert not_consented.status_code == 400
