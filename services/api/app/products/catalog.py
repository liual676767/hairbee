"""发小蜜 HairBee · 第十阶段：真实可追溯的候选商品目录（演示数据集）。

能力边界（必须在所有对外输出中保留）：
- 目录来自仓库内 `data/demo/recommendation/products.v1.jsonl`，是
  `synthetic_demo_dataset_v1` 合成演示数据：品牌、价格、商品名均为虚构，
  `purchase_url = null`，**不是真实在售商品**，也不得被描述为已核验的真实商品。
- 本模块提供确定性合规过滤（绝对化/医疗化违禁文案、特殊化妆品宣称缺少可核验
  注册信息）与目录快照校验，供推荐排序与评测的「商品真实性」维度使用。
- 模型（LLM）永远不产生商品条目；只允许使用本目录内通过过滤的候选。
"""
from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Any

from app.config import PROJECT_ROOT

DATA_FILE = PROJECT_ROOT / "data" / "demo" / "recommendation" / "products.v1.jsonl"
MANIFEST_FILE = PROJECT_ROOT / "data" / "demo" / "recommendation" / "DATASET_MANIFEST.json"

DEMO_PRODUCT_NOTICE = (
    "以下商品来自发小蜜合成演示数据集（虚构品牌、名称、价格与功效），仅用于展示推荐逻辑，"
    "不是真实在售商品，不构成购买建议；purchase_url 为空，不提供购买链接。"
)

# 绝对化 / 医疗化违禁文案（与《化妆品监督管理条例》及广告法常规禁用词一致的最小集合）
PROHIBITED_TERMS: tuple[str, ...] = (
    "根治",
    "治愈",
    "永久",
    "100%",
    "最有效",
    "第一名",
    "保证",
    "医用",
    "疗效",
    "药效",
    "生发",
    "再生",
    "治疗",
    "药到病除",
    "绝对",
)


@dataclass
class Catalog:
    version_tag: str
    data_source: str
    is_demo: bool
    products: list[dict[str, Any]] = field(default_factory=list)
    excluded: list[dict[str, Any]] = field(default_factory=list)
    manifest: dict[str, Any] = field(default_factory=dict)

    @property
    def all_products(self) -> list[dict[str, Any]]:
        return list(self.products) + [e["product"] for e in self.excluded]

    def by_uid(self) -> dict[str, dict[str, Any]]:
        return {str(p["product_uid"]): p for p in self.products}

    def excluded_by_uid(self) -> dict[str, list[str]]:
        return {str(e["product"]["product_uid"]): list(e["reasons"]) for e in self.excluded}

    def public_info(self) -> dict[str, Any]:
        return {
            "version_tag": self.version_tag,
            "data_source": self.data_source,
            "is_demo": self.is_demo,
            "total": len(self.products) + len(self.excluded),
            "approved_candidates": len(self.products),
            "excluded_by_compliance": len(self.excluded),
            "notice": DEMO_PRODUCT_NOTICE,
            "purchase_url_available": False,
            "verified_real_products": False,
        }


def compliance_issues(product: dict[str, Any]) -> list[str]:
    """确定性合规审核：返回阻断原因列表（空列表=可进入候选集）。"""
    issues: list[str] = []
    text = " ".join(
        str(product.get(k) or "") for k in ("name", "brand", "claim_text", "description")
    )
    for term in PROHIBITED_TERMS:
        if term in text:
            issues.append(f"PROHIBITED_TERM:{term}")
    claim_type = str(product.get("claim_type") or "ordinary")
    registration_no = str(product.get("registration_no") or "").strip()
    registration_status = str(product.get("registration_status") or "").strip()
    if claim_type == "special":
        # 特殊化妆品宣称必须有可核验注册编号，DEMO 占位符不算可核验
        if not registration_no or registration_no.upper().startswith("DEMO") or registration_status == "demo_placeholder":
            issues.append("SPECIAL_CLAIM_UNVERIFIED")
    ingredients = product.get("ingredients")
    if not isinstance(ingredients, list) or not ingredients:
        issues.append("INGREDIENTS_MISSING")
    price = product.get("price")
    if not isinstance(price, (int, float)) or isinstance(price, bool) or price < 0:
        issues.append("PRICE_INVALID")
    if not str(product.get("name") or "").strip():
        issues.append("NAME_MISSING")
    if product.get("purchase_url") not in (None, ""):
        # 演示数据不允许外链，避免被误当成真实购买入口
        if product.get("is_demo") is True:
            issues.append("DEMO_PURCHASE_URL_NOT_NULL")
    return issues


def _load_manifest() -> dict[str, Any]:
    try:
        return json.loads(MANIFEST_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


@lru_cache(maxsize=4)
def load_catalog(path: str | None = None) -> Catalog:
    """加载目录并执行确定性合规过滤；结果按路径缓存（目录是只读公共数据）。"""
    if os.getenv("APP_ENV", "").lower() == "production":
        return Catalog(version_tag="disabled", data_source="no_demo", is_demo=False)
    file_path = Path(path) if path else DATA_FILE
    manifest = _load_manifest()
    rows: list[dict[str, Any]] = []
    with file_path.open("r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    approved: list[dict[str, Any]] = []
    excluded: list[dict[str, Any]] = []
    seen: set[str] = set()
    for product in rows:
        uid = str(product.get("product_uid") or "")
        if not uid or uid in seen:
            excluded.append({"product": product, "reasons": ["DUPLICATE_OR_MISSING_UID"]})
            continue
        seen.add(uid)
        reasons = compliance_issues(product)
        if reasons:
            excluded.append({"product": product, "reasons": reasons})
        else:
            approved.append(product)
    return Catalog(
        version_tag=str(manifest.get("version_tag") or "demo-products-2026.12-v1"),
        data_source=str(manifest.get("data_source") or "synthetic_demo_dataset_v1"),
        is_demo=bool(manifest.get("is_demo", True)),
        products=approved,
        excluded=excluded,
        manifest=manifest,
    )
