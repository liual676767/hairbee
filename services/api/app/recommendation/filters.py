"""硬性规则过滤（Hard Filter）：在召回之前把不满足安全/合规/预算/成分排除条件的商品剔除。

每条剔除都带结构化 reason（code / message / detail），完整写入 trace，保证推荐结果可解释、可审计。
重要：推荐只可能来自商品数据库中「当前已发布版本 + 审核通过 + is_active」的记录，
过滤层再叠加用户约束与合规门禁，任何情况下都不会生成数据库之外的商品。
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from .constants import (
    CAUTION_LABELS,
    MEDICAL_REFERRAL_NOTICE,
    SPECIAL_POPULATION_NOTICE,
    WARNING_SIGN_LABELS,
    group_label,
)
from .schemas import RecommendationOptions, UserProfile
from .utils import normalize_key


def resolve_ingredient_term(term: str) -> dict[str, Any]:
    """把用户输入（俗称/INCI/英文）解析为标准化匹配条件。"""
    from .constants import INGREDIENT_GROUPS  # 局部导入避免循环

    normalized = normalize_key(term)
    group_key: str | None = None
    for key, group in INGREDIENT_GROUPS.items():
        candidates = [key, group["label"], *group["synonyms"], *group["members"]]  # type: ignore[list-item]
        if any(normalized == normalize_key(str(c)) for c in candidates):
            group_key = key
            break
    return {
        "raw": term,
        "normalized": normalized,
        "group": group_key,
        "label": group_label(group_key) if group_key else term,
    }


def _ingredient_matches(ingredient: dict[str, Any], term: dict[str, Any]) -> bool:
    if term["group"] and ingredient.get("canonical_group") == term["group"]:
        return True
    norm = term["normalized"]
    if not norm:
        return False
    return norm in normalize_key(ingredient.get("inci_name", "")) or norm in normalize_key(ingredient.get("display_name", ""))


@dataclass
class FilterOutcome:
    allowed: list[dict[str, Any]] = field(default_factory=list)
    exclusions: list[dict[str, Any]] = field(default_factory=list)
    by_reason: dict[str, int] = field(default_factory=dict)
    total_approved: int = 0
    user_terms: list[dict[str, Any]] = field(default_factory=list)
    auto_terms: list[dict[str, Any]] = field(default_factory=list)
    medical_referral: bool = False
    notices: list[str] = field(default_factory=list)
    budget: dict[str, Any] = field(default_factory=dict)
    flags: dict[str, Any] = field(default_factory=dict)

    def ids(self) -> list[str]:
        return [p["id"] for p in self.allowed]

    def to_trace(self) -> dict[str, Any]:
        return {
            "total_approved": self.total_approved,
            "allowed": len(self.allowed),
            "excluded": len(self.exclusions),
            "by_reason": dict(sorted(self.by_reason.items(), key=lambda kv: (-kv[1], kv[0]))),
            "effective_exclusions": {
                "user_terms": self.user_terms,
                "auto_terms": self.auto_terms,
            },
            "budget": self.budget,
            "conditions": self.flags,
            "medical_referral": self.medical_referral,
            "exclusions": self.exclusions,
        }


def _add_reason(reasons: list[dict[str, Any]], code: str, message: str, **detail: Any) -> None:
    reasons.append({"code": code, "message": message, "detail": detail})


def evaluate_filters(
    products: list[dict[str, Any]],
    profile: UserProfile,
    options: RecommendationOptions,
    *,
    settings: Any | None = None,
) -> FilterOutcome:
    outcome = FilterOutcome(total_approved=len(products))
    conditions = {c for c in (profile.special_conditions or []) if c and c != "none"}
    warnings = {w for w in (profile.warning_signs or []) if w and w != "none"}
    pregnancy_related = bool(conditions & {"pregnancy", "breastfeeding"})
    scalp_injury = "recent_scalp_injury" in conditions or "open_wounds" in warnings
    medical_referral = bool(warnings)
    outcome.medical_referral = medical_referral

    if medical_referral:
        outcome.notices.append(MEDICAL_REFERRAL_NOTICE)
    if conditions & {"pregnancy", "breastfeeding", "recent_scalp_injury", "known_allergy"}:
        outcome.notices.append(SPECIAL_POPULATION_NOTICE)

    # ---- 有效成分排除项：用户显式排除 + 特殊人群自动保守规则 ----
    user_terms: list[dict[str, Any]] = []
    for term in profile.excluded_ingredients or []:
        resolved = resolve_ingredient_term(term)
        if resolved["normalized"]:
            user_terms.append({**resolved, "source": "user"})
    auto_terms: list[dict[str, Any]] = []
    if pregnancy_related:
        for term in ("水杨酸", "酮康唑"):
            auto_terms.append({**resolve_ingredient_term(term), "source": "auto_pregnancy_conservative"})
    if scalp_injury:
        auto_terms.append({**resolve_ingredient_term("水杨酸"), "source": "auto_scalp_injury"})
    outcome.user_terms = user_terms
    outcome.auto_terms = auto_terms
    all_terms = user_terms + auto_terms

    budget_max_cents = int(round(profile.budget_max * 100)) if profile.budget_max is not None else None
    budget_min_cents = int(round(profile.budget_min * 100)) if profile.budget_min is not None else None
    budget_mode = options.budget_mode
    outcome.budget = {
        "min_cents": budget_min_cents,
        "max_cents": budget_max_cents,
        "min_yuan": profile.budget_min,
        "max_yuan": profile.budget_max,
        "mode": budget_mode,
        "rule": "strict：超过预算上限的商品被硬性排除；flexible：保留并扣分（见 price_fit 维度）",
    }

    age_under_18 = profile.age_range == "under_18"
    excluded_brand_norms = {normalize_key(b) for b in (profile.excluded_brands or []) if normalize_key(b)}
    excluded_categories = {c.strip().lower() for c in (profile.excluded_categories or []) if c.strip()}
    sensitivity = (profile.scalp_sensitivity or "").lower()
    fragrance_pref = (profile.fragrance_preference or "no_preference").lower()

    outcome.flags = {
        "age_range": profile.age_range,
        "under_18": age_under_18,
        "pregnancy_related": pregnancy_related,
        "scalp_injury": scalp_injury,
        "medical_referral": medical_referral,
        "warning_signs": sorted(warnings),
        "sensitivity": sensitivity or None,
        "fragrance_preference": fragrance_pref,
    }

    for product in products:
        reasons: list[dict[str, Any]] = []

        # 1) 合规/审核门禁（理论上商品查询已过滤，此处二次防御）
        if product.get("review_status") != "approved" or not product.get("is_active"):
            _add_reason(reasons, "NOT_APPROVED", "商品未通过审核或未上架，不得进入推荐")
        if product.get("claim_type") == "special" and product.get("registration_status") != "verified":
            _add_reason(
                reasons,
                "SPECIAL_CLAIM_UNVERIFIED",
                "特殊化妆品宣称缺少可核验注册信息（演示占位编号不可作为功效依据）",
                claim_type=product.get("claim_type"),
                registration_status=product.get("registration_status"),
            )

        # 2) 品牌/品类排除
        if excluded_brand_norms:
            brand_norm = normalize_key(product.get("brand", ""))
            for target in excluded_brand_norms:
                if target == product.get("brand_code", "").lower() or (target and target in brand_norm):
                    _add_reason(reasons, "EXCLUDED_BRAND", f"你排除了品牌「{product.get('brand')}」", brand_code=product.get("brand_code"))
                    break
        if product.get("category") in excluded_categories:
            _add_reason(reasons, "EXCLUDED_CATEGORY", f"你排除了品类「{product.get('category')}」", category=product.get("category"))

        # 3) 年龄限制
        if age_under_18 and int(product.get("age_min") or 12) >= 18:
            _add_reason(reasons, "AGE_RESTRICTED", "该商品标注仅适合 18 岁及以上人群", age_min=product.get("age_min"))

        # 4) 成分排除（用户显式 + 特殊人群自动规则，支持俗称/INCI 别名）
        matched_terms: list[dict[str, Any]] = []
        for term in all_terms:
            hits = [ing["display_name"] for ing in product["ingredients"] if _ingredient_matches(ing, term)]
            if hits:
                matched_terms.append(
                    {
                        "term": term["raw"],
                        "resolved_group": term["group"],
                        "label": term["label"],
                        "source": term["source"],
                        "matched_ingredients": hits[:4],
                    }
                )
        if matched_terms:
            _add_reason(
                reasons,
                "INGREDIENT_EXCLUDED",
                "含需排除成分：" + "；".join(f"{m['term']}→{','.join(m['matched_ingredients'])}" for m in matched_terms),
                matches=matched_terms,
            )

        # 5) 特殊人群注意事项规则（保守）
        caution_tags = set(product.get("cautions_tags") or [])
        if pregnancy_related and "pregnancy_consult" in caution_tags:
            _add_reason(reasons, "PREGNANCY_CAUTION", "商品标注孕期/哺乳期使用前需咨询医生，保守规则下先行排除", cautions=["pregnancy_consult"])
        if scalp_injury and "open_wound_avoid" in caution_tags:
            _add_reason(reasons, "SCALP_INJURY_CAUTION", "头皮有破损/伤口时该商品不建议使用", cautions=["open_wound_avoid"])

        # 6) 高敏感/高风险组合
        if sensitivity in ("mild", "high") and product.get("irritation_risk") == "high":
            _add_reason(reasons, "HIGH_IRRITATION_FOR_SENSITIVE", "刺激风险等级较高，不适合敏感头皮", irritation_risk="high")
        if sensitivity == "high" and product.get("fragrance_level") == "high":
            _add_reason(reasons, "HIGH_FRAGRANCE_FOR_SENSITIVE", "香精等级较高，不适合高度敏感头皮", fragrance_level="high")

        # 7) 需要就医信号的保守降级：仅保留温和清洁/舒缓/保湿类低刺激产品
        if medical_referral:
            gentle_tags = {"gentle_cleanse", "scalp_soothing", "hydrating"}
            efficacy = set(product.get("efficacy_tags") or [])
            if not efficacy.issubset(gentle_tags) or product.get("irritation_risk") != "low":
                _add_reason(
                    reasons,
                    "WARNING_SIGNS_GENTLE_ONLY",
                    "检测到需要专业评估的信号，仅保留温和清洁/舒缓/保湿类低刺激产品",
                    warning_signs=sorted(warnings),
                )

        # 8) 预算控制（strict 模式硬性排除超预算）
        price_cents = int(product.get("price_cents") or 0)
        if budget_max_cents is not None and price_cents > budget_max_cents and budget_mode == "strict":
            _add_reason(
                reasons,
                "BUDGET_EXCEEDED",
                f"价格 ¥{price_cents / 100:.2f} 超出预算上限 ¥{profile.budget_max:.2f}（严格模式）",
                price_cents=price_cents,
                budget_max_cents=budget_max_cents,
            )

        if reasons:
            outcome.exclusions.append(
                {
                    "product_id": product["id"],
                    "product_uid": product["product_uid"],
                    "name": product["name"],
                    "brand": product["brand"],
                    "category": product["category"],
                    "price_yuan": round(price_cents / 100, 2),
                    "reasons": reasons,
                }
            )
            for code in {r["code"] for r in reasons}:
                outcome.by_reason[code] = outcome.by_reason.get(code, 0) + 1
        else:
            outcome.allowed.append(product)

    return outcome
