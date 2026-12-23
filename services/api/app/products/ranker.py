"""发小蜜 HairBee · 第十阶段：确定性商品候选过滤 / 个性化排序 / 多样性选择。

设计原则：确定性规则与生成式任务分离。
- 预算、不耐受成分、香精偏好、年龄下限、合规违禁文案全部是**硬过滤**，不交给大模型判断；
- 排序分数、推荐理由由本模块从商品真实字段（演示目录）计算，模型不得新增或改写商品；
- 同一品牌最多 1 款，优先覆盖不同品类，保证推荐多样性；
- 用户反馈（商品 / 品类 / 品牌维度）只作为排序信号，负向反馈（刺激、不适合）会直接排除该商品。
"""
from __future__ import annotations

from typing import Any

from app.products.catalog import Catalog, DEMO_PRODUCT_NOTICE, load_catalog

CATEGORY_LABELS = {
    "shampoo": "洗发水",
    "conditioner": "护发素",
    "hair_mask": "发膜",
    "scalp_serum": "头皮精华",
}
EFFICACY_LABELS = {
    "oil_control": "控油",
    "anti_dandruff": "去屑护理",
    "hair_loss_care": "掉发日常护理",
    "hairline": "发际线养护",
    "volume": "蓬松",
    "repair_damage": "修护受损",
    "scalp_soothing": "舒缓头皮",
    "gentle_cleanse": "温和清洁",
    "hydrating": "保湿",
    "frizz_control": "抗毛躁",
    "color_protect": "护色",
}
HAIR_TYPE_LABELS = {
    "straight_fine": "细软直发",
    "straight_medium": "中等直发",
    "straight_coarse": "粗硬直发",
    "wavy": "微卷",
    "curly": "卷发",
    "coily": "紧密卷发",
}
SCALP_LABELS = {"dry": "干性", "normal": "中性", "oily": "油性", "very_oily": "极油性", "sensitive": "敏感"}
FRAGRANCE_LABELS = {"none": "无香精", "low": "低香精", "medium": "中等香精", "high": "高香精"}
IRRITATION_LABELS = {"low": "低刺激风险", "medium": "中等刺激风险", "high": "较高刺激风险"}
CARE_GOAL_LABELS = {
    "oil_control": "控油",
    "anti_dandruff": "去屑",
    "hair_loss_care": "掉发护理",
    "hairline": "发际线",
    "volume": "蓬松",
    "repair_damage": "修护受损",
    "scalp_soothing": "舒缓头皮",
}

# 用户可能输入的「已知不耐受成分」通俗说法 → 成分表匹配词（小写子串）
INGREDIENT_GROUPS: dict[str, tuple[str, ...]] = {
    "香精": ("香精", "fragrance", "parfum"),
    "水杨酸": ("水杨酸", "salicylic"),
    "硅油": ("硅油", "硅氧烷", "聚二甲基硅氧烷", "dimethicone", "dimethiconol", "cyclopentasiloxane"),
    "硫酸盐": ("硫酸", "sulfate"),
    "对羟基苯甲酸酯": ("羟苯", "paraben"),
    "尼泊金酯": ("羟苯", "paraben"),
    "酒精": ("乙醇", "alcohol"),
    "蛋白质": ("蛋白", "protein"),
    "坚果油": ("坚果油", "阿甘油", "摩洛哥", "argan"),
    "防腐剂": ("防腐", "苯氧乙醇", "苯甲酸", "羟苯", "山梨酸", "苯甲醇"),
    "精油": ("精油", "essential oil"),
}

# 用户反馈动作 → 权重（正=偏好，负=排斥）
FEEDBACK_WEIGHTS = {
    "like": 0.8,
    "purchased": 1.0,
    "would_repurchase": 1.2,
    "neutral": 0.0,
    "dislike": -1.5,
    "not_suitable": -1.5,
    "irritation": -2.5,
}
NEGATIVE_ACTIONS = {"dislike", "not_suitable", "irritation"}
POSITIVE_ACTIONS = {"like", "purchased", "would_repurchase"}

AGE_ASSUMED = {"under_18": 16, "18_24": 18, "25_34": 18, "35_44": 18, "45_plus": 18}


def _norm_hair_type(value: str) -> str:
    # 问卷 hair_type 与目录 target_hair_types 词表一致（straight_fine/straight_medium/straight_coarse/wavy/curly/coily）
    return value if value in HAIR_TYPE_LABELS else "straight_medium"


def _effective_scalp(questionnaire: dict[str, Any], profile: dict[str, Any]) -> str:
    oil = str(questionnaire.get("scalp_oiliness") or "unsure")
    if oil in ("dry", "normal", "oily", "very_oily"):
        return oil
    scalp = str(profile.get("scalp_type") or "normal")
    return {"oily": "oily", "dry": "dry", "combination": "oily", "normal": "normal", "sensitive": "sensitive"}.get(
        scalp, "normal"
    )


def _ingredient_matches(product: dict[str, Any], term: str) -> bool:
    key = term.strip().casefold()
    if not key:
        return False
    synonyms = INGREDIENT_GROUPS.get(term.strip(), (term.strip(),))
    needles = {key, *(s.casefold() for s in synonyms)}
    for ing in product.get("ingredients") or []:
        haystack = " ".join(
            str(part)
            for part in (
                ing.get("inci", ""),
                ing.get("display", ""),
                " ".join(str(f) for f in (ing.get("functions") or [])),
            )
        ).casefold()
        if any(n and n in haystack for n in needles):
            return True
    return False


def _matched_active_ingredients(product: dict[str, Any], goals: list[str], limit: int = 2) -> list[str]:
    """挑出与用户护理目标相关、且真实存在于该商品成分表的关键活性成分展示名。"""
    goal_keywords = {
        "oil_control": ("控油", "水杨酸", "锌"),
        "anti_dandruff": ("去屑", "水杨酸", "吡罗克酮", "吡硫", "酮康唑"),
        "hair_loss_care": ("掉发", "强韧", "咖啡因", "多肽", "泛醇"),
        "hairline": ("发际", "头皮调理", "咖啡因", "多肽"),
        "volume": ("蓬松", "控油", "泛醇"),
        "repair_damage": ("修护", "水解", "蛋白", "泛醇", "角蛋白"),
        "scalp_soothing": ("舒缓", "泛醇", "头皮调理", "红没药醇", "燕麦", "茶提取物"),
    }
    out: list[str] = []
    for ing in product.get("ingredients") or []:
        if not ing.get("is_key_active"):
            continue
        haystack = " ".join(
            [str(ing.get("inci", "")), str(ing.get("display", "")), *[str(f) for f in (ing.get("functions") or [])]]
        )
        for goal in goals:
            if any(k in haystack for k in goal_keywords.get(goal, ())):
                label = str(ing.get("display") or ing.get("inci") or "")
                if label and label not in out:
                    out.append(label)
                break
        if len(out) >= limit:
            break
    return out


def _feedback_signals(feedback_history: list[dict[str, Any]], catalog: Catalog) -> dict[str, Any]:
    by_uid = catalog.by_uid()
    excluded_uids: set[str] = set()
    product_score: dict[str, float] = {}
    brand_negative: set[str] = set()
    brand_positive: dict[str, int] = {}
    category_positive: dict[str, int] = {}
    for item in feedback_history or []:
        uid = str(item.get("product_uid") or "")
        action = str(item.get("action") or "")
        if not uid or action not in FEEDBACK_WEIGHTS:
            continue
        product = by_uid.get(uid)
        if action in NEGATIVE_ACTIONS:
            excluded_uids.add(uid)
        weight = FEEDBACK_WEIGHTS[action]
        product_score[uid] = product_score.get(uid, 0.0) + weight
        if product:
            brand = str(product.get("brand_code") or product.get("brand") or "")
            category = str(product.get("category") or "")
            if action in NEGATIVE_ACTIONS and brand:
                brand_negative.add(brand)
            if action in POSITIVE_ACTIONS:
                if brand:
                    brand_positive[brand] = brand_positive.get(brand, 0) + 1
                if category:
                    category_positive[category] = category_positive.get(category, 0) + 1
    return {
        "excluded_uids": excluded_uids,
        "product_score": product_score,
        "brand_negative": brand_negative,
        "brand_positive": brand_positive,
        "category_positive": category_positive,
    }


def _filters_for_product(
    product: dict[str, Any],
    *,
    budget_min: float | None,
    budget_max: float | None,
    intolerances: list[str],
    fragrance_free: bool,
    age: int,
    feedback: dict[str, Any],
) -> list[dict[str, str]]:
    reasons: list[dict[str, str]] = []
    price = float(product.get("price") or 0.0)
    if budget_max is not None and price > budget_max:
        reasons.append({"code": "BUDGET", "message": f"价格 ¥{price:g} 高于预算上限 ¥{budget_max:g}"})
    if budget_min is not None and price < budget_min:
        reasons.append({"code": "BUDGET", "message": f"价格 ¥{price:g} 低于预算下限 ¥{budget_min:g}"})
    for term in intolerances:
        if _ingredient_matches(product, term):
            reasons.append({"code": "INTOLERANCE", "message": f"成分表中检出已知不耐受成分：{term}"})
    if fragrance_free:
        has_fragrance = str(product.get("fragrance_level") or "none") != "none" or _ingredient_matches(product, "香精")
        if has_fragrance:
            reasons.append({"code": "FRAGRANCE", "message": "用户偏好无香精，但该商品含香精或标注非无香精"})
    age_min = int(product.get("age_min") or 0)
    if age < age_min:
        reasons.append({"code": "AGE", "message": f"商品标注适用年龄 {age_min} 岁及以上"})
    uid = str(product.get("product_uid") or "")
    if uid in feedback["excluded_uids"]:
        reasons.append({"code": "FEEDBACK", "message": "你曾反馈该商品不适合或引起刺激"})
    return reasons


def _score_product(
    product: dict[str, Any],
    *,
    questionnaire: dict[str, Any],
    profile: dict[str, Any],
    feedback: dict[str, Any],
) -> dict[str, Any]:
    uid = str(product.get("product_uid") or "")
    brand = str(product.get("brand_code") or product.get("brand") or "")
    category = str(product.get("category") or "")
    goals: list[str] = [str(g) for g in (questionnaire.get("care_goals") or [])]
    hair_type = _norm_hair_type(str(questionnaire.get("hair_type") or "straight_medium"))
    scalp = _effective_scalp(questionnaire, profile)
    score = 0.0
    reasons: list[dict[str, Any]] = []
    facts: list[dict[str, Any]] = []

    def add(weight: float, text: str, kind: str, value: Any) -> None:
        nonlocal score
        score += weight
        reasons.append({"weight": round(weight, 3), "text": text})
        facts.append({"type": kind, "value": value})

    # 1) 护理目标 ←→ 商品功效标签
    efficacy_tags = [str(t) for t in (product.get("efficacy_tags") or [])]
    matched_goals = [g for g in goals if g in efficacy_tags]
    for goal in matched_goals:
        label = EFFICACY_LABELS.get(goal, goal)
        actives = _matched_active_ingredients(product, [goal], limit=2)
        if actives:
            add(
                3.0,
                f"功效标签「{label}」契合你的「{CARE_GOAL_LABELS.get(goal, goal)}」目标，配方中相关活性成分：{'、'.join(actives)}",
                "efficacy_tag",
                goal,
            )
        else:
            add(
                3.0,
                f"功效标签「{label}」契合你的「{CARE_GOAL_LABELS.get(goal, goal)}」目标",
                "efficacy_tag",
                goal,
            )
    # 问卷严重度加权重排（规则，不是药品建议）
    dandruff = str(questionnaire.get("dandruff") or "none")
    if "anti_dandruff" in efficacy_tags and dandruff in ("moderate", "severe"):
        add(1.0, "问卷反馈头屑较明显，优先考虑带去屑护理标签的产品", "questionnaire_fact", "dandruff")
    if "scalp_soothing" in efficacy_tags and str(questionnaire.get("scalp_sensitivity") or "none") in ("mild", "high"):
        add(0.6, "头皮敏感度偏高，舒缓标签产品加权", "questionnaire_fact", "scalp_sensitivity")
    if "repair_damage" in efficacy_tags and any(
        c in ("dye", "perm", "bleach", "relaxer") for c in (questionnaire.get("chemical_treatment") or [])
    ):
        add(0.6, "有烫染经历，修护受损标签产品加权", "questionnaire_fact", "chemical_treatment")

    # 2) 发质 / 头皮匹配
    target_hair = [str(h) for h in (product.get("target_hair_types") or [])]
    if hair_type in target_hair:
        add(2.0, f"适用发质包含「{HAIR_TYPE_LABELS.get(hair_type, hair_type)}」", "hair_type", hair_type)
    else:
        score -= 0.5
    target_scalp = [str(s) for s in (product.get("target_scalp_types") or [])]
    scalp_ok = scalp in target_scalp or (scalp == "oily" and "very_oily" in target_scalp) or (
        scalp == "very_oily" and "oily" in target_scalp
    )
    if scalp_ok and scalp in SCALP_LABELS:
        add(2.0, f"适用头皮包含「{SCALP_LABELS.get(scalp, scalp)}」", "scalp_type", scalp)
    else:
        score -= 0.5

    # 3) 香精偏好 / 刺激风险
    fragrance_level = str(product.get("fragrance_level") or "none")
    if str(questionnaire.get("fragrance_preference") or "") == "fragrance_free" and fragrance_level == "none":
        add(1.5, "配方标注无香精，符合无香精偏好", "fragrance", "none")
    irritation = str(product.get("irritation_risk") or "low")
    if irritation == "low":
        score += 0.4
    elif irritation == "medium":
        score -= 0.3
    elif irritation == "high":
        score -= 1.2

    # 4) 用户反馈
    score += float(feedback["product_score"].get(uid, 0.0))
    if uid in feedback["product_score"]:
        facts.append({"type": "feedback", "value": uid})
        reasons.append({"weight": round(feedback["product_score"][uid], 3), "text": "已根据你对这款商品的历史反馈调整排序", "kind": "feedback"})
    if brand in feedback["brand_negative"]:
        score -= 0.8
    if brand in feedback["brand_positive"]:
        score += 0.4
        reasons.append({"weight": 0.4, "text": "你对同品牌商品有过正面反馈", "kind": "feedback_brand"})
    if category in feedback["category_positive"]:
        score += 0.5
        facts.append({"type": "feedback_category", "value": category})
        reasons.append({"weight": 0.5, "text": f"你对「{CATEGORY_LABELS.get(category, category)}」品类有过正面反馈", "kind": "feedback_category"})

    # 5) 警告 / 特殊人群注意点（不隐藏，随推荐一起展示）
    cautions: list[str] = []
    caution_tags = [str(c) for c in (product.get("cautions_tags") or [])]
    special = [str(s) for s in (questionnaire.get("special_conditions") or [])]
    if "pregnancy_consult" in caution_tags and any(s in ("pregnancy", "breastfeeding") for s in special):
        cautions.append("处于孕期 / 哺乳期，使用含活性成分的洗护产品前请先咨询医生")
        score -= 0.5
    if "sensitive_caution" in caution_tags and str(questionnaire.get("scalp_sensitivity") or "none") in ("mild", "high"):
        cautions.append("头皮敏感：首次使用前建议在耳后 / 局部头皮小范围试用")
    if "open_wound_avoid" in caution_tags and any(w in ("open_wounds", "pain_or_pus") for w in (questionnaire.get("warning_signs") or [])):
        cautions.append("头皮存在破损或疼痛时请暂缓使用，并及时就医")
    if "essential_oil_caution" in caution_tags and "known_allergy" in special:
        cautions.append("有已知过敏史：使用前请核对成分并咨询专业人士")
    if not cautions:
        cautions.append("首次使用前建议做局部皮肤试用；如有不适立即停用并咨询专业人士")
    cautions.append("本商品为演示数据中的虚构商品，购买前请以真实商品标签与实际成分为准")

    return {
        "score": round(score, 4),
        "match_reasons": reasons,
        "explanation_facts": facts,
        "cautions": cautions,
    }


def recommend_products(
    *,
    questionnaire: dict[str, Any],
    profile: dict[str, Any],
    feedback_history: list[dict[str, Any]] | None = None,
    limit: int = 3,
    catalog: Catalog | None = None,
) -> dict[str, Any]:
    """执行过滤 → 打分 → 多样性选择，返回可直接写入报告的结构化结果。"""
    catalog = catalog or load_catalog()
    questionnaire = questionnaire or {}
    profile = profile or {}
    limit = max(1, min(int(limit), 5))

    budget_min = questionnaire.get("budget_min_cny")
    budget_max = questionnaire.get("budget_max_cny")
    # 问卷来自 JSON 反序列化时可能是字符串数字，统一转 float 或忽略
    def _num(v: Any) -> float | None:
        try:
            return float(v) if v is not None and not isinstance(v, bool) else None
        except (TypeError, ValueError):
            return None

    budget_min, budget_max = _num(budget_min), _num(budget_max)
    intolerances = [str(t) for t in (questionnaire.get("intolerance_ingredients") or [])]
    fragrance_free = str(questionnaire.get("fragrance_preference") or "") == "fragrance_free"
    age = AGE_ASSUMED.get(str(questionnaire.get("age_range") or "25_34"), 18)
    feedback = _feedback_signals(list(feedback_history or []), catalog)

    counts = {"BUDGET": 0, "INTOLERANCE": 0, "FRAGRANCE": 0, "AGE": 0, "FEEDBACK": 0}
    excluded_examples: list[dict[str, Any]] = []
    candidates: list[tuple[float, str, dict[str, Any], dict[str, Any]]] = []
    for product in catalog.products:
        reasons = _filters_for_product(
            product,
            budget_min=budget_min,
            budget_max=budget_max,
            intolerances=intolerances,
            fragrance_free=fragrance_free,
            age=age,
            feedback=feedback,
        )
        if reasons:
            for r in reasons:
                counts[r["code"]] = counts.get(r["code"], 0) + 1
            if len(excluded_examples) < 12:
                excluded_examples.append({
                    "product_uid": product.get("product_uid"),
                    "reasons": [r["message"] for r in reasons],
                })
            continue
        scored = _score_product(product, questionnaire=questionnaire, profile=profile, feedback=feedback)
        candidates.append((scored["score"], str(product.get("product_uid") or ""), product, scored))

    candidates.sort(key=lambda item: (-item[0], item[1]))

    # 多样性选择：第 1 轮不同品牌 + 不同品类；第 2 轮允许同品类（品牌仍唯一）；
    # 第 3 轮不再放宽品牌——宁可少推荐，也不在同一份推荐里重复同一品牌（第十阶段优化：品牌唯一约束）。
    selected: list[tuple[Any, ...]] = []
    chosen_uids: set[str] = set()
    brand_counts: dict[str, int] = {}
    category_counts: dict[str, int] = {}
    for pass_no in (1, 2):
        for item in candidates:
            if len(selected) >= limit:
                break
            _, uid, product, _ = item
            if uid in chosen_uids:
                continue
            brand = str(product.get("brand_code") or product.get("brand") or "").strip().casefold()
            if brand and brand_counts.get(brand, 0) >= 1:
                continue
            category = str(product.get("category") or "")
            if pass_no == 1 and category_counts.get(category, 0) >= 1:
                continue
            selected.append(item)
            chosen_uids.add(uid)
            if brand:
                brand_counts[brand] = brand_counts.get(brand, 0) + 1
            category_counts[category] = category_counts.get(category, 0) + 1

    selected_payload: list[dict[str, Any]] = []
    for rank, (score, uid, product, scored) in enumerate(selected, start=1):
        price = float(product.get("price") or 0.0)
        selected_payload.append(
            {
                "rank": rank,
                "product_uid": uid,
                "name": product.get("name"),
                "brand": product.get("brand"),
                "brand_code": product.get("brand_code"),
                "category": product.get("category"),
                "category_label": CATEGORY_LABELS.get(str(product.get("category")), str(product.get("category"))),
                "price_cny": round(price, 2),
                "price_cents": int(round(price * 100)),
                "net_content_ml": product.get("net_content_ml"),
                "fragrance_level": product.get("fragrance_level"),
                "fragrance_label": FRAGRANCE_LABELS.get(str(product.get("fragrance_level") or "none")),
                "irritation_risk": product.get("irritation_risk"),
                "irritation_label": IRRITATION_LABELS.get(str(product.get("irritation_risk") or "low")),
                "efficacy_tags": list(product.get("efficacy_tags") or []),
                "free_from": list(product.get("free_from") or []),
                "is_demo": bool(product.get("is_demo", True)),
                "data_source": product.get("data_source"),
                "verified_real_product": False,
                "purchase_url": None,
                "score": round(float(score), 4),
                "match_reasons": scored["match_reasons"],
                "explanation_facts": scored["explanation_facts"],
                "cautions": scored["cautions"],
                "demo_notice": product.get("demo_notice") or DEMO_PRODUCT_NOTICE,
            }
        )

    notices = [
        DEMO_PRODUCT_NOTICE,
        "排序依据：护理目标匹配、发质 / 头皮适配、香精偏好、刺激风险与历史反馈；所有价格、成分与功效来自演示数据目录快照，模型未生成任何商品信息。",
    ]
    if not selected_payload:
        notices.append("在当前预算、不耐受成分与香精偏好等硬性条件下，目录内没有匹配的演示商品；系统不会编造商品推荐，建议放宽预算或咨询专业人士。")
    return {
        "catalog": catalog.public_info(),
        "generated_at": None,
        "request_context": {
            "budget_min_cny": budget_min,
            "budget_max_cny": budget_max,
            "intolerance_ingredients": intolerances,
            "fragrance_preference": str(questionnaire.get("fragrance_preference") or "no_preference"),
            "care_goals": [str(g) for g in (questionnaire.get("care_goals") or [])],
        },
        "filters": {
            "total_products": len(catalog.products) + len(catalog.excluded),
            "excluded_by_compliance": len(catalog.excluded),
            "compliance_excluded_uids": [str(e["product"].get("product_uid")) for e in catalog.excluded],
            "approved_products": len(catalog.products),
            "filtered_out": counts,
            "remaining_candidates": len(candidates),
        },
        "excluded_examples": excluded_examples,
        "selected": selected_payload,
        "notices": notices,
    }
