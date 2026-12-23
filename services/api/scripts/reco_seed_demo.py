"""一键初始化第四阶段演示环境：迁移 → 导入四大知识库 → 审核确认 → 发布 → 导入演示商品 → 审核确认 → 发布。

用法（在 services/api 目录）：
    ../../.venv/Scripts/python.exe scripts/reco_seed_demo.py
    ../../.venv/Scripts/python.exe scripts/reco_seed_demo.py --product-tag demo-products-2026.12-v2

说明：仅做增量建表与新增版本，不删除已有数据；重复执行相同版本标签时幂等跳过。
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

SERVICE_DIR = Path(__file__).resolve().parents[1]
if str(SERVICE_DIR) not in sys.path:
    sys.path.insert(0, str(SERVICE_DIR))

from app.recommendation.config import get_reco_settings  # noqa: E402
from app.recommendation.db import RecoDatabase  # noqa: E402
from app.recommendation.pipeline import PipelineService  # noqa: E402
from app.recommendation.utils import utcnow  # noqa: E402


def _ensure_published(pipeline: PipelineService, dataset_type: str, version_tag: str, reviewer: str) -> dict:
    existing = pipeline.repo.get_version_by_tag(dataset_type, version_tag)
    if existing and existing["status"] == "published" and existing["is_current"]:
        return {"version_tag": version_tag, "version_id": existing["id"], "status": "already_published"}
    if existing is None:
        if dataset_type == "knowledge":
            res = pipeline.import_knowledge([get_reco_settings().knowledge_dataset_dir], version_tag, actor="demo-seed", notes="第四阶段演示知识库数据集（项目组整理科普）")
        else:
            res = pipeline.import_products([get_reco_settings().demo_dataset_dir / "products.v1.jsonl"], version_tag, actor="demo-seed", notes="第四阶段独立演示商品数据集（synthetic_demo_dataset_v1，全部虚构）")
        version_id = res["version"]["id"]
    else:
        version_id = existing["id"]
    detail = pipeline.repo.get_version(version_id)
    assert detail is not None
    if detail["status"] in ("draft", "in_review"):
        pending = pipeline.review_queue(version_id, "pending")["summary"]["pending"]
        if pending:
            pipeline.apply_suggestions(version_id, reviewer=reviewer, note="演示初始化：按自动审核建议批量确认（审核人留痕）")
        pub = pipeline.publish(version_id, actor="demo-seed")
        return {"version_tag": version_tag, "version_id": version_id, "status": "published", "review_gate": pub.get("review_gate"), "index": {"index_version": pub["index"].get("index_version")}}
    return {"version_tag": version_tag, "version_id": version_id, "status": detail["status"]}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--product-tag", default="demo-products-2026.12-v1")
    parser.add_argument("--knowledge-tag", default="knowledge-2026.12-v1")
    parser.add_argument("--reviewer", default="demo-seed-reviewer")
    args = parser.parse_args()

    settings = get_reco_settings()
    db = RecoDatabase(settings.database_url)
    try:
        applied = db.apply_migrations(settings.migrations_dir)
        pipeline = PipelineService(db, settings)
        knowledge = _ensure_published(pipeline, "knowledge", args.knowledge_tag, args.reviewer)
        products = _ensure_published(pipeline, "product", args.product_tag, args.reviewer)
        pv = pipeline.repo.get_version(products["version_id"])
        kv = pipeline.repo.get_version(knowledge["version_id"])
        out = {
            "ok": True,
            "generated_at": utcnow().isoformat(),
            "migrations_applied_now": applied,
            "knowledge": knowledge,
            "product": products,
            "product_counts": pipeline.repo.product_counts(products["version_id"]),
            "knowledge_counts": pipeline.repo.kb_counts(knowledge["version_id"]),
            "product_version": pipeline._summary(pv) if pv else None,
            "knowledge_version": pipeline._summary(kv) if kv else None,
        }
        print(json.dumps(out, ensure_ascii=False, indent=2))
        return 0
    finally:
        db.dispose()


if __name__ == "__main__":
    raise SystemExit(main())
