"""FastAPI 路由集成测试：统一响应结构、参数校验、管理端鉴权（fail-closed）、审核发布全流程。"""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from conftest import ADMIN_TOKEN, PERSONA_P1, PERSONA_P2, unique_user


@pytest.fixture()
def client(monkeypatch, test_settings, test_db, embedder, engine, pipeline):
    from app.recommendation import deps
    from app.recommendation.cache import InMemoryCache
    from app.recommendation.engine import RecommendationEngine
    from app.recommendation.standalone import create_app

    mem_engine = RecommendationEngine(test_db, test_settings, embedder=embedder, cache=InMemoryCache())
    monkeypatch.setattr(deps, "_runtime", {"settings": test_settings, "db": test_db, "engine": mem_engine, "pipeline": pipeline})
    app = create_app()
    with TestClient(app, raise_server_exceptions=False) as c:
        c.headers.update({"X-Admin-Token": ADMIN_TOKEN})
        yield c


ADMIN = {"X-Admin-Token": ADMIN_TOKEN}


class TestPublicEndpoints:
    def test_health_status_dimensions(self, client):
        r = client.get("/health")
        assert r.status_code == 200 and r.json()["code"] == 0 and r.json()["data"]["module"] == "recommendation"
        assert r.headers.get("x-request-id")

        r = client.get("/api/v1/recommendation/meta/status")
        body = r.json()
        assert body["code"] == 0 and body["message"] == "ok"
        assert "request_id" in body and body["data"]["product_dataset"]["published"] is True
        assert body["data"]["embedding"]["provider"] == "local_hash"
        assert "演示" in body["data"]["demo_data_notice"]

        r = client.get("/api/v1/recommendation/meta/dimensions")
        dims = r.json()["data"]["dimensions"]
        assert len(dims) == 9 and abs(sum(d["default_weight"] for d in dims) - 1.0) < 1e-9

    def test_products_list_filter_and_detail(self, client):
        r = client.get("/api/v1/products", params={"page_size": 5, "page": 1})
        data = r.json()["data"]
        assert r.status_code == 200 and data["total"] == 29 and len(data["items"]) == 5 and data["has_more"] is True
        assert all(item["is_demo"] is True and item["purchase_url"] is None for item in data["items"])
        assert "演示" in data["demo_notice"]

        r2 = client.get("/api/v1/products", params={"category": "scalp_serum", "max_price": 130})
        items = r2.json()["data"]["items"]
        assert items and all(i["category"] == "scalp_serum" and i["price_yuan"] <= 130 for i in items)
        r3 = client.get("/api/v1/products", params={"free_from": "silicone", "keyword": "澄溪"})
        assert {i["product_uid"] for i in r3.json()["data"]["items"]} == {"DEMO-P-013", "DEMO-P-014"}

        detail = client.get("/api/v1/products/DEMO-P-001").json()["data"]
        assert detail["product"]["product_uid"] == "DEMO-P-001"
        assert detail["product"]["purchase_url"] is None and detail["product"]["is_demo"] is True
        assert "ingredients" in detail["product"] and len(detail["product"]["ingredients"]) >= 10
        assert detail["product"]["registration_status"] == "demo_placeholder"
        by_uuid = client.get(f"/api/v1/products/{detail['product']['id']}").json()["data"]["product"]["product_uid"]
        assert by_uuid == "DEMO-P-001"

        missing = client.get("/api/v1/products/DEMO-P-999")
        assert missing.status_code == 404 and missing.json()["code"] == 43103 and missing.json()["detail"]["error_key"] == "RECO_PRODUCT_NOT_FOUND"
        hidden = client.get("/api/v1/products/DEMO-P-031")
        assert hidden.status_code == 404  # 审核拒绝商品不可通过公开接口获取

    def test_create_recommendation_and_fetch_and_cache(self, client):
        user_key = unique_user("api-rec")
        payload = {"user_key": user_key, "profile": PERSONA_P1, "options": {"limit": 3}}
        r = client.post("/api/v1/recommendations", json=payload)
        assert r.status_code == 201
        body = r.json()
        assert body["code"] == 0 and body["request_id"]
        data = body["data"]
        assert len(data["recommendations"]) == 3 and data["meta"]["cache"] == "miss"
        assert data["trace"]["hard_filter"]["allowed"] > 0
        assert data["data_policy"]["all_results_from_product_db"] is True

        again = client.post("/api/v1/recommendations", json=payload).json()["data"]
        assert again["meta"]["cache"] == "hit" and again["recommendation_id"] == data["recommendation_id"]

        fetched = client.get(f"/api/v1/recommendations/{data['recommendation_id']}")
        assert fetched.status_code == 200 and fetched.json()["data"]["response"]["recommendations"][0]["product"]["product_uid"] == "DEMO-P-001"
        listed = client.get("/api/v1/recommendations", params={"user_key": user_key}).json()["data"]
        assert listed["total"] == 1 and listed["items"][0]["top_products"][0]["product_uid"] == "DEMO-P-001"

        nf = client.get("/api/v1/recommendations/00000000-0000-0000-0000-000000000000")
        assert nf.status_code == 404 and nf.json()["detail"]["error_key"] == "RECO_RECOMMENDATION_NOT_FOUND"

    def test_request_validation_envelope(self, client):
        r = client.post("/api/v1/recommendations", json={"user_key": "u", "profile": {"budget_max": -5}})
        assert r.status_code == 422
        body = r.json()
        assert body["code"] == 43101 and body["data"] is None and body["detail"]["error_key"] == "RECO_VALIDATION_FAILED"
        assert body["detail"]["errors"]
        # 未知字段（extra=forbid）
        r2 = client.post("/api/v1/recommendations", json={"user_key": "u", "profile": {}, "unexpected": 1})
        assert r2.status_code == 422 and r2.json()["code"] == 43101
        # 非法权重 → 业务错误 43101 (422)
        r3 = client.post("/api/v1/recommendations", json={"user_key": "u", "profile": PERSONA_P1, "options": {"weights": {"foo": 1}}})
        assert r3.status_code == 422 and r3.json()["detail"]["error_key"] == "RECO_WEIGHTS_INVALID"

    def test_unknown_route_uses_envelope(self, client):
        r = client.get("/api/v1/does-not-exist")
        assert r.status_code == 404 and r.json()["code"] == 43404 and r.json()["detail"]["error_key"] == "RECO_ROUTE_NOT_FOUND"

    def test_compare_endpoint(self, client):
        r = client.post("/api/v1/products/compare", json={"product_ids": ["DEMO-P-001", "DEMO-P-014"], "profile": PERSONA_P1, "user_key": "cmp"})
        assert r.status_code == 200
        data = r.json()["data"]
        assert data["compared"] == 2 and len(data["products"]) == 2
        assert data["verdict"]["overall_winner"] in {"DEMO-P-001", "DEMO-P-014", None}
        nf = client.post("/api/v1/products/compare", json={"product_ids": ["DEMO-P-001", "NOPE"]})
        assert nf.status_code == 404 and nf.json()["code"] == 43103

    def test_feedback_endpoints(self, client):
        user_key = unique_user("api-fb")
        rec = client.post("/api/v1/recommendations", json={"user_key": user_key, "profile": PERSONA_P2, "options": {"limit": 2}}).json()["data"]
        uid = rec["recommendations"][0]["product"]["product_uid"]
        created = client.post("/api/v1/feedback", json={"recommendation_id": rec["recommendation_id"], "user_key": user_key, "product_uid": uid, "action": "like", "rating": 5, "reason_tags": ["温和"], "comment": "不错"})
        assert created.status_code == 201
        fb = created.json()["data"]
        assert fb["product_uid"] == uid and fb["in_recommendation"] is True and fb["action"] == "like"
        listed = client.get("/api/v1/feedback", params={"user_key": user_key}).json()["data"]
        assert listed["total"] == 1 and listed["stats"]["by_action"] == {"like": 1}
        bad = client.post("/api/v1/feedback", json={"user_key": user_key, "product_uid": "DEMO-P-999", "action": "like"})
        assert bad.status_code == 404 and bad.json()["detail"]["error_key"] == "RECO_PRODUCT_NOT_FOUND"

    def test_knowledge_endpoints(self, client):
        bases = client.get("/api/v1/knowledge/bases").json()["data"]
        assert bases["published"] is True and len(bases["bases"]) == 4
        r = client.get("/api/v1/knowledge/search", params={"q": "去屑成分有哪些 吡罗克酮乙醇胺盐", "kb_code": "ingredient", "top_k": 2})
        assert r.status_code == 200
        data = r.json()["data"]
        assert data["retrieval"]["mode"] == "hybrid_degraded" and len(data["results"]) <= 2
        assert all(x["kb_code"] == "ingredient" for x in data["results"])
        bad = client.get("/api/v1/knowledge/search", params={"q": "a"})
        assert bad.status_code == 422 and bad.json()["code"] == 43101


class TestAdminAuthAndPipeline:
    def test_admin_requires_token(self, client):
        no_token = client.get("/api/v1/admin/recommendation/datasets", headers={"X-Admin-Token": ""})
        assert no_token.status_code == 401 and no_token.json()["code"] == 43113
        assert no_token.json()["detail"]["error_key"] == "RECO_ADMIN_UNAUTHORIZED"
        wrong = client.get("/api/v1/admin/recommendation/datasets", headers={"X-Admin-Token": "wrong-token"})
        assert wrong.status_code == 401
        ok = client.get("/api/v1/admin/recommendation/datasets", headers=ADMIN)
        assert ok.status_code == 200 and len(ok.json()["data"]["items"]) >= 2

    def test_admin_fail_closed_when_token_not_configured(self, monkeypatch, client, test_settings, test_db, embedder, pipeline):
        from app.recommendation import deps
        from app.recommendation.cache import NullCache
        from app.recommendation.engine import RecommendationEngine

        unconfigured = test_settings.model_copy(update={"admin_token": ""})
        engine = RecommendationEngine(test_db, unconfigured, embedder=embedder, cache=NullCache())
        monkeypatch.setattr(deps, "_runtime", {"settings": unconfigured, "db": test_db, "engine": engine, "pipeline": pipeline})
        r = client.get("/api/v1/admin/recommendation/datasets", headers={"X-Admin-Token": "anything"})
        assert r.status_code == 503 and r.json()["code"] == 43112
        assert r.json()["detail"]["error_key"] == "RECO_ADMIN_TOKEN_NOT_CONFIGURED"

    def test_admin_import_review_publish_rollback_flow(self, client, engine):
        original_version = engine.repo.get_current_version("product")["id"]
        # 1) 幂等重放导入
        replay = client.post("/api/v1/admin/recommendation/datasets/import", json={"dataset_type": "product", "version_tag": "test-products-v1"}, headers=ADMIN)
        assert replay.status_code == 201 and replay.json()["data"]["idempotent_replay"] is True

        # 2) 导入一个新知识库版本（草稿 → 待审核）
        imported = client.post("/api/v1/admin/recommendation/datasets/import", json={"dataset_type": "knowledge", "version_tag": "api-knowledge-flow-v1", "notes": "API 流程测试"}, headers=ADMIN)
        assert imported.status_code == 201
        imp = imported.json()["data"]
        vid = imp["version"]["id"]
        assert imp["version"]["status"] == "in_review" and imp["review_summary"]["pending"] == 53

        # 3) 未审核完发布被阻断
        blocked = client.post(f"/api/v1/admin/recommendation/datasets/{vid}/publish", json={"actor": "api-test"}, headers=ADMIN)
        assert blocked.status_code == 409 and blocked.json()["code"] == 43109 and blocked.json()["detail"]["error_key"] == "RECO_PUBLISH_BLOCKED"

        # 4) 审核队列 + 单条决策 + 批量按建议确认
        queue = client.get(f"/api/v1/admin/recommendation/datasets/{vid}/reviews", params={"decision": "pending"}, headers=ADMIN).json()["data"]
        assert len(queue["records"]) == 53
        first = queue["records"][0]
        decided = client.post(f"/api/v1/admin/recommendation/reviews/{first['id']}/decision", json={"decision": "needs_changes", "reviewer": "api-reviewer", "note": "需补充来源说明"}, headers=ADMIN)
        assert decided.status_code == 200 and decided.json()["data"]["decision"] == "needs_changes"
        applied = client.post(f"/api/v1/admin/recommendation/datasets/{vid}/reviews/apply-suggestions", json={"reviewer": "api-reviewer"}, headers=ADMIN)
        assert applied.status_code == 200 and applied.json()["data"]["applied"] == 52

        # 5) 发布并切换当前版本
        published = client.post(f"/api/v1/admin/recommendation/datasets/{vid}/publish", json={"actor": "api-test"}, headers=ADMIN)
        assert published.status_code == 200
        pub_data = published.json()["data"]
        assert pub_data["already_published"] is False and pub_data["version"]["is_current"] is True
        assert pub_data["index"]["index_version"] >= 2
        current = client.get("/api/v1/admin/recommendation/datasets", params={"dataset_type": "knowledge"}, headers=ADMIN).json()["data"]["items"]
        assert [v["id"] for v in current if v["is_current"]] == [vid]

        # 6) 版本详情 & 流水记录 & 索引重建
        detail = client.get(f"/api/v1/admin/recommendation/datasets/{vid}", headers=ADMIN).json()["data"]
        assert detail["version"]["version_tag"] == "api-knowledge-flow-v1" and detail["index_meta"]["dataset_version_id"] == vid
        runs = client.get("/api/v1/admin/recommendation/pipeline-runs", params={"dataset_type": "knowledge"}, headers=ADMIN).json()["data"]
        assert any(r["operation"] == "publish" and r["status"] == "succeeded" for r in runs["items"])
        rebuild = client.post("/api/v1/admin/recommendation/indexes/rebuild", params={"dataset_type": "knowledge"}, headers=ADMIN)
        assert rebuild.status_code == 200 and rebuild.json()["data"]["status"] == "ready"
        try:
            # 7) 回滚到原知识库版本
            orig_k = next(v for v in current if v["version_tag"] == "test-knowledge-v1")
            rb = client.post(f"/api/v1/admin/recommendation/datasets/{orig_k['id']}/rollback", json={"actor": "api-test"}, headers=ADMIN)
            assert rb.status_code == 200 and rb.json()["data"]["version"]["is_current"] is True
            assert engine.repo.get_current_version("knowledge")["id"] == orig_k["id"]
        finally:
            orig_k = engine.repo.get_version_by_tag("knowledge", "test-knowledge-v1")
            if orig_k and not orig_k["is_current"]:
                engine.repo.db  # noqa: B018
                from app.recommendation.pipeline import PipelineService
                PipelineService(engine.db, engine.settings, embedder=engine.embedder).rollback("knowledge", orig_k["id"], actor="api-test-cleanup")
        assert engine.repo.get_current_version("product")["id"] == original_version

    def test_admin_import_unknown_source_returns_404_or_validation(self, client):
        r = client.post("/api/v1/admin/recommendation/datasets/import", json={"dataset_type": "product", "version_tag": "missing-file-v1", "sources": ["Z:/not/exist.jsonl"]}, headers=ADMIN)
        assert r.status_code == 422 and r.json()["code"] == 43101 and r.json()["detail"]["error_key"] == "RECO_SOURCE_NOT_FOUND"
