"""内容审核：自动规则检查 + 人工/批量审核决策 + 发布门禁。

自动规则只给出 `suggested_decision` 与 `issues`，最终决策必须由审核人（reviewer）显式落库；
`bulk_apply_suggestions` 仅用于演示/测试环境由指定审核人批量确认建议，仍会记录 reviewer 身份。
"""
from __future__ import annotations

import json
from typing import Any

from sqlalchemy import text

from .constants import (
    FREE_FROM_LABELS,
    INGREDIENT_GROUPS,
    PROHIBITED_CLAIM_TERMS,
    SPECIAL_CLAIM_KEYWORDS,
)
from .db import RecoDatabase
from .errors import RecoConflictError, RecoNotFoundError, RecoPublishBlockedError, RecoValidationError
from .utils import utcnow

ERROR = "error"
WARNING = "warning"

REVIEW_DECISIONS = ("approved", "rejected", "needs_changes")


def _issue(code: str, severity: str, message: str, field: str = "") -> dict[str, str]:
    return {"code": code, "severity": severity, "field": field, "message": message}


def _ingredient_groups(product: dict[str, Any]) -> set[str]:
    return {i["canonical_group"] for i in product["ingredients"] if i.get("canonical_group")}


def auto_check_product(product: dict[str, Any]) -> dict[str, Any]:
    """商品自动审核规则。返回 {suggested_decision, issues, checks}。"""
    issues: list[dict[str, str]] = []
    claim_texts = {
        "name": product.get("name", ""),
        "claim_text": product.get("claim_text", ""),
        "description": product.get("description", ""),
    }
    combined_claim = " ".join(claim_texts.values())

    # 1) 广告法/化妆品禁用词
    hits = [t for t in PROHIBITED_CLAIM_TERMS if t in combined_claim]
    if hits:
        issues.append(
            _issue(
                "PROHIBITED_ADVERTISING_TERM",
                ERROR,
                "功效文案包含禁用/绝对化用语：" + "、".join(hits),
                "claim_text/description",
            )
        )

    # 2) 特殊化妆品宣称与注册信息
    special_hits = [k for k in SPECIAL_CLAIM_KEYWORDS if k in combined_claim]
    if product.get("claim_type") == "special":
        if product.get("registration_status") != "verified" or not product.get("registration_no"):
            issues.append(
                _issue(
                    "SPECIAL_CLAIM_UNVERIFIED",
                    ERROR,
                    "特殊化妆品宣称（如防脱）缺少可核验的注册信息；演示占位编号不得作为真实功效依据，审核不予通过",
                    "claim_type",
                )
            )
    elif special_hits:
        issues.append(
            _issue(
                "SPECIAL_CLAIM_KEYWORD_MISMATCH",
                ERROR,
                "文案出现特殊化妆品宣称关键词（" + "、".join(special_hits) + "）但 claim_type 为普通化妆品，需修正分类或删除宣称",
                "claim_text/description",
            )
        )

    # 3) 演示商品禁止购买链接
    if product.get("is_demo") and product.get("purchase_url"):
        issues.append(_issue("DEMO_PRODUCT_HAS_PURCHASE_URL", ERROR, "演示商品禁止携带购买链接", "purchase_url"))

    # 4) free-from 声明与成分表一致性
    groups = _ingredient_groups(product)
    free_from = set(product.get("free_from") or [])
    contradictions: list[str] = []
    for flag in free_from:
        if flag in ("fragrance",) and ("fragrance" in groups):
            contradictions.append(FREE_FROM_LABELS.get(flag, flag))
        elif flag == "silicone" and "silicone" in groups:
            contradictions.append(FREE_FROM_LABELS.get(flag, flag))
        elif flag == "sulfate" and "sulfate" in groups:
            contradictions.append(FREE_FROM_LABELS.get(flag, flag))
        elif flag == "alcohol" and "alcohol" in groups:
            contradictions.append(FREE_FROM_LABELS.get(flag, flag))
        elif flag == "paraben" and "paraben" in groups:
            contradictions.append(FREE_FROM_LABELS.get(flag, flag))
        elif flag == "essential_oil" and "essential_oil" in groups:
            contradictions.append(FREE_FROM_LABELS.get(flag, flag))
    if contradictions:
        issues.append(
            _issue(
                "FREE_FROM_CONTRADICTION",
                ERROR,
                "free_from 声明与成分表矛盾：" + "、".join(contradictions),
                "free_from",
            )
        )
    fragrance_level = product.get("fragrance_level")
    if fragrance_level == "none" and "fragrance" in groups:
        issues.append(_issue("FRAGRANCE_LEVEL_CONTRADICTION", ERROR, "fragrance_level=none 但成分表含香精/香料", "fragrance_level"))

    # 5) 数据完整性（仅警告，不阻断）
    key_count = sum(1 for i in product["ingredients"] if i.get("is_key_active"))
    if key_count == 0:
        issues.append(_issue("NO_KEY_INGREDIENT", WARNING, "未标注核心活性成分（is_key_active），解释与评分依据会减少", "ingredients"))
    if len(product["ingredients"]) < 5:
        issues.append(_issue("INCOMPLETE_INGREDIENT_LIST", WARNING, "成分表条目少于 5 项，可能不完整", "ingredients"))
    if not product.get("usage"):
        issues.append(_issue("MISSING_USAGE", WARNING, "缺少使用方法", "usage"))
    if not product.get("cautions"):
        issues.append(_issue("MISSING_CAUTIONS", WARNING, "缺少注意事项", "cautions"))

    # 6) 成分组覆盖核对（便于审计）
    checks = {
        "claim_terms_scanned": len(PROHIBITED_CLAIM_TERMS),
        "special_keywords_found": special_hits,
        "ingredient_groups": sorted(groups),
        "key_ingredient_count": key_count,
        "ingredient_count": len(product["ingredients"]),
    }

    errors = [i for i in issues if i["severity"] == ERROR]
    if any(i["code"] in {"PROHIBITED_ADVERTISING_TERM", "SPECIAL_CLAIM_UNVERIFIED", "DEMO_PRODUCT_HAS_PURCHASE_URL"} for i in errors):
        suggested = "rejected"
    elif errors:
        suggested = "needs_changes"
    else:
        suggested = "approved"
    return {"suggested_decision": suggested, "issues": issues, "checks": checks}


def auto_check_kb_document(doc: dict[str, Any], chunks: list[dict[str, Any]]) -> dict[str, Any]:
    issues: list[dict[str, str]] = []
    if not chunks:
        issues.append(_issue("NO_CHUNKS", ERROR, "文档未生成任何分块", "content"))
    if not doc.get("source_citation"):
        issues.append(_issue("MISSING_SOURCE_CITATION", ERROR, "缺少来源依据", "source_citation"))
    if not doc.get("tags"):
        issues.append(_issue("NO_TAGS", WARNING, "文档未设置标签，词法召回主要依赖正文", "tags"))
    if len(doc.get("content", "")) < 80:
        issues.append(_issue("SHORT_CONTENT", WARNING, "正文少于 80 字符，信息量偏低", "content"))
    errors = [i for i in issues if i["severity"] == ERROR]
    suggested = "needs_changes" if errors else "approved"
    checks = {
        "chunk_count": len(chunks),
        "content_chars": len(doc.get("content", "")),
        "kb_code": doc.get("kb_code"),
        "is_demo": bool(doc.get("is_demo", False)),
        "citation_present": bool(doc.get("source_citation")),
    }
    return {"suggested_decision": suggested, "issues": issues, "checks": checks}


# ---------------------------------------------------------------------------
# 审核记录读取与决策
# ---------------------------------------------------------------------------
def list_review_records(db: RecoDatabase, version_id: int, decision: str | None = None) -> list[dict[str, Any]]:
    sql = "SELECT * FROM reco_review_records WHERE dataset_version_id = :v"
    params: dict[str, Any] = {"v": version_id}
    if decision:
        sql += " AND decision = :d"
        params["d"] = decision
    sql += " ORDER BY target_type, target_uid"
    with db.engine.connect() as conn:
        rows = conn.execute(text(sql), params).mappings().all()
    return [
        {
            "id": int(r["id"]),
            "dataset_version_id": r["dataset_version_id"],
            "target_type": r["target_type"],
            "target_ref": r["target_ref"],
            "target_uid": r["target_uid"],
            "target_label": r["target_label"],
            "decision": r["decision"],
            "suggested_decision": r["suggested_decision"],
            "auto_checks": dict(r["auto_checks"] or {}),
            "issues": list(r["issues"] or []),
            "reviewer": r["reviewer"],
            "review_note": r["review_note"],
            "created_at": r["created_at"].isoformat() if r["created_at"] else None,
            "decided_at": r["decided_at"].isoformat() if r["decided_at"] else None,
        }
        for r in rows
    ]


def review_summary(db: RecoDatabase, version_id: int) -> dict[str, Any]:
    with db.engine.connect() as conn:
        rows = conn.execute(
            text(
                "SELECT decision, COUNT(*)::int AS n FROM reco_review_records WHERE dataset_version_id = :v GROUP BY decision"
            ),
            {"v": version_id},
        ).mappings().all()
        by_suggestion = conn.execute(
            text(
                "SELECT suggested_decision, COUNT(*)::int AS n FROM reco_review_records WHERE dataset_version_id = :v "
                "GROUP BY suggested_decision"
            ),
            {"v": version_id},
        ).mappings().all()
    by_decision = {r["decision"]: r["n"] for r in rows}
    return {
        "by_decision": by_decision,
        "by_suggestion": {r["suggested_decision"]: r["n"] for r in by_suggestion},
        "pending": by_decision.get("pending", 0),
        "total": sum(by_decision.values()),
    }


def _apply_target_status(conn, record: dict[str, Any], decision: str) -> None:
    if record["target_type"] == "product":
        conn.execute(
            text("UPDATE reco_products SET review_status = :d, is_active = :a, updated_at = now() WHERE id::text = :ref"),
            {"d": decision, "a": decision == "approved", "ref": record["target_ref"]},
        )
    elif record["target_type"] == "kb_document":
        conn.execute(
            text("UPDATE reco_kb_documents SET review_status = :d, is_active = :a, updated_at = now() WHERE id::text = :ref"),
            {"d": decision, "a": decision == "approved", "ref": record["target_ref"]},
        )
        conn.execute(
            text("UPDATE reco_kb_chunks SET review_status = :d, is_active = :a WHERE document_id = CAST(:ref AS bigint)"),
            {"d": decision, "a": decision == "approved", "ref": record["target_ref"]},
        )


def _get_version_for_update(conn, version_id: int) -> dict[str, Any]:
    row = conn.execute(
        text("SELECT * FROM reco_dataset_versions WHERE id = :id FOR UPDATE"), {"id": version_id}
    ).mappings().first()
    if not row:
        raise RecoNotFoundError(f"数据集版本不存在：{version_id}", "RECO_DATASET_NOT_FOUND")
    return dict(row)


def decide(db: RecoDatabase, record_id: int, decision: str, reviewer: str, note: str = "") -> dict[str, Any]:
    if decision not in REVIEW_DECISIONS:
        raise RecoValidationError(f"decision 必须为 {REVIEW_DECISIONS} 之一", "RECO_REVIEW_DECISION_INVALID")
    if not reviewer or not reviewer.strip():
        raise RecoValidationError("审核人 reviewer 不能为空", "RECO_REVIEWER_REQUIRED")
    with db.engine.begin() as conn:
        row = conn.execute(
            text("SELECT * FROM reco_review_records WHERE id = :id FOR UPDATE"), {"id": record_id}
        ).mappings().first()
        if not row:
            raise RecoNotFoundError(f"审核记录不存在：{record_id}", "RECO_REVIEW_NOT_FOUND")
        record = dict(row)
        version = _get_version_for_update(conn, record["dataset_version_id"])
        if version["status"] not in ("draft", "in_review"):
            raise RecoConflictError(
                f"版本 {version['version_tag']} 当前状态为 {version['status']}，不可再修改审核结论",
                "RECO_VERSION_LOCKED",
            )
        conn.execute(
            text(
                "UPDATE reco_review_records SET decision = :d, reviewer = :r, review_note = :n, decided_at = :t WHERE id = :id"
            ),
            {"d": decision, "r": reviewer.strip()[:80], "n": (note or "")[:1000], "t": utcnow(), "id": record_id},
        )
        _apply_target_status(conn, record, decision)
        if version["status"] == "draft":
            conn.execute(
                text("UPDATE reco_dataset_versions SET status = 'in_review', updated_at = now() WHERE id = :id"),
                {"id": version["id"]},
            )
    return {
        "record_id": record_id,
        "target_type": record["target_type"],
        "target_uid": record["target_uid"],
        "decision": decision,
        "reviewer": reviewer.strip(),
        "review_note": note,
    }


def apply_suggestions(db: RecoDatabase, version_id: int, reviewer: str, note: str = "按自动审核建议批量确认") -> dict[str, Any]:
    """把指定版本中所有 pending 记录按 suggested_decision 落库（记录 reviewer 身份）。"""
    if not reviewer or not reviewer.strip():
        raise RecoValidationError("审核人 reviewer 不能为空", "RECO_REVIEWER_REQUIRED")
    with db.engine.begin() as conn:
        version = _get_version_for_update(conn, version_id)
        if version["status"] not in ("draft", "in_review"):
            raise RecoConflictError("当前版本状态不可审核", "RECO_VERSION_LOCKED")
        records = [
            dict(r)
            for r in conn.execute(
                text("SELECT * FROM reco_review_records WHERE dataset_version_id = :v AND decision = 'pending' FOR UPDATE"),
                {"v": version_id},
            ).mappings().all()
        ]
        counts: dict[str, int] = {}
        for rec in records:
            decision = rec["suggested_decision"]
            conn.execute(
                text(
                    "UPDATE reco_review_records SET decision = :d, reviewer = :r, review_note = :n, decided_at = :t WHERE id = :id"
                ),
                {"d": decision, "r": reviewer.strip()[:80], "n": note[:1000], "t": utcnow(), "id": rec["id"]},
            )
            _apply_target_status(conn, rec, decision)
            counts[decision] = counts.get(decision, 0) + 1
        conn.execute(
            text(
                "UPDATE reco_dataset_versions SET status = 'in_review', reviewed_by = :r, reviewed_at = :t, updated_at = now() "
                "WHERE id = :id"
            ),
            {"r": reviewer.strip()[:80], "t": utcnow(), "id": version_id},
        )
    return {"version_id": version_id, "applied": len(records), "by_decision": counts, "reviewer": reviewer.strip()}


def publish_gate(conn, version_id: int) -> dict[str, Any]:
    summary_rows = conn.execute(
        text(
            "SELECT decision, COUNT(*)::int AS n FROM reco_review_records WHERE dataset_version_id = :v GROUP BY decision"
        ),
        {"v": version_id},
    ).mappings().all()
    by_decision = {r["decision"]: r["n"] for r in summary_rows}
    pending = by_decision.get("pending", 0)
    approved = by_decision.get("approved", 0)
    if pending > 0:
        raise RecoPublishBlockedError(
            f"仍有 {pending} 条记录待审核（pending），完成审核后才能发布",
            {"pending": pending, "by_decision": by_decision},
        )
    if approved <= 0:
        raise RecoPublishBlockedError("没有任何审核通过的记录，无法发布", {"by_decision": by_decision})
    return {"by_decision": by_decision, "approved": approved}
