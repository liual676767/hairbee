"""数据清洗与分块单元测试。"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from app.recommendation.cleaning import (
    build_product_search_text,
    has_errors,
    parse_ingredient_list,
    sanitize_kb_document,
    sanitize_product,
)
from app.recommendation.constants import canonical_group_of
from app.recommendation.utils import chunk_text, normalize_text, sha256_text, to_cents

PROJECT_ROOT = Path(__file__).resolve().parents[4]
DEMO_DIR = PROJECT_ROOT / "data" / "demo" / "recommendation"
KB_DIR = PROJECT_ROOT / "data" / "knowledge" / "recommendation"


def _records(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


class TestTextUtils:
    def test_normalize_text_strips_html_and_fullwidth(self):
        raw = "  <b>澄溪</b>　氨基酸洗发水＜温和＞，１００％无香精\r\n\r\n\r\n  配方  "
        out = normalize_text(raw)
        assert "<b>" not in out and "澄溪" in out
        assert "１００％" not in out and "100%" in out
        assert "\n\n\n" not in out

    def test_to_cents_accepts_yuan_formats(self):
        assert to_cents(59) == 5900
        assert to_cents("59.00") == 5900
        assert to_cents("￥３９．９０元") == 3990
        assert to_cents("¥49.9") == 4990
        for bad in ("", "abc", "-5", "39元9角", None, True):
            with pytest.raises(ValueError):
                to_cents(bad)

    def test_sha256_deterministic(self):
        assert sha256_text("发小蜜") == sha256_text("发小蜜")
        assert sha256_text("发小蜜") != sha256_text("发小秘")


class TestChunking:
    def test_chunk_respects_max_chars_and_is_deterministic(self):
        text = "第一句说明头皮清洁要点。" * 30
        chunks = chunk_text(text, max_chars=80, overlap=20)
        assert len(chunks) >= 3
        assert all(0 < c.char_count <= 80 for c in chunks)
        assert [c.index for c in chunks] == list(range(len(chunks)))
        again = chunk_text(text, max_chars=80, overlap=20)
        assert [c.content for c in chunks] == [c.content for c in again]

    def test_chunk_overlap_between_adjacent_chunks(self):
        text = "甲乙丙丁戊己庚辛壬癸。" * 20
        chunks = chunk_text(text, max_chars=60, overlap=15)
        assert len(chunks) >= 3
        # 下一块以重叠片段衔接（至少存在一块与前一块共享尾部/头部文本）
        overlapped = any(chunks[i].content[:6] in chunks[i - 1].content[-25:] for i in range(1, len(chunks)))
        assert overlapped

    def test_chunk_single_long_sentence_hard_split(self):
        text = "".join(chr(0x4E00 + (i % 300)) for i in range(250))  # 无标点单句，字符不重复
        chunks = chunk_text(text, max_chars=80, overlap=10)
        assert len(chunks) >= 3
        assert all(c.char_count <= 80 for c in chunks)
        assert sum(c.char_count for c in chunks) > len(text) - 20  # 重叠导致总量略大于原文

    def test_chunk_empty_and_invalid_params(self):
        assert chunk_text("   ") == []
        with pytest.raises(ValueError):
            chunk_text("abc", max_chars=0)
        with pytest.raises(ValueError):
            chunk_text("abc", max_chars=50, overlap=50)

    def test_knowledge_docs_chunk_into_small_pieces(self):
        docs = _records(KB_DIR / "ingredients.jsonl")
        total_chunks = sum(len(chunk_text(d["content"], max_chars=180, overlap=40)) for d in docs)
        assert len(docs) == 20
        assert total_chunks > len(docs)  # 长文档被拆成多块


class TestIngredientCleaning:
    def test_ingredient_alias_groups(self):
        assert canonical_group_of("聚二甲基硅氧烷") == "silicone"
        assert canonical_group_of("聚二甲基硅氧烷醇") == "silicone"
        assert canonical_group_of("月桂醇聚醚硫酸酯钠") == "sulfate"
        assert canonical_group_of("水杨酸") == "salicylic_acid"
        assert canonical_group_of("香精") == "fragrance"
        assert canonical_group_of("吡罗克酮乙醇胺盐") == "oct"
        assert canonical_group_of("椰油酰谷氨酸钠") == "amino_acid_surfactant"
        assert canonical_group_of("未知成分XYZ") is None

    def test_parse_ingredient_list_supports_strings_dicts_and_dedupe(self):
        parsed = parse_ingredient_list([
            {"inci": "水", "functions": ["溶剂"]},
            "泛醇|泛醇（维生素原B5）|保湿/修护|key",
            "水",
            "  ",
        ])
        assert [i["inci_name"] for i in parsed] == ["水", "泛醇"]
        assert parsed[1]["display_name"] == "泛醇（维生素原B5）"
        assert parsed[1]["is_key_active"] is True
        assert parsed[1]["functions"] == ["保湿", "修护"]
        assert parsed[1]["canonical_group"] == "panthenol"


class TestProductCleaning:
    def test_demo_product_clean_and_search_text(self):
        raw = _records(DEMO_DIR / "products.v1.jsonl")[0]
        product, issues = sanitize_product(raw)
        assert product is not None and not has_errors(issues)
        assert product["product_uid"] == "DEMO-P-001"
        assert product["price_cents"] == 5900
        assert product["is_demo"] is True and product["purchase_url"] is None
        assert product["demo_notice"].startswith("演示数据")
        assert product["brand_code"] == "lanxu"
        search = product["search_text"]
        assert "岚序" in search and "水杨酸" in search and "不含：硅油" in search
        assert product["search_text"] == build_product_search_text(product)
        # 内容哈希稳定
        again, _ = sanitize_product(raw)
        assert again["content_hash"] == product["content_hash"]

    def test_demo_products_all_have_no_purchase_url(self):
        for raw in _records(DEMO_DIR / "products.v1.jsonl"):
            product, issues = sanitize_product(raw)
            assert product is not None, (raw["product_uid"], issues)
            assert product["purchase_url"] is None
            assert product["is_demo"] is True
            assert "虚构演示品牌" in product["brand"]

    def test_dirty_edgecases_behaviour(self):
        records = _records(DEMO_DIR / "products_dirty_edgecases.jsonl")
        by_idx = {}
        for raw in records:
            product, issues = sanitize_product(raw)
            by_idx.setdefault(raw["product_uid"], []).append((product, issues))

        # EDGE-001：HTML / 全角 / 多余空白被修复
        p1, i1 = by_idx["EDGE-001"][0]
        assert p1 is not None and not has_errors(i1)
        assert p1["name"] == "澄溪 氨基酸 洗发水"
        assert p1["price_cents"] == 3990
        assert p1["target_hair_types"] == ["straight_fine", "straight_medium"]
        assert p1["description"].startswith("温和清洁")

        # EDGE-002：字符串列表、大小写、成分字符串被归一化
        p2, i2 = by_idx["EDGE-002"][0]
        assert p2 is not None and not has_errors(i2)
        assert p2["free_from"] == ["sulfate", "silicone"]
        assert p2["fragrance_level"] == "none"
        assert [i["inci_name"] for i in p2["ingredients"]] == ["水", "椰油酰谷氨酸钠", "泛醇"]

        # EDGE-003 ~ 008：必须拒绝并给出稳定错误码
        expected = {
            "EDGE-003": "MISSING_NAME",
            "EDGE-004": "INVALID_PRICE",
            "EDGE-005": "INVALID_CATEGORY",
            "EDGE-006": "MISSING_INGREDIENTS",
            "EDGE-007": "PURCHASE_URL_NOT_ALLOWED_FOR_DEMO",
        }
        for uid, code in expected.items():
            product, issues = by_idx[uid][0]
            assert product is None, uid
            assert code in {i["code"] for i in issues if i["severity"] == "error"}, (uid, issues)
        product, issues = by_idx["E"][0]
        assert product is None and "INVALID_PRODUCT_UID" in {i["code"] for i in issues}

        # EDGE-009：未知枚举被忽略并告警，文本超长截断告警，仍可清洗
        p9, i9 = by_idx["EDGE-009"][0]
        assert p9 is not None
        codes = {i["code"] for i in i9}
        assert {"UNKNOWN_VOCAB_VALUE", "TEXT_TRUNCATED"} <= codes
        assert p9["efficacy_tags"] == ["gentle_cleanse"]
        assert len(p9["description"]) <= 1500
        assert not has_errors(i9)

    def test_non_demo_product_with_purchase_url_rejected(self):
        raw = _records(DEMO_DIR / "products.v1.jsonl")[0]
        raw = {**raw, "is_demo": False, "data_source": "verified_catalog", "purchase_url": "https://shop.example.invalid/p/1"}
        product, issues = sanitize_product(raw)
        assert product is None
        assert any(i["code"] == "PURCHASE_URL_UNVERIFIED" for i in issues)


class TestKnowledgeCleaning:
    def test_sanitize_kb_doc_ok_and_requires_citation(self):
        raw = _records(KB_DIR / "regulation.jsonl")[0]
        doc, issues = sanitize_kb_document(raw)
        assert doc is not None and not has_errors(issues)
        assert doc["kb_code"] == "regulation"
        assert doc["is_demo"] is False and doc["source_citation"]

        bad = {**raw, "source_citation": ""}
        doc2, issues2 = sanitize_kb_document(bad)
        assert doc2 is None
        assert any(i["code"] == "MISSING_SOURCE_CITATION" for i in issues2)

        short = {**raw, "content": "太短"}
        doc3, issues3 = sanitize_kb_document(short)
        assert doc3 is None and any(i["code"] == "CONTENT_TOO_SHORT" for i in issues3)

        bad_kb = {**raw, "kb_code": "marketing"}
        doc4, issues4 = sanitize_kb_document(bad_kb)
        assert doc4 is None and any(i["code"] == "INVALID_KB_CODE" for i in issues4)

    def test_four_knowledge_files_have_expected_shape(self):
        files = {"ingredients.jsonl": 20, "scalp_hair.jsonl": 11, "regulation.jsonl": 10, "care_routine.jsonl": 12}
        all_uids = []
        for name, count in files.items():
            docs = _records(KB_DIR / name)
            assert len(docs) == count
            for d in docs:
                doc, issues = sanitize_kb_document(d)
                assert doc is not None and not has_errors(issues), (name, d.get("doc_uid"), issues)
                all_uids.append(doc["doc_uid"])
        assert len(all_uids) == len(set(all_uids))
