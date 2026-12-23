"""发小蜜 HairBee · 第十阶段：问卷自述 × 照片可见表现的双模态交叉验证。

原则（来自项目 AGENTS.md 与比赛要求）：
- 仅在问卷与照片**可见表现**同一主题上做一致性核对，不做医学诊断、不推断照片中看不到的东西；
- 一致 → 记录一致证据并保留较高置信度；
- 矛盾或证据不足 → 生成补充问题（follow_up_questions）、降低下游结论置信度上限；
- 照片不可用 / 视图不足 → 明确说明局限并给出可执行的重新拍摄提示，不强行下结论。
一切判定都是可复现的确定性规则，不调用模型，不产生额外费用。
"""
from __future__ import annotations

from typing import Any

TOPIC_LABELS = {
    "dandruff": "头屑",
    "oiliness": "头皮出油",
    "sensitivity": "头皮泛红/敏感",
    "hair_density": "掉发与发量",
    "hair_texture": "发丝粗细",
    "hair_damage": "发丝干枯/受损",
}

FOLLOW_UP = {
    "dandruff": "最近两周是否在头皮、发际线或肩部见到明显头屑或皮屑？洗头后多久出现？",
    "oiliness": "洗头后多久头皮开始出油、发根结缕？是否同时伴随头皮紧绷或起皮？",
    "sensitivity": "头皮是否有泛红、刺痒、紧绷或灼热感？是否在使用某些洗护产品后出现？",
    "hair_density": "近 3 个月每天掉发大约多少根？发缝或发际线是否持续变宽？",
    "hair_texture": "素发未造型时发丝是细软易贴头皮，还是粗硬蓬起？",
    "hair_damage": "近半年是否烫、染、漂或拉直过？发尾是否干枯、分叉、易断？",
}

_RESHOOT_ADVICE = (
    "请在自然光或充足白光下重新拍摄：镜头对焦清晰、正对头皮顶部发缝与发际线（建议 2 张及以上），"
    "头发保持自然干燥、未涂抹护发产品；若刚洗完头请等待至少 2 小时后再拍。"
)

_KEYWORDS = {
    "dandruff": ("头屑", "皮屑", "鳞屑", "屑片"),
    "oil": ("油腻", "泛油", "出油", "油光", "结缕", "油性", "油感"),
    "dry_scalp": ("干燥", "紧绷", "起皮", "干性"),
    "redness": ("泛红", "红斑", "红肿", "红点", "充血", "发红"),
    "sparse": ("稀疏", "发缝宽", "发缝增宽", "发缝变宽", "发际线后移", "密度偏低", "密度低", "发量少", "发量偏少", "细软稀疏"),
    "fine": ("细软", "发丝细"),
    "coarse": ("粗硬", "发丝粗"),
    "damage": ("干枯", "毛躁", "分叉", "炸毛", "易断", "受损", "枯黄", "缺水"),
}


def _vision_text(vision: dict[str, Any]) -> str:
    parts: list[str] = []
    for key in ("hairline_appearance",):
        parts.append(str(vision.get(key) or ""))
    for key in ("scalp_notes", "hair_shaft_notes", "visual_signals", "limitations"):
        value = vision.get(key)
        if isinstance(value, list):
            parts.extend(str(x) for x in value)
        elif value:
            parts.append(str(value))
    return " ".join(parts)


def _hits(text: str, topic: str) -> bool:
    return any(k in text for k in _KEYWORDS[topic])


def _topic(
    topic: str,
    *,
    q_text: str,
    p_text: str,
    status: str,
    note: str,
    confidence: str = "medium",
) -> dict[str, Any]:
    return {
        "topic": topic,
        "label": TOPIC_LABELS[topic],
        "questionnaire": q_text,
        "photo": p_text,
        "status": status,
        "confidence": confidence,
        "note": note,
    }


def cross_validate(questionnaire: dict[str, Any] | Any, vision: dict[str, Any] | Any) -> dict[str, Any]:
    """对照问卷与视觉观察输出，返回结构化的一致性 / 矛盾 / 补充问题清单。

    questionnaire / vision 可以是 pydantic 模型或 dict。
    """
    q = questionnaire.model_dump(mode="json") if hasattr(questionnaire, "model_dump") else dict(questionnaire or {})
    v = vision.model_dump(mode="json") if hasattr(vision, "model_dump") else dict(vision or {})

    usable = bool(v.get("overall_usable"))
    text = _vision_text(v)
    scalp_visibility = str(v.get("scalp_visibility") or "obstructed")
    density_appearance = str(v.get("hair_density_appearance") or "cannot_determine")
    photo_quality = "good"
    photos = v.get("photos") or []
    if photos:
        qualities = [str(p.get("quality") or "acceptable") for p in photos if isinstance(p, dict)]
        if any(qv == "poor" for qv in qualities):
            photo_quality = "partly_poor"
        if all(str(p.get("usable")) == "False" or p.get("usable") is False for p in photos):
            usable = False

    topics: list[dict[str, Any]] = []

    # ---- 1) 头屑 ----
    dandruff = str(q.get("dandruff") or "none")
    q_text = {
        "none": "问卷自评：无明显头屑",
        "mild": "问卷自评：轻度头屑",
        "moderate": "问卷自评：中度头屑",
        "severe": "问卷自评：重度头屑",
    }.get(dandruff, dandruff)
    photo_dandruff = _hits(text, "dandruff")
    p_text = "照片可见描述提及头屑/皮屑" if photo_dandruff else "照片可见描述未提及明显头屑"
    if not usable:
        topics.append(_topic("dandruff", q_text=q_text, p_text=p_text, status="insufficient",
                             note="照片质量不足以判断头屑情况，仅依据问卷记录，需补充清晰照片。", confidence="low"))
    elif dandruff == "none" and photo_dandruff:
        topics.append(_topic("dandruff", q_text=q_text, p_text=p_text, status="conflict",
                             note="照片可见头屑表现，但问卷自评无明显头屑：可能未被注意或照片受光线/产品残留影响，需要补充确认。", confidence="low"))
    elif dandruff != "none" and photo_dandruff:
        topics.append(_topic("dandruff", q_text=q_text, p_text=p_text, status="consistent",
                             note="问卷自评与照片可见头屑表现方向一致。", confidence="high" if scalp_visibility == "clear" else "medium"))
    elif dandruff in ("moderate", "severe") and not photo_dandruff:
        topics.append(_topic("dandruff", q_text=q_text, p_text=p_text, status="insufficient",
                             note="问卷自评头屑较明显，但照片未能清晰显示（可能被头发遮挡、刚洗头或光线不足），不判定为矛盾。", confidence="low"))
    else:
        topics.append(_topic("dandruff", q_text=q_text, p_text=p_text, status="consistent",
                             note="问卷自评头屑轻微或无明显头屑，照片未见明确头屑描述，两者无矛盾。", confidence="medium"))

    # ---- 2) 出油 ----
    oiliness = str(q.get("scalp_oiliness") or "unsure")
    q_text = {
        "very_oily": "问卷自评：头皮极易出油",
        "oily": "问卷自评：头皮偏油",
        "normal": "问卷自评：头皮出油正常",
        "dry": "问卷自评：头皮偏干",
        "unsure": "问卷自评：不确定头皮类型",
    }.get(oiliness, oiliness)
    oily_q = oiliness in ("oily", "very_oily")
    dry_q = oiliness == "dry"
    photo_oily = _hits(text, "oil")
    photo_dry = _hits(text, "dry_scalp")
    if not usable:
        topics.append(_topic("oiliness", q_text=q_text, p_text="照片不可用", status="insufficient",
                             note="照片质量不足，无法核对出油表现。", confidence="low"))
    elif oily_q and photo_oily:
        topics.append(_topic("oiliness", q_text=q_text, p_text="照片可见描述提及出油/结缕", status="consistent",
                             note="问卷自评偏油与照片可见出油表现一致。", confidence="high"))
    elif oily_q and photo_dry and not photo_oily:
        topics.append(_topic("oiliness", q_text=q_text, p_text="照片可见描述提及干燥/紧绷/起皮", status="conflict",
                             note="问卷自评出油偏多，但照片可见干燥表现，可能为混合性头皮或受清洁/光线影响，需补充确认后再判断。", confidence="low"))
    elif dry_q and photo_oily:
        topics.append(_topic("oiliness", q_text=q_text, p_text="照片可见描述提及出油/结缕", status="conflict",
                             note="问卷自评头皮偏干，但照片可见出油表现，可能受拍摄前清洁状态影响，需要补充确认。", confidence="low"))
    elif oily_q and not photo_oily:
        topics.append(_topic("oiliness", q_text=q_text, p_text="照片未见明确出油描述", status="insufficient",
                             note="问卷自评偏油，但照片未能清晰反映（可能刚洗头或光线影响），不判定为矛盾。", confidence="medium"))
    elif dry_q and photo_dry:
        topics.append(_topic("oiliness", q_text=q_text, p_text="照片可见描述提及干燥表现", status="consistent",
                             note="问卷自评偏干与照片可见干燥表现一致。", confidence="medium"))
    else:
        topics.append(_topic("oiliness", q_text=q_text, p_text="照片未见明确异常出油或干燥", status="consistent",
                             note="问卷与照片在出油方面未发现矛盾。", confidence="medium"))

    # ---- 3) 敏感 / 泛红 ----
    sensitivity = str(q.get("scalp_sensitivity") or "none")
    itching = str(q.get("scalp_itching") or "none")
    q_text = f"问卷自评：头皮敏感度 { {'none': '不敏感', 'mild': '轻度敏感', 'high': '高度敏感'}.get(sensitivity, sensitivity) }、瘙痒 { {'none': '无', 'occasional': '偶发', 'frequent': '频繁'}.get(itching, itching) }"
    photo_red = _hits(text, "redness")
    if not usable:
        topics.append(_topic("sensitivity", q_text=q_text, p_text="照片不可用", status="insufficient",
                             note="照片质量不足，无法观察泛红/刺激表现。", confidence="low"))
    elif sensitivity == "none" and itching == "none" and photo_red:
        topics.append(_topic("sensitivity", q_text=q_text, p_text="照片可见描述提及泛红/红斑", status="conflict",
                             note="照片可见泛红表现，但问卷自评无敏感和瘙痒：可能与刚洗头、抓挠或光线有关，需要补充确认。", confidence="low"))
    elif (sensitivity in ("mild", "high") or itching in ("occasional", "frequent")) and photo_red:
        topics.append(_topic("sensitivity", q_text=q_text, p_text="照片可见描述提及泛红/红斑", status="consistent",
                             note="问卷自评敏感/瘙痒与照片可见泛红方向一致，建议温和护理并观察。", confidence="high"))
    elif sensitivity in ("mild", "high") or itching in ("occasional", "frequent"):
        topics.append(_topic("sensitivity", q_text=q_text, p_text="照片未见明确泛红描述", status="insufficient",
                             note="问卷自评有敏感/瘙痒，但照片未能显示（泛红可呈间歇性），不判定为矛盾。", confidence="medium"))
    else:
        topics.append(_topic("sensitivity", q_text=q_text, p_text="照片未见明确泛红描述", status="consistent",
                             note="问卷与照片均未提示明显泛红/敏感。", confidence="medium"))

    # ---- 4) 掉发与发量 ----
    hair_loss = str(q.get("hair_loss") or "none")
    thinning = [str(t) for t in (q.get("thinning_areas") or []) if str(t) != "none"]
    q_has_loss = hair_loss in ("under_50", "50_to_100", "over_100") or bool(thinning)
    q_text = f"问卷自评：掉发量 { {'none': '无明显掉发', 'under_50': '每日少于 50 根', '50_to_100': '每日 50–100 根', 'over_100': '每日超过 100 根', 'unsure': '不确定'}.get(hair_loss, hair_loss) }" + (f"，稀疏区域：{'、'.join(thinning)}" if thinning else "")
    photo_sparse = _hits(text, "sparse") or density_appearance == "sparse"
    if photo_sparse:
        p_text = "照片可见描述提示发量偏稀/发缝或发际线观感稀疏"
    elif density_appearance == "dense":
        p_text = "照片观感发量浓密"
    elif density_appearance == "moderate":
        p_text = "照片观感发量中等"
    else:
        p_text = "照片未明确描述发量稀疏（发量无法确定或未提及）"
    if not usable:
        topics.append(_topic("hair_density", q_text=q_text, p_text="照片不可用", status="insufficient",
                             note="照片质量不足，无法核对发量观感。", confidence="low"))
    elif not q_has_loss and hair_loss != "unsure" and photo_sparse:
        topics.append(_topic("hair_density", q_text=q_text, p_text=p_text, status="conflict",
                             note="照片观感提示发量偏稀，但问卷自评没有明显掉发或稀疏困扰；可能与拍摄角度、发型分缝或先天发量有关，需要补充确认而非直接下结论。", confidence="low"))
    elif q_has_loss and photo_sparse:
        topics.append(_topic("hair_density", q_text=q_text, p_text=p_text, status="consistent",
                             note="问卷自评掉发/稀疏与照片可见发量偏稀方向一致。", confidence="high" if scalp_visibility == "clear" else "medium"))
    elif q_has_loss and not photo_sparse:
        topics.append(_topic("hair_density", q_text=q_text, p_text=p_text, status="insufficient",
                             note="问卷自评有掉发/稀疏困扰，但照片未能显示（早期稀疏或遮挡时照片可不明显），不判定为矛盾。", confidence="medium"))
    else:
        topics.append(_topic("hair_density", q_text=q_text, p_text=p_text, status="consistent",
                             note="问卷与照片在发量方面未发现矛盾。", confidence="medium"))

    # ---- 5) 发丝粗细 ----
    hair_type = str(q.get("hair_type") or "")
    photo_fine = _hits(text, "fine")
    photo_coarse = _hits(text, "coarse")
    q_fine = hair_type == "straight_fine"
    q_coarse = hair_type == "straight_coarse"
    q_text_map = {
        "straight_fine": "问卷自评：细软直发",
        "straight_medium": "问卷自评：中等直发",
        "straight_coarse": "问卷自评：粗硬直发",
        "wavy": "问卷自评：微卷",
        "curly": "问卷自评：卷发",
        "coily": "问卷自评：紧密卷发",
    }
    q_text = q_text_map.get(hair_type, hair_type)
    if not usable:
        topics.append(_topic("hair_texture", q_text=q_text, p_text="照片不可用", status="insufficient",
                             note="照片质量不足，无法核对发丝粗细观感。", confidence="low"))
    elif photo_fine and q_coarse:
        topics.append(_topic("hair_texture", q_text=q_text, p_text="照片可见描述提示发丝细软", status="conflict",
                             note="照片观感发丝细软与问卷自评粗硬不一致，可能受拍摄距离/湿度影响，需补充确认。", confidence="low"))
    elif photo_coarse and q_fine:
        topics.append(_topic("hair_texture", q_text=q_text, p_text="照片可见描述提示发丝粗硬", status="conflict",
                             note="照片观感发丝粗硬与问卷自评细软不一致，需补充确认。", confidence="low"))
    elif (photo_fine and q_fine) or (photo_coarse and q_coarse):
        topics.append(_topic("hair_texture", q_text=q_text, p_text="照片可见描述与问卷自评的粗细方向一致", status="consistent",
                             note="问卷自评与照片可见发丝粗细方向一致。", confidence="medium"))
    else:
        topics.append(_topic("hair_texture", q_text=q_text, p_text="照片未见明确发丝粗细描述", status="insufficient",
                             note="照片未能清晰反映发丝粗细观感（发丝直径在照片上难以准确量化），仅作参考，不判定为矛盾。", confidence="low"))

    # ---- 6) 干枯 / 受损 ----
    chemical = [str(c) for c in (q.get("chemical_treatment") or []) if str(c) != "none"]
    q_text = f"问卷自评：{'有烫染/漂/拉直经历（' + '、'.join(chemical) + '）' if chemical else '无烫染/漂/拉直经历'}"
    photo_damage = _hits(text, "damage")
    if not usable:
        topics.append(_topic("hair_damage", q_text=q_text, p_text="照片不可用", status="insufficient",
                             note="照片质量不足，无法观察发丝干枯/受损表现。", confidence="low"))
    elif chemical and photo_damage:
        topics.append(_topic("hair_damage", q_text=q_text, p_text="照片可见描述提及干枯/毛躁/分叉", status="consistent",
                             note="问卷烫染经历与照片可见受损表现方向一致。", confidence="high"))
    elif chemical and not photo_damage:
        topics.append(_topic("hair_damage", q_text=q_text, p_text="照片未见明确干枯/受损描述", status="insufficient",
                             note="问卷有烫染经历但照片未见明显干枯表现（可能护理良好或仅未提及），不判定为矛盾。", confidence="medium"))
    elif not chemical and photo_damage:
        topics.append(_topic("hair_damage", q_text=q_text, p_text="照片可见描述提及干枯/毛躁/分叉", status="insufficient",
                             note="照片可见干枯/毛躁表现，但问卷未报告烫染经历（也可能来自热造型、日晒或洗护习惯），需要补充确认原因。", confidence="medium"))
    else:
        topics.append(_topic("hair_damage", q_text=q_text, p_text="照片未见明确干枯/受损描述", status="consistent",
                             note="问卷与照片均未提示明显发丝受损。", confidence="medium"))

    consistent = [t for t in topics if t["status"] == "consistent"]
    conflicts = [t for t in topics if t["status"] == "conflict"]
    insufficient = [t for t in topics if t["status"] == "insufficient"]

    follow_ups: list[dict[str, str]] = []
    for t in conflicts + insufficient:
        if t["topic"] in FOLLOW_UP:
            follow_ups.append({
                "id": f"followup_{t['topic']}",
                "topic": t["topic"],
                "label": t["label"],
                "question": FOLLOW_UP[t["topic"]],
                "reason": "conflict" if t["status"] == "conflict" else "insufficient_visual_evidence",
            })

    photo_advice: list[str] = []
    if not usable:
        photo_advice.append("当前照片不足以支持可靠的可见表现分析：" + _RESHOOT_ADVICE)
        follow_ups.append({
            "id": "followup_reshoot",
            "topic": "photo_quality",
            "label": "重新拍摄",
            "question": _RESHOOT_ADVICE,
            "reason": "photo_unusable",
        })
    elif photo_quality == "partly_poor" or scalp_visibility != "clear":
        photo_advice.append("部分照片清晰度不足或头皮被遮挡：" + _RESHOOT_ADVICE)
    for lim in (v.get("limitations") or [])[:3]:
        text_lim = str(lim).strip()
        if text_lim:
            photo_advice.append(f"视觉模型自述局限：{text_lim}")

    if conflicts:
        overall = "partial_conflict"
        cap: float | None = 0.6
        summary = f"问卷与照片在 {len(conflicts)} 个主题上存在不一致（{'、'.join(t['label'] for t in conflicts)}），已降低结论置信度上限至 0.60 并提出 {len(follow_ups)} 个补充问题；本报告不给出确定性结论。"
    elif not usable:
        overall = "insufficient_evidence"
        cap = 0.5
        summary = "照片总体不可用于可靠观察，结论主要依据问卷自述，置信度上限 0.50；已给出重新拍摄提示，请补充清晰照片后再评估。"
    elif insufficient:
        overall = "partially_consistent"
        cap = 0.85
        summary = f"问卷与照片在 {len(consistent)} 个主题上一致，{len(insufficient)} 个主题因照片证据不足暂无法核对；未发现直接矛盾，结论置信度上限 0.85。"
    else:
        overall = "consistent"
        cap = 0.9
        summary = f"问卷自述与照片可见表现在 {len(consistent)} 个可核对主题上方向一致，未发现矛盾。以上为可见表现的一致性核对，不构成医学诊断。"

    return {
        "schema_version": "1.0",
        "method": "deterministic_rules_over_vision_observations",
        "overall": overall,
        "summary": summary,
        "confidence_cap": cap,
        "requires_follow_up": bool(conflicts) or not usable,
        "vision_usable": usable,
        "scalp_visibility": scalp_visibility,
        "topics": topics,
        "consistent_evidence": [
            {"topic": t["topic"], "label": t["label"], "questionnaire": t["questionnaire"], "photo": t["photo"], "note": t["note"]}
            for t in consistent
        ],
        "conflicts": [
            {"topic": t["topic"], "label": t["label"], "questionnaire": t["questionnaire"], "photo": t["photo"], "note": t["note"], "confidence": t["confidence"]}
            for t in conflicts
        ],
        "insufficient_evidence": [
            {"topic": t["topic"], "label": t["label"], "note": t["note"]}
            for t in insufficient
        ],
        "follow_up_questions": follow_ups,
        "photo_advice": photo_advice,
        "disclaimer": "交叉验证只比较问卷自述与照片可见描述的一致性，照片受光线、角度、清洁状态影响，不能替代医生或皮肤科诊断。",
    }
