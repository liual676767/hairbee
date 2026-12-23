"""数据清洗：字段归一化、成分解析、文本净化、内容哈希与 search_text 生成。

清洗只负责“把原始记录变为结构合法、可入库的干净记录”，并给出 issue 列表；
合规性判断（违禁词、特证、完整性评分）由 review.py 的自动审核规则负责。
"""
from __future__ import annotations

import re
from typing import Any

from .constants import (
    AGE_MIN_LABELS,
    CATEGORY_LABELS,
    CAUTION_LABELS,
    DEMO_DATA_SOURCE,
    DEMO_PRODUCT_NOTICE,
    EFFICACY_LABELS,
    FREE_FROM_LABELS,
    FRAGRANCE_LEVEL_LABELS,
    HAIR_TYPE_LABELS,
    IRRITATION_LABELS,
    KB_CODES,
    KB_LABELS,
    SCALP_LABELS,
    canonical_group_of,
)
from .utils import compact_text, normalize_text, parse_list, sha256_json, to_cents

ALLOWED_FRAGRANCE_LEVELS = tuple(FRAGRANCE_LEVEL_LABELS.keys())
ALLOWED_IRRITATION = tuple(IRRITATION_LABELS.keys())
ALLOWED_HAIR_TYPES = tuple(HAIR_TYPE_LABELS.keys())
ALLOWED_SCALP_TYPES = tuple(SCALP_LABELS.keys())
ALLOWED_EFFICACY = tuple(EFFICACY_LABELS.keys())
ALLOWED_FREE_FROM = tuple(FREE_FROM_LABELS.keys())
ALLOWED_CAUTIONS = tuple(CAUTION_LABELS.keys())
ALLOWED_ARTICLE_MIN_AGE = tuple(AGE_MIN_LABELS.keys()) + (0,)

_PRODUCT_UID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_\-]{2,63}$")
_DOC_UID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_\-]{2,79}$")

MAX_DESCRIPTION_CHARS = 1500
MAX_USAGE_CHARS = 800
MAX_CAUTIONS_CHARS = 800
MIN_KB_CONTENT_CHARS = 60


def _issue(code: str, severity: str, field: str, message: str) -> dict[str, str]:
    return {"code": code, "severity": severity, "field": field, "message": message}


def has_errors(issues: list[dict[str, str]]) -> bool:
    return any(i.get("severity") == "error" for i in issues)


def _slug_brand_code(brand: str) -> str:
    base = re.sub(r"[（(].*?[)）]", "", brand)
    base = re.sub(r"[^0-9A-Za-z]+", "-", base).strip("-").lower()
    if base:
        return base[:60]
    return "brand-" + sha256_json(brand)[:8]


def _parse_ingredient(item: Any) -> dict[str, Any] | None:
    """支持 dict / "INCI|显示名|功能1/功能2|key" / 纯字符串 INCI 三种形式。"""
    if isinstance(item, dict):
        inci = normalize_text(item.get("inci") or item.get("inci_name") or item.get("name") or "")
        if not inci:
            return None
        display = normalize_text(item.get("display") or item.get("display_name") or inci)
        functions = parse_list(item.get("functions") or item.get("function_tags") or [])
        safety_flags = parse_list(item.get("safety_flags") or [])
        is_key = bool(item.get("is_key_active", item.get("is_key", False)))
        note = compact_text(item.get("note") or "")
    elif isinstance(item, str):
        text = normalize_text(item)
        if not text:
            return None
        parts = [p.strip() for p in text.split("|")]
        inci = parts[0]
        display = parts[1] if len(parts) > 1 and parts[1] else inci
        functions = parse_list(parts[2].replace("/", "、")) if len(parts) > 2 and parts[2] else []
        is_key = len(parts) > 3 and parts[3].strip().lower() in {"1", "key", "true", "y", "核心"}
        safety_flags = []
        note = ""
    else:
        return None
    return {
        "inci_name": inci[:160],
        "display_name": display[:160],
        "canonical_group": canonical_group_of(inci),
        "functions": functions[:6],
        "safety_flags": safety_flags[:6],
        "is_key_active": is_key,
        "note": note[:200],
    }


def parse_ingredient_list(value: Any) -> list[dict[str, Any]]:
    """把原始成分字段（list 或分隔字符串）解析为有序成分对象列表，按 INCI 去重。"""
    if value is None:
        return []
    items = value if isinstance(value, (list, tuple)) else re.split(r"[、,，;；\n]+", str(value))
    out: list[dict[str, Any]] = []
    seen: set[str] = set()
    for item in items:
        parsed = _parse_ingredient(item)
        if not parsed:
            continue
        key = parsed["inci_name"].lower()
        if key in seen:
            continue
        seen.add(key)
        out.append(parsed)
    return out


def build_product_search_text(product: dict[str, Any]) -> str:
    """用于词法检索（pg_trgm / tsvector）的商品文档文本。"""
    parts: list[str] = [
        product["name"],
        product["brand"],
        CATEGORY_LABELS.get(product["category"], product["category"]),
    ]
    parts.append("适合头皮：" + "、".join(SCALP_LABELS.get(t, t) for t in product["target_scalp_types"]))
    parts.append("适合发质：" + "、".join(HAIR_TYPE_LABELS.get(t, t) for t in product["target_hair_types"]))
    parts.append("功效：" + "、".join(EFFICACY_LABELS.get(t, t) for t in product["efficacy_tags"]))
    if product["free_from"]:
        parts.append("不含：" + "、".join(FREE_FROM_LABELS.get(t, t) for t in product["free_from"]))
    parts.append("香精等级：" + FRAGRANCE_LEVEL_LABELS.get(product["fragrance_level"], product["fragrance_level"]))
    key_ingredients = [i for i in product["ingredients"] if i["is_key_active"]]
    if key_ingredients:
        parts.append(
            "核心成分："
            + "、".join(f"{i['display_name']}（{'/'.join(i['functions'])}）" if i["functions"] else i["display_name"] for i in key_ingredients)
        )
    all_names = "、".join(i["display_name"] for i in product["ingredients"])
    parts.append("成分表：" + all_names)
    if product.get("claim_text"):
        parts.append("功效说明：" + product["claim_text"])
    if product.get("description"):
        parts.append(product["description"])
    if product.get("usage"):
        parts.append("使用方法：" + product["usage"])
    if product.get("cautions"):
        parts.append("注意事项：" + product["cautions"])
    return compact_text(" ".join(p for p in parts if p))


def sanitize_product(raw: dict[str, Any], *, source: str = "upload") -> tuple[dict[str, Any] | None, list[dict[str, str]]]:
    issues: list[dict[str, str]] = []
    if not isinstance(raw, dict):
        return None, [_issue("INVALID_RECORD", "error", "$", "记录不是 JSON 对象")]

    product_uid = normalize_text(raw.get("product_uid") or raw.get("sku") or raw.get("id") or "")
    if not _PRODUCT_UID_RE.match(product_uid):
        issues.append(_issue("INVALID_PRODUCT_UID", "error", "product_uid", "product_uid 缺失或格式非法（3–64 位字母数字/_/-）"))

    name = compact_text(raw.get("name") or "")
    if not name:
        issues.append(_issue("MISSING_NAME", "error", "name", "商品名称不能为空"))
    elif len(name) > 200:
        issues.append(_issue("NAME_TOO_LONG", "error", "name", "商品名称超过 200 字符"))

    brand = compact_text(raw.get("brand") or "")
    if not brand:
        issues.append(_issue("MISSING_BRAND", "error", "brand", "品牌不能为空"))

    brand_code = compact_text(raw.get("brand_code") or "") or (_slug_brand_code(brand) if brand else "")
    brand_code = re.sub(r"[^0-9a-z\-]+", "-", brand_code.lower()).strip("-")[:60]

    category = normalize_text(raw.get("category") or "").lower()
    if category not in CATEGORY_LABELS:
        issues.append(_issue("INVALID_CATEGORY", "error", "category", f"category 必须为 {sorted(CATEGORY_LABELS)} 之一"))

    try:
        price_cents = to_cents(raw.get("price", raw.get("price_yuan")))
    except ValueError as exc:
        price_cents = None
        issues.append(_issue("INVALID_PRICE", "error", "price", str(exc)))

    net_content_raw = raw.get("net_content_ml")
    net_content_ml: int | None = None
    if net_content_raw is not None and net_content_raw != "":
        try:
            net_content_ml = int(net_content_raw)
            if net_content_ml <= 0 or net_content_ml > 100000:
                raise ValueError
        except (TypeError, ValueError):
            issues.append(_issue("INVALID_NET_CONTENT", "error", "net_content_ml", "净含量必须为正整数（毫升）"))

    ingredients = parse_ingredient_list(raw.get("ingredients"))
    if not ingredients:
        issues.append(_issue("MISSING_INGREDIENTS", "error", "ingredients", "成分表不能为空"))

    def _pick_list(field: str, allowed: tuple[str, ...], allow_empty: bool = True) -> list[str]:
        values = parse_list(raw.get(field))
        valid: list[str] = []
        for v in values:
            key = v.lower() if field in {"free_from"} else v
            if key in allowed:
                if key not in valid:
                    valid.append(key)
            else:
                issues.append(_issue("UNKNOWN_VOCAB_VALUE", "warning", field, f"{field} 含未收录取值 {v!r}，已忽略"))
        if not valid and not allow_empty:
            issues.append(_issue("EMPTY_REQUIRED_LIST", "error", field, f"{field} 不能为空"))
        return valid

    target_hair_types = _pick_list("target_hair_types", ALLOWED_HAIR_TYPES, allow_empty=False)
    target_scalp_types = _pick_list("target_scalp_types", ALLOWED_SCALP_TYPES, allow_empty=False)
    efficacy_tags = _pick_list("efficacy_tags", ALLOWED_EFFICACY, allow_empty=False)
    free_from = _pick_list("free_from", ALLOWED_FREE_FROM)
    cautions_tags = _pick_list("cautions_tags", ALLOWED_CAUTIONS)

    fragrance_level = normalize_text(raw.get("fragrance_level") or "none").lower()
    if fragrance_level not in ALLOWED_FRAGRANCE_LEVELS:
        issues.append(_issue("INVALID_FRAGRANCE_LEVEL", "error", "fragrance_level", f"fragrance_level 非法：{fragrance_level!r}"))
        fragrance_level = "none"

    irritation_risk = normalize_text(raw.get("irritation_risk") or "medium").lower()
    if irritation_risk not in ALLOWED_IRRITATION:
        issues.append(_issue("INVALID_IRRITATION_RISK", "error", "irritation_risk", f"irritation_risk 非法：{irritation_risk!r}"))
        irritation_risk = "medium"

    ph_value_raw = raw.get("ph_value")
    ph_value: float | None = None
    if ph_value_raw is not None and ph_value_raw != "":
        try:
            ph_value = round(float(ph_value_raw), 2)
            if not 3.0 <= ph_value <= 9.0:
                raise ValueError
        except (TypeError, ValueError):
            issues.append(_issue("INVALID_PH", "error", "ph_value", "pH 必须为 3.0–9.0 的数值"))
            ph_value = None

    claim_type = normalize_text(raw.get("claim_type") or "ordinary").lower()
    if claim_type not in {"ordinary", "special"}:
        issues.append(_issue("INVALID_CLAIM_TYPE", "error", "claim_type", "claim_type 必须为 ordinary 或 special"))
        claim_type = "ordinary"

    age_min_raw = raw.get("age_min", 12)
    try:
        age_min = int(age_min_raw)
        if not 0 <= age_min <= 18:
            raise ValueError
    except (TypeError, ValueError):
        issues.append(_issue("INVALID_AGE_MIN", "error", "age_min", "age_min 必须为 0–18 的整数"))
        age_min = 12

    data_source = compact_text(raw.get("data_source") or DEMO_DATA_SOURCE)
    is_demo_raw = raw.get("is_demo")
    if is_demo_raw is None:
        is_demo = not data_source.startswith("verified")
    else:
        is_demo = bool(is_demo_raw)

    purchase_url = normalize_text(raw.get("purchase_url") or "")
    if purchase_url:
        if is_demo:
            issues.append(
                _issue(
                    "PURCHASE_URL_NOT_ALLOWED_FOR_DEMO",
                    "error",
                    "purchase_url",
                    "演示商品禁止携带购买链接（禁止生成未经验证的真实购买链接）",
                )
            )
        else:
            issues.append(
                _issue(
                    "PURCHASE_URL_UNVERIFIED",
                    "error",
                    "purchase_url",
                    "本阶段不接受未接入官方核验源的购买链接",
                )
            )
    purchase_url = None

    def _clean_long(field: str, limit: int, required: bool = False) -> str:
        text = normalize_text(raw.get(field) or "")
        if required and not text:
            issues.append(_issue(f"MISSING_{field.upper()}", "error", field, f"{field} 不能为空"))
        if len(text) > limit:
            issues.append(_issue("TEXT_TRUNCATED", "warning", field, f"{field} 超过 {limit} 字符，已截断"))
            text = text[:limit].rstrip()
        return text

    description = _clean_long("description", MAX_DESCRIPTION_CHARS, required=True)
    usage = _clean_long("usage", MAX_USAGE_CHARS)
    cautions = _clean_long("cautions", MAX_CAUTIONS_CHARS)
    claim_text = compact_text(raw.get("claim_text") or "")[:600]

    if has_errors(issues):
        return None, issues

    product: dict[str, Any] = {
        "product_uid": product_uid,
        "name": name,
        "brand": brand,
        "brand_code": brand_code,
        "category": category,
        "price_cents": price_cents,
        "net_content_ml": net_content_ml,
        "target_hair_types": target_hair_types,
        "target_scalp_types": target_scalp_types,
        "efficacy_tags": efficacy_tags,
        "free_from": free_from,
        "fragrance_level": fragrance_level,
        "ph_value": ph_value,
        "irritation_risk": irritation_risk,
        "cautions_tags": cautions_tags,
        "claim_type": claim_type,
        "claim_text": claim_text,
        "registration_no": compact_text(raw.get("registration_no") or "") or None,
        "registration_status": compact_text(raw.get("registration_status") or "demo_placeholder"),
        "age_min": age_min,
        "usage": usage,
        "cautions": cautions,
        "description": description,
        "is_demo": is_demo,
        "data_source": data_source,
        "demo_notice": DEMO_PRODUCT_NOTICE if is_demo else compact_text(raw.get("demo_notice") or ""),
        "purchase_url": purchase_url,
        "ingredients": ingredients,
    }
    product["content_hash"] = sha256_json(
        {k: v for k, v in product.items() if k != "demo_notice"}
    )
    product["search_text"] = build_product_search_text(product)
    return product, issues


def sanitize_kb_document(raw: dict[str, Any], *, source: str = "upload") -> tuple[dict[str, Any] | None, list[dict[str, str]]]:
    issues: list[dict[str, str]] = []
    if not isinstance(raw, dict):
        return None, [_issue("INVALID_RECORD", "error", "$", "记录不是 JSON 对象")]

    doc_uid = normalize_text(raw.get("doc_uid") or raw.get("id") or "")
    if not _DOC_UID_RE.match(doc_uid):
        issues.append(_issue("INVALID_DOC_UID", "error", "doc_uid", "doc_uid 缺失或格式非法"))

    kb_code = normalize_text(raw.get("kb_code") or "").lower()
    if kb_code not in KB_CODES:
        issues.append(_issue("INVALID_KB_CODE", "error", "kb_code", f"kb_code 必须为 {list(KB_CODES)} 之一"))

    title = compact_text(raw.get("title") or "")
    if not title:
        issues.append(_issue("MISSING_TITLE", "error", "title", "知识文档标题不能为空"))
    elif len(title) > 200:
        issues.append(_issue("TITLE_TOO_LONG", "error", "title", "知识文档标题超过 200 字符"))

    content = normalize_text(raw.get("content") or "")
    if len(content) < MIN_KB_CONTENT_CHARS:
        issues.append(_issue("CONTENT_TOO_SHORT", "error", "content", f"知识文档正文少于 {MIN_KB_CONTENT_CHARS} 字符"))

    citation = compact_text(raw.get("source_citation") or "")
    if not citation:
        issues.append(_issue("MISSING_SOURCE_CITATION", "error", "source_citation", "知识文档必须注明来源/依据"))

    if has_errors(issues):
        return None, issues

    tags = [compact_text(t) for t in parse_list(raw.get("tags"))][:16]
    doc: dict[str, Any] = {
        "doc_uid": doc_uid,
        "kb_code": kb_code,
        "title": title,
        "section": compact_text(raw.get("section") or "")[:120],
        "tags": tags,
        "content": content,
        "source_type": compact_text(raw.get("source_type") or "curated_general_knowledge")[:40],
        "source_citation": citation[:500],
        "content_origin": compact_text(raw.get("content_origin") or "project_curated")[:60],
        "verification_note": compact_text(
            raw.get("verification_note")
            or "通用科普整理，仅用于护理知识检索与推荐解释，不替代医生诊断或法规原文。"
        )[:500],
        "is_demo": bool(raw.get("is_demo", False)),
        "metadata": raw.get("metadata") if isinstance(raw.get("metadata"), dict) else {},
    }
    doc["content_hash"] = sha256_json(
        {k: doc[k] for k in ("doc_uid", "kb_code", "title", "section", "content", "source_citation")}
    )
    return doc, issues


def build_chunk_search_text(kb_label: str, title: str, section_path: str, tags: list[str], content: str) -> str:
    return compact_text(f"{kb_label} {title} {section_path} {' '.join(tags)} {content}")
