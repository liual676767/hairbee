"""多维加权排序：9 个可解释维度，每个维度输出 [0,1] 原始分、生效权重、加权分与中文依据。"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from .constants import (
    DEFAULT_WEIGHTS,
    DIMENSION_KEYS,
    DIMENSIONS,
    EFFICACY_LABELS,
    FREE_FROM_LABELS,
    FRAGRANCE_LEVEL_LABELS,
    HAIR_TYPE_LABELS,
    IRRITATION_LABELS,
    SCALP_LABELS,
    SENSITIVITY_LABELS,
    DANDRUFF_LABELS,
    ITCHING_LABELS,
)
from .errors import RecoValidationError
from .feedback import score_product_affinity
from .filters import resolve_ingredient_term
from .recall import RecallCandidate
from .schemas import RecommendationOptions, UserProfile

# 目标 → 相关功效标签（部分匹配，得 0.55）
RELATED_EFFICACY: dict[str, list[str]] = {
    "oil_control": ["gentle_cleanse"],
    "volume": ["oil_control"],
    "scalp_soothing": ["anti_dandruff", "hydrating", "gentle_cleanse"],
    "repair_damage": ["hydrating", "frizz_control", "strengthen"],
    "anti_dandruff": ["oil_control", "scalp_soothing"],
    "hair_loss_care": ["hairline", "scalp_soothing", "volume"],
    "hairline": ["hair_loss_care", "volume"],
    "hydrating": ["scalp_soothing", "repair_damage"],
    "gentle_cleanse": ["hydrating", "oil_control"],
    "frizz_control": ["repair_damage", "hydrating"],
}
# 目标 → 关键成分功能关键词（从成分表的 functions 字段佐证）
GOAL_INGREDIENT_KEYWORDS: dict[str, list[str]] = {
    "oil_control": ["控油"],
    "anti_dandruff": ["去屑"],
    "repair_damage": ["修护", "强韧"],
    "scalp_soothing": ["舒缓"],
    "hair_loss_care": ["头皮调理", "焕活", "调理头皮"],
    "hairline": ["头皮调理", "焕活", "发根"],
    "volume": ["蓬松", "丰盈"],
    "hydrating": ["保湿"],
    "frizz_control": ["柔顺", "滋养"],
    "gentle_cleanse": ["温和清洁", "清洁"],
}
HAIR_ADJACENT: dict[str, list[str]] = {
    "straight_fine": ["straight_medium"],
    "straight_medium": ["straight_fine", "straight_coarse"],
    "straight_coarse": ["straight_medium", "wavy"],
    "wavy": ["curly", "straight_coarse"],
    "curly": ["wavy", "coily"],
    "coily": ["curly"],
}
SCALP_ADJACENT: dict[str, list[str]] = {
    "very_oily": ["oily"],
    "oily": ["very_oily", "normal"],
    "normal": ["oily", "dry"],
    "dry": ["normal"],
    "unsure": [],
}
CONDITION_LABELS = {
    "pregnancy": "孕期",
    "breastfeeding": "哺乳期",
    "recent_scalp_injury": "近期头皮损伤",
    "known_allergy": "已知成分过敏",
}


@dataclass
class DimensionScore:
    key: str
    label: str
    score: float
    weight: float
    weighted_score: float
    reasons: list[str] = field(default_factory=list)
    evidence: dict[str, Any] = field(default_factory=dict)

    def to_dict(self, include_evidence: bool = True) -> dict[str, Any]:
        data: dict[str, Any] = {
            "key": self.key,
            "label": self.label,
            "weight": round(self.weight, 4),
            "score": round(self.score, 4),
            "weighted_score": round(self.weighted_score, 4),
            "reasons": list(self.reasons),
        }
        if include_evidence:
            data["evidence"] = self.evidence
        return data


def normalize_weights(overrides: dict[str, float] | None) -> tuple[dict[str, float], dict[str, Any]]:
    weights = dict(DEFAULT_WEIGHTS)
    applied: dict[str, float] = {}
    if overrides:
        for key, value in overrides.items():
            if key not in DIMENSION_KEYS:
                raise RecoValidationError(
                    f"未知的评分维度：{key}（可选：{list(DIMENSION_KEYS)}）", "RECO_WEIGHTS_INVALID", {"unknown": key}
                )
            if isinstance(value, bool) or not isinstance(value, (int, float)) or float(value) < 0:
                raise RecoValidationError(f"维度 {key} 的权重必须为非负数", "RECO_WEIGHTS_INVALID", {"key": key})
            weights[key] = float(value)
            applied[key] = float(value)
    total = sum(weights.values())
    if total <= 0:
        raise RecoValidationError("权重之和必须大于 0", "RECO_WEIGHTS_INVALID")
    normalized = {k: round(v / total, 6) for k, v in weights.items()}
    # 消除四舍五入误差：把差值并入最大权重维度
    diff = round(1.0 - sum(normalized.values()), 6)
    if diff:
        top = max(normalized, key=lambda k: normalized[k])
        normalized[top] = round(normalized[top] + diff, 6)
    meta = {
        "defaults": dict(DEFAULT_WEIGHTS),
        "requested_overrides": applied,
        "raw_sum": round(total, 6),
        "normalized": True,
        "formula": "final_score = Σ weight_i × score_i，权重自动归一化到 1.0",
    }
    return normalized, meta


@dataclass
class ProfileContext:
    profile: UserProfile
    weights: dict[str, float]
    effective_goals: dict[str, float]
    explicit_goals: list[str]
    derived_goals: list[str]
    sensitivity: str
    oiliness: str
    dandruff: str
    itching: str
    hair_type: str
    chemical_treatment: list[str]
    hair_loss: str
    fragrance_pref: str
    conditions: set[str]
    warnings: set[str]
    budget_min_cents: int | None
    budget_max_cents: int | None
    budget_mode: str
    preferred_terms: list[dict[str, Any]]
    free_from_prefs: list[str]
    affinity: dict[str, Any]
    recall_meta: dict[str, Any]


def build_profile_context(
    profile: UserProfile,
    options: RecommendationOptions,
    weights: dict[str, float],
    affinity: dict[str, Any] | None = None,
    recall_meta: dict[str, Any] | None = None,
) -> ProfileContext:
    explicit = [g for g in (profile.care_goals or []) if g in EFFICACY_LABELS]
    effective: dict[str, float] = {g: 1.0 for g in explicit}
    derived: list[str] = []

    def derive(goal: str) -> None:
        if goal in EFFICACY_LABELS and goal not in effective:
            effective[goal] = 0.8
            derived.append(goal)

    if (profile.dandruff or "none") in ("mild", "moderate", "severe"):
        derive("anti_dandruff")
    if (profile.scalp_oiliness or "") in ("very_oily", "oily"):
        derive("oil_control")
    # 仅高度敏感或存在瘙痒困扰时自动派生「舒缓头皮」目标；轻度敏感不喧宾夺主
    if (profile.scalp_sensitivity or "none") == "high" or (profile.scalp_itching or "none") in ("occasional", "frequent"):
        derive("scalp_soothing")
    if profile.hair_type == "straight_fine" or (profile.hair_loss or "none") in ("50_to_100", "over_100", "unsure"):
        derive("volume")
    if any(t in ("dye", "perm", "bleach", "relaxer") for t in (profile.chemical_treatment or [])):
        derive("repair_damage")
    if (profile.hair_loss or "none") in ("50_to_100", "over_100", "unsure", "unsure"):
        derive("hair_loss_care")

    fragrance_pref = (profile.fragrance_preference or "no_preference").lower()
    ff = [v for v in (profile.free_from_preferences or []) if v in FREE_FROM_LABELS]
    if fragrance_pref == "fragrance_free" and "fragrance" not in ff:
        ff.append("fragrance")
    preferred_terms = []
    for t in profile.preferred_ingredients or []:
        resolved = resolve_ingredient_term(t)
        if resolved["normalized"]:
            preferred_terms.append(resolved)

    return ProfileContext(
        profile=profile,
        weights=weights,
        effective_goals=effective,
        explicit_goals=explicit,
        derived_goals=derived,
        sensitivity=(profile.scalp_sensitivity or "none").lower(),
        oiliness=(profile.scalp_oiliness or "unsure").lower(),
        dandruff=(profile.dandruff or "none").lower(),
        itching=(profile.scalp_itching or "none").lower(),
        hair_type=(profile.hair_type or "").lower(),
        chemical_treatment=list(profile.chemical_treatment or []),
        hair_loss=(profile.hair_loss or "none").lower(),
        fragrance_pref=fragrance_pref,
        conditions={c for c in (profile.special_conditions or []) if c and c != "none"},
        warnings={w for w in (profile.warning_signs or []) if w and w != "none"},
        budget_min_cents=int(round(profile.budget_min * 100)) if profile.budget_min is not None else None,
        budget_max_cents=int(round(profile.budget_max * 100)) if profile.budget_max is not None else None,
        budget_mode=options.budget_mode,
        preferred_terms=preferred_terms,
        free_from_prefs=ff,
        affinity=affinity or {"has_history": False, "feedback_count": 0, "features": {}},
        recall_meta=recall_meta or {},
    )


# ---------------------------------------------------------------------------
# 维度计算
# ---------------------------------------------------------------------------
def _d_efficacy(product: dict[str, Any], ctx: ProfileContext) -> tuple[float, list[str], dict[str, Any]]:
    goals = ctx.effective_goals
    if not goals:
        return (
            0.5,
            ["未设置护理目标且画像无法派生目标，功效匹配取中性值 0.5"],
            {"matched_goals": [], "partial_goals": [], "unmatched_goals": []},
        )
    prod_eff = set(product.get("efficacy_tags") or [])
    key_funcs: list[str] = []
    for ing in product.get("ingredients", []):
        if ing.get("is_key_active"):
            key_funcs.extend(ing.get("functions") or [])
    key_func_text = " ".join(key_funcs)
    matched: list[str] = []
    partial: list[str] = []
    unmatched: list[str] = []
    support_ingredients: list[str] = []
    total_w = 0.0
    acc = 0.0
    for goal, w in goals.items():
        tag_score = 0.0
        if goal in prod_eff:
            tag_score = 1.0
            matched.append(goal)
        elif any(rel in prod_eff for rel in RELATED_EFFICACY.get(goal, [])):
            tag_score = 0.55
            partial.append(goal)
        else:
            unmatched.append(goal)
        keywords = GOAL_INGREDIENT_KEYWORDS.get(goal, [])
        ing_support = any(kw in key_func_text for kw in keywords)
        if ing_support:
            tag_score = min(1.0, tag_score + 0.15)
            for ing in product.get("ingredients", []):
                if ing.get("is_key_active") and any(kw in " ".join(ing.get("functions") or []) for kw in keywords):
                    if ing["display_name"] not in support_ingredients:
                        support_ingredients.append(ing["display_name"])
        acc += w * tag_score
        total_w += w
    score = acc / total_w if total_w else 0.5
    reasons: list[str] = []
    goal_labels = lambda items: "、".join(EFFICACY_LABELS.get(g, g) for g in items)  # noqa: E731
    if matched:
        reasons.append(f"功效标签命中你的护理目标：{goal_labels(matched)}")
    if partial:
        reasons.append(f"部分覆盖：{goal_labels(partial)} 由相关功效标签间接支持")
    if unmatched:
        reasons.append(f"未覆盖的护理目标：{goal_labels(unmatched)}")
    if support_ingredients:
        reasons.append("核心成分佐证：" + "、".join(support_ingredients[:4]) + " 的功能标注与目标方向一致")
    evidence = {
        "goals": {k: v for k, v in goals.items()},
        "matched_goals": matched,
        "partial_goals": partial,
        "unmatched_goals": unmatched,
        "supporting_ingredients": support_ingredients,
        "product_efficacy_tags": sorted(prod_eff),
    }
    return round(max(0.0, min(1.0, score)), 4), reasons, evidence


def _d_scalp(product: dict[str, Any], ctx: ProfileContext) -> tuple[float, list[str], dict[str, Any]]:
    prod_scalp = set(product.get("target_scalp_types") or [])
    prod_eff = set(product.get("efficacy_tags") or [])
    reasons: list[str] = []
    comps: list[tuple[str, float, float]] = []

    # 头皮类型
    if ctx.oiliness == "unsure" or not ctx.oiliness:
        s_type = 0.6
    elif ctx.oiliness in prod_scalp:
        s_type = 1.0
        reasons.append(f"产品适用头皮包含你的头皮类型「{SCALP_LABELS.get(ctx.oiliness, ctx.oiliness)}」")
    elif any(a in prod_scalp for a in SCALP_ADJACENT.get(ctx.oiliness, [])):
        s_type = 0.4
        reasons.append(f"你的头皮为「{SCALP_LABELS.get(ctx.oiliness, ctx.oiliness)}」，与产品主要适用头皮相邻但不完全一致")
    else:
        s_type = 0.15
        reasons.append(f"产品主要面向「{'、'.join(SCALP_LABELS.get(t, t) for t in sorted(prod_scalp))}」，与你的「{SCALP_LABELS.get(ctx.oiliness, ctx.oiliness)}」匹配度低")
    comps.append(("scalp_type", s_type, 0.35))

    # 头屑
    if ctx.dandruff in ("mild", "moderate", "severe"):
        if "anti_dandruff" in prod_eff:
            s_dand = 1.0
            reasons.append(f"针对「{DANDRUFF_LABELS.get(ctx.dandruff, ctx.dandruff)}」具备去屑功效")
        elif "scalp_soothing" in prod_eff:
            s_dand = 0.45
            reasons.append("产品偏舒缓方向，对头屑仅有间接帮助")
        else:
            s_dand = 0.1
            reasons.append(f"你有「{DANDRUFF_LABELS.get(ctx.dandruff, ctx.dandruff)}」，但产品不具备去屑功效")
    else:
        s_dand = 0.5 if "anti_dandruff" in prod_eff else 0.8
        if "anti_dandruff" in prod_eff:
            reasons.append("你当前无明显头屑困扰，去屑型产品并非必要（非安全问题）")
    comps.append(("dandruff", s_dand, 0.30))

    # 瘙痒
    if ctx.itching in ("occasional", "frequent"):
        s_itch = 1.0 if ("scalp_soothing" in prod_eff or "anti_dandruff" in prod_eff) else 0.3
        if s_itch == 1.0:
            reasons.append(f"你存在「{ITCHING_LABELS.get(ctx.itching, ctx.itching)}」，产品具备舒缓/去屑方向功效")
        else:
            reasons.append("你有头皮瘙痒困扰，但产品不具备舒缓或去屑功效")
    else:
        s_itch = 0.75
    comps.append(("itching", s_itch, 0.15))

    # 敏感
    if ctx.sensitivity in ("mild", "high"):
        s_sens = {"low": 1.0, "medium": 0.5, "high": 0.15}.get(product.get("irritation_risk", "medium"), 0.5)
        reasons.append(
            f"你的头皮敏感度为「{SENSITIVITY_LABELS.get(ctx.sensitivity, ctx.sensitivity)}」，产品属「{IRRITATION_LABELS.get(product.get('irritation_risk', 'medium'), '')}」"
        )
    else:
        s_sens = {"low": 0.95, "medium": 0.8, "high": 0.5}.get(product.get("irritation_risk", "medium"), 0.8)
    comps.append(("sensitivity", s_sens, 0.20))

    score = sum(s * w for _, s, w in comps)
    evidence = {"components": {k: round(s, 4) for k, s, _ in comps}, "target_scalp_types": sorted(prod_scalp)}
    return round(max(0.0, min(1.0, score)), 4), reasons[:4], evidence


def _d_hair_type(product: dict[str, Any], ctx: ProfileContext) -> tuple[float, list[str], dict[str, Any]]:
    prod_hair = set(product.get("target_hair_types") or [])
    prod_eff = set(product.get("efficacy_tags") or [])
    reasons: list[str] = []
    if not ctx.hair_type:
        s_hair = 0.6
    elif ctx.hair_type in prod_hair:
        s_hair = 1.0
        reasons.append(f"产品适用发质包含你的发质「{HAIR_TYPE_LABELS.get(ctx.hair_type, ctx.hair_type)}」")
    elif any(a in prod_hair for a in HAIR_ADJACENT.get(ctx.hair_type, [])):
        s_hair = 0.55
        reasons.append(f"你的发质「{HAIR_TYPE_LABELS.get(ctx.hair_type, ctx.hair_type)}」与产品适用发质部分重叠")
    else:
        s_hair = 0.2
        reasons.append(f"产品适用发质为「{'、'.join(HAIR_TYPE_LABELS.get(t, t) for t in sorted(prod_hair))}」，与你的发质匹配度低")
    has_chemical = any(t in ("dye", "perm", "bleach", "relaxer") for t in ctx.chemical_treatment)
    if has_chemical:
        if prod_eff & {"repair_damage", "hydrating", "frizz_control"}:
            s_chem = 1.0
            reasons.append("你有染烫史，产品具备修护/保湿/改善毛躁功效")
        else:
            s_chem = 0.3
            reasons.append("你有染烫史，但产品未标注修护或保湿类功效")
    else:
        s_chem = 0.75
    if not reasons:
        reasons.append("未填写发质与染烫史，发质适配取中性值 0.6")
    score = 0.65 * s_hair + 0.35 * s_chem
    evidence = {
        "hair_type_component": round(s_hair, 4),
        "chemical_component": round(s_chem, 4),
        "chemical_treatment": ctx.chemical_treatment,
        "target_hair_types": sorted(prod_hair),
    }
    return round(max(0.0, min(1.0, score)), 4), reasons[:3], evidence


def _d_safety(product: dict[str, Any], ctx: ProfileContext) -> tuple[float, list[str], dict[str, Any]]:
    reasons: list[str] = []
    risk = product.get("irritation_risk", "medium")
    if ctx.sensitivity == "high":
        s_irr = {"low": 1.0, "medium": 0.4, "high": 0.05}.get(risk, 0.4)
    elif ctx.sensitivity == "mild":
        s_irr = {"low": 1.0, "medium": 0.6, "high": 0.2}.get(risk, 0.6)
    else:
        s_irr = {"low": 0.95, "medium": 0.8, "high": 0.5}.get(risk, 0.8)
    reasons.append(f"产品刺激风险：{IRRITATION_LABELS.get(risk, risk)}")

    level = product.get("fragrance_level", "none")
    if ctx.fragrance_pref == "fragrance_free":
        s_frag = {"none": 1.0, "low": 0.45, "medium": 0.15, "high": 0.0}.get(level, 0.3)
        reasons.append(f"你偏好无香精，产品香精等级：{FRAGRANCE_LEVEL_LABELS.get(level, level)}")
    elif ctx.fragrance_pref == "prefer_fragrance":
        s_frag = {"none": 0.5, "low": 0.85, "medium": 1.0, "high": 0.9}.get(level, 0.7)
    else:
        s_frag = {"none": 0.85, "low": 0.85, "medium": 0.85, "high": 0.6}.get(level, 0.8)

    if ctx.conditions:
        s_cond = 1.0
        cond_text = "、".join(CONDITION_LABELS.get(c, c) for c in sorted(ctx.conditions))
        reasons.append(f"已按特殊人群（{cond_text}）保守规则完成过滤，本商品不含触发排除的成分或注意事项")
    else:
        s_cond = 0.8
    score = 0.4 * s_irr + 0.35 * s_frag + 0.25 * s_cond
    evidence = {
        "irritation_component": round(s_irr, 4),
        "fragrance_component": round(s_frag, 4),
        "conditions_component": round(s_cond, 4),
        "irritation_risk": risk,
        "fragrance_level": level,
        "conditions": sorted(ctx.conditions),
    }
    return round(max(0.0, min(1.0, score)), 4), reasons[:3], evidence


def _d_ingredient_pref(product: dict[str, Any], ctx: ProfileContext) -> tuple[float, list[str], dict[str, Any]]:
    reasons: list[str] = []
    ingredients = product.get("ingredients", [])
    if ctx.preferred_terms:
        matched_terms: list[str] = []
        matched_inci: list[str] = []
        for term in ctx.preferred_terms:
            hits = [
                ing["display_name"]
                for ing in ingredients
                if (term["group"] and ing.get("canonical_group") == term["group"])
                or (term["normalized"] and (term["normalized"] in ing["inci_name"].lower() or term["normalized"] in ing["display_name"].lower()))
            ]
            if hits:
                matched_terms.append(term["raw"])
                matched_inci.extend(h for h in hits if h not in matched_inci)
        s_pref = len(matched_terms) / len(ctx.preferred_terms)
        if matched_terms:
            reasons.append(f"含你偏好的成分：{'、'.join(matched_terms)}（成分表命中：{'、'.join(matched_inci[:4])}）")
        else:
            reasons.append(f"未检出你偏好的成分：{'、'.join(t['raw'] for t in ctx.preferred_terms)}")
    else:
        s_pref = 0.6
        matched_terms, matched_inci = [], []

    free_from = set(product.get("free_from") or [])
    if ctx.free_from_prefs:
        covered = [f for f in ctx.free_from_prefs if f in free_from]
        missing = [f for f in ctx.free_from_prefs if f not in free_from]
        s_ff = len(covered) / len(ctx.free_from_prefs)
        if covered:
            reasons.append("符合你的无添加偏好：" + "、".join(f"无{FREE_FROM_LABELS.get(f, f)}" for f in covered))
        if missing:
            reasons.append("未覆盖的无添加偏好：" + "、".join(FREE_FROM_LABELS.get(f, f) for f in missing))
    else:
        s_ff = 0.6
        covered, missing = [], []
    if not ctx.preferred_terms and not ctx.free_from_prefs:
        reasons.append("未设置偏好成分或无添加偏好，成分偏好取中性值 0.6")
    score = 0.5 * s_pref + 0.5 * s_ff
    evidence = {
        "preferred_component": round(s_pref, 4),
        "free_from_component": round(s_ff, 4),
        "matched_preferred_terms": matched_terms,
        "matched_inci": matched_inci,
        "free_from_covered": covered,
        "free_from_missing": missing,
        "product_free_from": sorted(free_from),
    }
    return round(max(0.0, min(1.0, score)), 4), reasons[:3], evidence


def _d_price(product: dict[str, Any], ctx: ProfileContext) -> tuple[float, list[str], dict[str, Any]]:
    price = int(product.get("price_cents") or 0)
    reasons: list[str] = []
    if ctx.budget_max_cents is None and ctx.budget_min_cents is None:
        return 0.6, ["未设置预算，预算匹配取中性值 0.6"], {"price_cents": price, "budget": None}
    if ctx.budget_max_cents is None:
        floor = ctx.budget_min_cents or 0
        s = 1.0 if price >= floor else max(0.5, price / max(1, floor))
        reasons.append(f"价格 ¥{price / 100:.2f}（预算下限 ¥{floor / 100:.2f}）")
        return round(s, 4), reasons, {"price_cents": price, "budget_min_cents": ctx.budget_min_cents}
    cap = ctx.budget_max_cents
    floor = ctx.budget_min_cents if ctx.budget_min_cents is not None else int(cap * 0.35)
    if price <= cap:
        if price >= floor:
            s = 1.0
            if ctx.budget_min_cents is not None:
                reasons.append(f"价格 ¥{price / 100:.2f} 在你的预算 ¥{ctx.budget_min_cents / 100:.2f}–¥{cap / 100:.2f} 区间内（占上限 {price / cap * 100:.0f}%）")
            else:
                reasons.append(f"价格 ¥{price / 100:.2f} 在预算上限 ¥{cap / 100:.2f} 以内（占上限 {price / cap * 100:.0f}%）")
        else:
            s = 0.85
            reasons.append(f"价格 ¥{price / 100:.2f} 明显低于预算上限 ¥{cap / 100:.2f}（不足上限的 35%），按性价比计 0.85")
    else:
        over = (price - cap) / max(1, cap)
        s = max(0.05, 1.0 - 1.5 * over)
        mode_note = "弹性模式下仅扣分不剔除" if ctx.budget_mode == "flexible" else "严格模式下该商品会在硬过滤阶段被排除"
        reasons.append(f"价格 ¥{price / 100:.2f} 超出预算上限 ¥{cap / 100:.2f} 约 {over * 100:.1f}%，{mode_note}")
    evidence = {"price_cents": price, "budget_min_cents": ctx.budget_min_cents, "budget_max_cents": cap, "budget_mode": ctx.budget_mode}
    return round(max(0.0, min(1.0, s)), 4), reasons, evidence


def _d_feedback(product: dict[str, Any], ctx: ProfileContext) -> tuple[float, list[str], dict[str, Any]]:
    return score_product_affinity(product, ctx.affinity)


def _d_evidence_quality(product: dict[str, Any], ctx: ProfileContext) -> tuple[float, list[str], dict[str, Any]]:
    ingredients = product.get("ingredients") or []
    key_count = sum(1 for i in ingredients if i.get("is_key_active"))
    score = 0.0
    missing: list[str] = []
    # 成分表 0.50（条目数>=5 得 0.25，>=10 再得 0.10，有核心成分得 0.15）
    ing_score = (0.25 if len(ingredients) >= 5 else 0.1) + (0.10 if len(ingredients) >= 10 else 0.0) + (0.15 if key_count >= 1 else 0.0)
    score += ing_score
    if len(ingredients) < 5:
        missing.append("成分表条目偏少")
    if key_count == 0:
        missing.append("未标注核心活性成分")
    if product.get("usage"):
        score += 0.12
    else:
        missing.append("缺少使用方法")
    if product.get("cautions"):
        score += 0.12
    else:
        missing.append("缺少注意事项")
    desc_len = len(product.get("description") or "")
    if desc_len >= 40:
        score += 0.14
    elif desc_len >= 20:
        score += 0.07
        missing.append("商品说明偏短")
    else:
        missing.append("缺少商品说明")
    if product.get("claim_text"):
        score += 0.07
    else:
        missing.append("缺少功效说明")
    # free-from 与成分表一致性（审核已强制，作为数据质量佐证）
    groups = {i.get("canonical_group") for i in ingredients if i.get("canonical_group")}
    contradictions = 0
    for flag in product.get("free_from") or []:
        if flag in groups:
            contradictions += 1
    if product.get("fragrance_level") == "none" and "fragrance" in groups:
        contradictions += 1
    consistent = contradictions == 0
    if consistent:
        score += 0.05
    score = min(1.0, score)
    if missing:
        reasons = ["信息完整度一般：" + "；".join(missing)]
    else:
        reasons = [f"成分表完整（{len(ingredients)} 项，其中 {key_count} 项核心成分），功效说明、使用方法与注意事项齐全"]
    if consistent:
        reasons.append("无添加声明与成分表一致")
    evidence = {
        "ingredient_count": len(ingredients),
        "key_ingredient_count": key_count,
        "description_chars": desc_len,
        "has_usage": bool(product.get("usage")),
        "has_cautions": bool(product.get("cautions")),
        "free_from_consistent": consistent,
        "missing": missing,
    }
    return round(score, 4), reasons[:3], evidence


def _d_semantic(product: dict[str, Any], ctx: ProfileContext, candidate: RecallCandidate | None) -> tuple[float, list[str], dict[str, Any]]:
    if candidate is None:
        return 0.0, ["未进入混合召回候选集"], {}
    reasons: list[str] = []
    if candidate.vector_rank is not None and candidate.lexical_rank is not None:
        reasons.append(
            f"同时被向量召回（第 {candidate.vector_rank} 名，余弦相似度 {candidate.vector_score:.4f}）与词法召回（第 {candidate.lexical_rank} 名，命中 {candidate.keyword_hits} 个关键词）命中"
        )
    elif candidate.vector_rank is not None:
        reasons.append(f"向量召回第 {candidate.vector_rank} 名（余弦相似度 {candidate.vector_score:.4f}）")
    elif candidate.lexical_rank is not None:
        reasons.append(f"词法召回第 {candidate.lexical_rank} 名（命中 {candidate.keyword_hits} 个关键词）")
    vector_meta = ctx.recall_meta.get("vector", {}) if ctx.recall_meta else {}
    if vector_meta.get("provider") == "local_hash":
        reasons.append("向量为本地哈希向量（非语义模型），仅反映字面重合，用于离线演示与测试")
    elif vector_meta.get("status") not in (None, "ok"):
        reasons.append(f"向量召回不可用（{vector_meta.get('status')}），已降级为纯词法召回")
    if candidate.lexical_rank is not None:
        reasons.append(f"RRF 融合得分 {candidate.rrf_score:.5f}，归一化 {candidate.rrf_norm:.3f}")
    evidence = candidate.to_dict()
    return round(max(0.0, min(1.0, candidate.rrf_norm)), 4), reasons[:4], evidence


def score_product(
    product: dict[str, Any],
    ctx: ProfileContext,
    candidate: RecallCandidate | None = None,
) -> dict[str, Any]:
    calculators = {
        "efficacy_match": lambda: _d_efficacy(product, ctx),
        "scalp_fit": lambda: _d_scalp(product, ctx),
        "hair_type_fit": lambda: _d_hair_type(product, ctx),
        "safety_fit": lambda: _d_safety(product, ctx),
        "ingredient_pref": lambda: _d_ingredient_pref(product, ctx),
        "price_fit": lambda: _d_price(product, ctx),
        "feedback_affinity": lambda: _d_feedback(product, ctx),
        "semantic_relevance": lambda: _d_semantic(product, ctx, candidate),
        "evidence_quality": lambda: _d_evidence_quality(product, ctx),
    }
    dimensions: list[DimensionScore] = []
    final_score = 0.0
    for key in DIMENSION_KEYS:
        raw, reasons, evidence = calculators[key]()
        weight = float(ctx.weights[key])
        weighted = round(raw * weight, 6)
        final_score += weighted
        dimensions.append(
            DimensionScore(
                key=key,
                label=str(DIMENSIONS[key]["label"]),
                score=round(float(raw), 4),
                weight=weight,
                weighted_score=weighted,
                reasons=reasons,
                evidence=evidence,
            )
        )
    return {
        "product": product,
        "candidate": candidate,
        "final_score": round(final_score, 4),
        "dimensions": dimensions,
    }
