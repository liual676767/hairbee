"""数据管道集成测试：导入→清洗→分块→向量化→审核→发布→回滚→索引更新。"""
from __future__ import annotations

import pytest

from app.recommendation.errors import (
    RecoConflictError,
    RecoPublishBlockedError,
    RecoValidationError,
)
from app.recommendation.review import auto_check_kb_document, auto_check_product


class TestSeededDatasets:
    def test_versions_published_and_current(self, pipeline, seeded):
        product_version = pipeline.repo.get_current_version("product")
        knowledge_version = pipeline.repo.get_current_version("knowledge")
        assert product_version["id"] == seeded["product_version_id"]
        assert product_version["status"] == "published" and product_version["is_current"] is True
        assert product_version["version_tag"] == "test-products-v1"
        assert product_version["embedding_provider"] == "local_hash"
        assert product_version["embedding_is_demo"] is True
        assert product_version["reviewed_by"] == "pytest-reviewer"
        assert knowledge_version["id"] == seeded["knowledge_version_id"]
        assert knowledge_version["status"] == "published"

    def test_product_counts_and_rejected_examples(self, pipeline, seeded):
        vid = seeded["product_version_id"]
        counts = pipeline.repo.product_counts(vid)
        assert counts == {"total": 31, "approved": 29, "rejected": 2}
        approved = pipeline.repo.load_products(vid, approved_only=True)
        assert len(approved) == 29
        approved_uids = {p["product_uid"] for p in approved}
        assert "DEMO-P-016" not in approved_uids and "DEMO-P-031" not in approved_uids
        assert all(p["review_status"] == "approved" and p["is_active"] for p in approved)
        # 被拒绝样本仍保留在库中可审计（不是删除），且有明确 issue
        queue = pipeline.review_queue(vid)
        rejected = [r for r in queue["records"] if r["decision"] == "rejected"]
        codes = {r["target_uid"]: {i["code"] for i in r["issues"]} for r in rejected}
        assert "SPECIAL_CLAIM_UNVERIFIED" in codes["DEMO-P-016"]
        assert "PROHIBITED_ADVERTISING_TERM" in codes["DEMO-P-031"]
        assert queue["summary"]["pending"] == 0

    def test_knowledge_counts_and_chunks(self, pipeline, seeded):
        vid = seeded["knowledge_version_id"]
        counts = pipeline.repo.kb_counts(vid)
        assert counts["documents_total"] == 53
        assert counts["documents_by_kb"] == {"care_routine": 12, "ingredient": 20, "regulation": 10, "scalp_hair": 11}
        assert counts["chunks_total"] == 95
        chunks = pipeline.repo.load_kb_chunks(vid, approved_only=True)
        assert len(chunks) == 95
        assert all(c["char_count"] <= 180 and c["review_status"] == "approved" for c in chunks)
        # 每个分块都有向量，且明确标记为演示向量
        with pipeline.db.engine.connect() as conn:
            from sqlalchemy import text

            n = conn.execute(
                text(
                    "SELECT COUNT(*)::int FROM reco_kb_chunk_embeddings e JOIN reco_kb_chunks c ON c.id = e.chunk_id "
                    "WHERE c.dataset_version_id = :v AND e.is_demo_vector = TRUE AND e.dimension = 1024"
                ),
                {"v": vid},
            ).scalar_one()
        assert n == 95

    def test_index_meta_after_publish(self, pipeline, seeded):
        meta = pipeline.indexer.get_meta("product")
        assert meta["dataset_version_id"] == seeded["product_version_id"]
        assert meta["index_version"] >= 1 and meta["status"] == "ready"
        assert meta["detail"]["products_approved"] == 29
        assert "ix_reco_product_embeddings_hnsw" in meta["detail"]["indexes"]
        assert meta["detail"]["embeddings"]["semantic"] is False
        k_meta = pipeline.indexer.get_meta("knowledge")
        assert k_meta["detail"]["kb_chunks_approved"] == 95
        assert "ix_reco_kb_chunk_embeddings_hnsw" in k_meta["detail"]["indexes"]

    def test_pipeline_runs_recorded(self, pipeline):
        runs = pipeline.list_runs("product")
        ops = {(r["operation"], r["status"]) for r in runs}
        assert ("import", "succeeded") in ops
        assert ("publish", "succeeded") in ops
        k_runs = pipeline.list_runs("knowledge")
        assert any(r["operation"] == "publish" and r["status"] == "succeeded" for r in k_runs)


class TestIdempotencyAndConflicts:
    def test_same_tag_same_content_is_idempotent_replay(self, pipeline, test_settings, seeded):
        res = pipeline.import_products(
            [test_settings.demo_dataset_dir / "products.v1.jsonl"], "test-products-v1", actor="pytest"
        )
        assert res["idempotent_replay"] is True
        assert res["version"]["id"] == seeded["product_version_id"]
        k = pipeline.import_knowledge([test_settings.knowledge_dataset_dir], "test-knowledge-v1", actor="pytest")
        assert k["idempotent_replay"] is True

    def test_same_tag_different_content_conflicts(self, pipeline, test_settings):
        with pytest.raises(RecoConflictError) as exc:
            pipeline.import_products(
                [test_settings.demo_dataset_dir / "products_dirty_edgecases.jsonl"], "test-products-v1", actor="pytest"
            )
        assert exc.value.error_key == "RECO_VERSION_TAG_CONFLICT"

    def test_empty_version_tag_rejected(self, pipeline, test_settings):
        with pytest.raises(RecoValidationError):
            pipeline.import_products([test_settings.demo_dataset_dir / "products.v1.jsonl"], "  ")


class TestDirtyBatchReviewAndRollback:
    def test_dirty_batch_cleaning_review_publish_rollback(self, pipeline, test_settings, seeded):
        original_version = seeded["product_version_id"]
        res = pipeline.import_products(
            [test_settings.demo_dataset_dir / "products_dirty_edgecases.jsonl"], "test-products-dirty-v1", actor="pytest"
        )
        vid = res["version"]["id"]
        assert res["version"]["status"] == "in_review"
        stats = res["version"]["stats"]
        assert stats["cleaning"]["records_total"] == 10
        assert stats["cleaning"]["clean"] == 3  # EDGE-001 / EDGE-002 / EDGE-009
        assert stats["cleaning"]["rejected_count"] == 7
        reject_codes = {
            code
            for item in stats["cleaning"]["rejected"]
            for code in (i["code"] for i in item["issues"] if i["severity"] == "error")
        }
        assert {"MISSING_NAME", "INVALID_PRICE", "INVALID_CATEGORY", "MISSING_INGREDIENTS", "PURCHASE_URL_NOT_ALLOWED_FOR_DEMO", "DUPLICATE_PRODUCT_UID", "INVALID_PRODUCT_UID"} <= reject_codes
        assert res["review_summary"]["pending"] == 3
        assert all(p["decision"] == "pending" for p in pipeline.review_queue(vid)["records"])

        # 未审核完不能发布
        with pytest.raises(RecoPublishBlockedError):
            pipeline.publish(vid, actor="pytest")
        # 当前版本不受影响
        assert pipeline.repo.get_current_version("product")["id"] == original_version
        try:
            records = pipeline.review_queue(vid)["records"]
            by_uid = {r["target_uid"]: r for r in records}
            # 人工否决一条，其余按自动建议确认
            out = pipeline.decide(by_uid["EDGE-002"]["id"], "rejected", reviewer="pytest-reviewer", note="测试人工否决")
            assert out["decision"] == "rejected"
            # 非法决策
            with pytest.raises(RecoValidationError):
                pipeline.decide(by_uid["EDGE-001"]["id"], "maybe", reviewer="pytest-reviewer")
            applied = pipeline.apply_suggestions(vid, reviewer="pytest-reviewer")
            assert applied["applied"] == 2  # EDGE-001 / EDGE-009
            assert applied["by_decision"] == {"approved": 2}

            pub = pipeline.publish(vid, actor="pytest")
            assert pub["already_published"] is False
            current = pipeline.repo.get_current_version("product")
            assert current["id"] == vid
            new_approved = pipeline.repo.load_products(vid, approved_only=True)
            assert {p["product_uid"] for p in new_approved} == {"EDGE-001", "EDGE-009"}
            # 旧版本被归档（不删除）
            old = pipeline.repo.get_version(original_version)
            assert old["status"] == "archived" and old["is_current"] is False
            # 审核锁定：已发布版本不可再改审核结论
            with pytest.raises(RecoConflictError):
                pipeline.decide(by_uid["EDGE-001"]["id"], "rejected", reviewer="pytest-reviewer")

            # 回滚到原版本
            rb = pipeline.rollback("product", original_version, actor="pytest")
            assert rb["already_current"] is False
            assert pipeline.repo.get_current_version("product")["id"] == original_version
            assert rb["index"]["index_version"] > pub["index"]["index_version"]
            assert len(pipeline.repo.load_products(original_version, approved_only=True)) == 29

            # 回滚目标类型校验
            with pytest.raises(RecoValidationError) as exc:
                pipeline.rollback("knowledge", original_version, actor="pytest")
            assert exc.value.error_key == "RECO_ROLLBACK_TYPE_MISMATCH"
        finally:
            current = pipeline.repo.get_current_version("product")
            if current and current["id"] != original_version:
                pipeline.rollback("product", original_version, actor="pytest")


class TestAutoReviewRules:
    def test_auto_check_product_rules(self):
        from app.recommendation.constants import DEMO_PRODUCT_NOTICE

        base = {
            "product_uid": "T-1", "name": "测试洗发水", "brand": "测试（虚构）", "brand_code": "t",
            "category": "shampoo", "price_cents": 3900, "net_content_ml": 300,
            "target_hair_types": ["straight_medium"], "target_scalp_types": ["normal"],
            "efficacy_tags": ["gentle_cleanse"], "free_from": [], "fragrance_level": "none",
            "ph_value": 5.5, "irritation_risk": "low", "cautions_tags": [], "claim_type": "ordinary",
            "claim_text": "温和清洁。", "registration_no": None, "registration_status": "demo_placeholder",
            "age_min": 12, "usage": "揉搓后冲净。", "cautions": "避免入眼。", "description": "测试商品说明。",
            "is_demo": True, "data_source": "synthetic_demo_dataset_v1", "demo_notice": DEMO_PRODUCT_NOTICE,
            "purchase_url": None,
            "ingredients": [
                {"inci_name": "水", "display_name": "水", "canonical_group": None, "functions": ["溶剂"], "safety_flags": [], "is_key_active": False, "note": ""},
                {"inci_name": "椰油酰谷氨酸钠", "display_name": "椰油酰谷氨酸钠", "canonical_group": "amino_acid_surfactant", "functions": ["温和清洁"], "safety_flags": [], "is_key_active": True, "note": ""},
            ],
        }
        ok = auto_check_product(base)
        assert ok["suggested_decision"] == "approved"
        assert ok["checks"]["key_ingredient_count"] == 1

        banned = auto_check_product({**base, "claim_text": "三天根治头屑，100%有效"})
        assert banned["suggested_decision"] == "rejected"
        assert "PROHIBITED_ADVERTISING_TERM" in {i["code"] for i in banned["issues"]}

        special_unverified = auto_check_product({**base, "claim_text": "防脱固发", "claim_type": "special"})
        assert special_unverified["suggested_decision"] == "rejected"
        assert "SPECIAL_CLAIM_UNVERIFIED" in {i["code"] for i in special_unverified["issues"]}

        misclassified = auto_check_product({**base, "claim_text": "防脱固发", "claim_type": "ordinary"})
        assert "SPECIAL_CLAIM_KEYWORD_MISMATCH" in {i["code"] for i in misclassified["issues"]}
        assert misclassified["suggested_decision"] == "needs_changes"

        contradiction = auto_check_product({**base, "free_from": ["silicone"], "ingredients": base["ingredients"] + [
            {"inci_name": "聚二甲基硅氧烷", "display_name": "聚二甲基硅氧烷", "canonical_group": "silicone", "functions": ["柔顺"], "safety_flags": [], "is_key_active": False, "note": ""}
        ]})
        assert contradiction["suggested_decision"] == "needs_changes"
        assert "FREE_FROM_CONTRADICTION" in {i["code"] for i in contradiction["issues"]}

        fragrance = auto_check_product({**base, "fragrance_level": "none", "ingredients": base["ingredients"] + [
            {"inci_name": "香精", "display_name": "香精", "canonical_group": "fragrance", "functions": ["香精"], "safety_flags": [], "is_key_active": False, "note": ""}
        ]})
        assert "FRAGRANCE_LEVEL_CONTRADICTION" in {i["code"] for i in fragrance["issues"]}

    def test_auto_check_kb_document_rules(self):
        doc = {"content": "这是一个用于测试的知识库文档正文内容，长度足够并且包含来源依据与必要字段。", "source_citation": "测试来源", "tags": ["测试"], "kb_code": "ingredient", "is_demo": False}
        ok = auto_check_kb_document(doc, [{"content": "chunk"}])
        assert ok["suggested_decision"] == "approved" and ok["checks"]["chunk_count"] == 1
        bad = auto_check_kb_document({**doc, "source_citation": ""}, [])
        assert bad["suggested_decision"] == "needs_changes"
        assert {"NO_CHUNKS", "MISSING_SOURCE_CITATION"} <= {i["code"] for i in bad["issues"]}
        warn = auto_check_kb_document({**doc, "tags": []}, [{"content": "chunk"}])
        assert warn["suggested_decision"] == "approved" and any(i["code"] == "NO_TAGS" for i in warn["issues"])
