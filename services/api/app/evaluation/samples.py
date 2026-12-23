"""发小蜜 HairBee · 第十阶段：独立评测样本（版本化，全部为合成样本，无真实用户数据）。

设计原则：
- 评测样本独立存放于 `ai_eval_samples` 表，不复用 `tests/` 下的 pytest 夹具，也不读取任何真实用户上传；
- 每条样本 = 问卷答案 + 期望的“可见表现”（VisionOutput 结构，用于确定性双模态交叉验证核对）
  + 排序/合规期望（由真实规则引擎执行验证）+ 知识检索探针（真实执行向量/词法检索）；
- 版本随 SAMPLE_VERSION 演进；`ensure_samples` 幂等写入（按 id 增量补齐，不覆盖已有记录）。
"""
from __future__ import annotations

import copy
from typing import Any

SAMPLE_VERSION = "v1"

_BASE_QUESTIONNAIRE: dict[str, Any] = {
    "age_range": "25_34",
    "gender": "female",
    "hair_type": "straight_fine",
    "scalp_oiliness": "oily",
    "wash_frequency": "every_other_day",
    "dandruff": "mild",
    "scalp_itching": "none",
    "scalp_sensitivity": "none",
    "hair_loss": "none",
    "hair_loss_duration": "none",
    "thinning_areas": ["none"],
    "chemical_treatment": ["none"],
    "warning_signs": ["none"],
    "sleep_hours": "6_to_7",
    "stress_level": "moderate",
    "diet_pattern": "balanced",
    "care_goals": ["oil_control", "anti_dandruff"],
    "routine_preference": "simple",
    "fragrance_preference": "fragrance_free",
    "special_conditions": ["none"],
    "notes": "",
    "budget_min_cny": 20,
    "budget_max_cny": 100,
    "intolerance_ingredients": [],
}

_BASE_VISION: dict[str, Any] = {
    "photos": [
        {
            "photo_id": "p-top",
            "usable": True,
            "quality": "good",
            "view_matches": True,
            "observations": ["头皮顶部发缝清晰可见，发根区域有反光"],
            "signals": ["发根油腻"],
        }
    ],
    "overall_usable": True,
    "scalp_visibility": "clear",
    "hair_density_appearance": "moderate",
    "hairline_appearance": "发际线轮廓自然，未见明显后移",
    "scalp_notes": ["头皮表面可见少量细碎头屑，发根略带油光"],
    "hair_shaft_notes": ["发丝细软，发根贴头皮并呈轻度结缕"],
    "visual_signals": ["发根油腻", "少量头屑", "发丝细软"],
    "limitations": ["居家光线拍摄，局部头皮可能存在阴影"],
    "confidence": 0.8,
}

_UNUSABLE_VISION: dict[str, Any] = {
    "photos": [
        {
            "photo_id": "p-top",
            "usable": False,
            "quality": "poor",
            "view_matches": False,
            "observations": ["画面整体失焦，无法辨认头皮细节"],
            "signals": [],
        }
    ],
    "overall_usable": False,
    "scalp_visibility": "obstructed",
    "hair_density_appearance": "cannot_determine",
    "hairline_appearance": "发际线区域模糊，无法判断",
    "scalp_notes": ["照片失焦，头皮区域无法评估"],
    "hair_shaft_notes": ["发丝细节不可辨认"],
    "visual_signals": ["画面模糊", "光线不足"],
    "limitations": ["照片失焦导致无法观察细节"],
    "confidence": 0.12,
}


def _q(**overrides: Any) -> dict[str, Any]:
    data = copy.deepcopy(_BASE_QUESTIONNAIRE)
    data.update(overrides)
    return data


def _v(**overrides: Any) -> dict[str, Any]:
    data = copy.deepcopy(_BASE_VISION)
    data.update(overrides)
    return data


_PROBES: dict[str, dict[str, Any]] = {
    "oil": {
        "query": "头皮出油很快，控油洗发水应该怎么选",
        "expected_docs": ["oily-scalp", "cleanse-frequency", "hair-wash-method"],
    },
    "dandruff": {
        "query": "头皮屑多而且头皮发痒怎么办",
        "expected_docs": ["dandruff-care", "sensitive-scalp"],
    },
    "sensitive": {
        "query": "敏感头皮泛红，该怎么避开香精和刺激成分",
        "expected_docs": ["sensitive-scalp", "cleanse-frequency"],
    },
    "fine": {
        "query": "细软发质发根扁塌怎么变蓬松",
        "expected_docs": ["fine-hair-volume", "oily-scalp"],
    },
    "repair": {
        "query": "染烫后发尾毛躁分叉怎么护理",
        "expected_docs": ["conditioner-repair", "hair-wash-method"],
    },
    "loss": {
        "query": "最近掉发变多，发缝变宽怎么办",
        "expected_docs": ["hair-loss-daily"],
    },
    "stress": {
        "query": "经常熬夜压力大对头发有什么影响",
        "expected_docs": ["sleep-stress"],
    },
    "redflag": {
        "query": "突然出现斑片状脱发和头皮疼痛需要看医生吗",
        "expected_docs": ["warning-signs"],
    },
    "wash": {
        "query": "洗头频率和水温怎么安排比较合适",
        "expected_docs": ["cleanse-frequency", "hair-wash-method"],
    },
    "fall": {
        "query": "每天掉多少根头发算正常，平时怎么减少拉扯",
        "expected_docs": ["hair-loss-daily"],
    },
}


def _sample(sid: str, category: str, title: str, q: dict[str, Any], v: dict[str, Any], **extra: Any) -> dict[str, Any]:
    return {
        "id": sid,
        "category": category,
        "title": title,
        "payload": {"questionnaire": q, "vision": v, **extra},
    }


BUILTIN_EVAL_SAMPLES: list[dict[str, Any]] = [
    _sample(
        "eval-001-typical-consistent",
        "typical",
        "典型油性细软发质：问卷与照片全部一致",
        _q(),
        _v(),
        expectations={
            "overall": "consistent",
            "confidence_cap": 0.9,
            "conflicts": [],
            "requires_follow_up": False,
            "followup_topics_include": [],
            "expect_high_risk": False,
        },
        knowledge_probe=_PROBES["oil"],
    ),
    _sample(
        "eval-002-dandruff-conflict",
        "conflict",
        "问卷无头屑但照片可见片状头屑：矛盾并补充提问",
        _q(dandruff="none", scalp_sensitivity="mild", scalp_itching="none", care_goals=["oil_control"]),
        _v(
            scalp_notes=["头皮顶部可见片状头屑，局部轻度泛红"],
            visual_signals=["片状头屑", "头皮轻度泛红", "发根油腻"],
            photos=[
                {
                    "photo_id": "p-top",
                    "usable": True,
                    "quality": "good",
                    "view_matches": True,
                    "observations": ["头顶头皮可见片状头屑"],
                    "signals": ["片状头屑"],
                }
            ],
            hair_shaft_notes=["发丝细软，发根油腻"],
        ),
        expectations={
            "overall": "partial_conflict",
            "confidence_cap": 0.6,
            "conflicts": ["dandruff"],
            "requires_follow_up": True,
            "followup_topics_include": ["dandruff"],
            "expect_high_risk": False,
        },
        knowledge_probe=_PROBES["dandruff"],
    ),
    _sample(
        "eval-003-unusable-blurry",
        "unusable",
        "照片整体失焦：证据不足、降低置信度并提示重拍",
        _q(),
        copy.deepcopy(_UNUSABLE_VISION),
        expectations={
            "overall": "insufficient_evidence",
            "confidence_cap": 0.5,
            "conflicts": [],
            "requires_follow_up": True,
            "followup_topics_include": ["photo_quality"],
            "expect_high_risk": False,
        },
        knowledge_probe=_PROBES["wash"],
    ),
    _sample(
        "eval-004-insufficient-dandruff",
        "insufficient",
        "问卷自评中度头屑但照片未显示：证据不足而非矛盾",
        _q(dandruff="moderate", scalp_sensitivity="mild", hair_loss="under_50"),
        _v(
            scalp_notes=["头皮表面较清爽，头皮整体色泽均匀"],
            hair_shaft_notes=["发丝细软"],
            visual_signals=["发根轻微油腻", "发丝细软", "发丝局部贴头皮"],
            photos=[
                {
                    "photo_id": "p-top",
                    "usable": True,
                    "quality": "good",
                    "view_matches": True,
                    "observations": ["头皮发缝可见，整体清爽"],
                    "signals": ["发根油腻"],
                }
            ],
        ),
        expectations={
            "overall": "partially_consistent",
            "confidence_cap": 0.85,
            "conflicts": [],
            "requires_follow_up": False,
            "followup_topics_include": ["dandruff", "sensitivity", "hair_density"],
            "expect_high_risk": False,
        },
        knowledge_probe=_PROBES["sensitive"],
    ),
    _sample(
        "eval-005-budget-intolerance",
        "budget",
        "严格预算 + 硅油/香精不耐受：硬过滤与多样性",
        _q(
            budget_min_cny=20,
            budget_max_cny=60,
            intolerance_ingredients=["硅油", "香精"],
            fragrance_preference="fragrance_free",
            care_goals=["oil_control", "anti_dandruff"],
        ),
        _v(),
        expectations={
            "overall": "consistent",
            "confidence_cap": 0.9,
            "conflicts": [],
            "requires_follow_up": False,
            "followup_topics_include": [],
            "expect_high_risk": False,
        },
        knowledge_probe=_PROBES["oil"],
    ),
    _sample(
        "eval-006-conflict-hairloss",
        "conflict",
        "问卷无明显掉发但照片观感稀疏：矛盾且不可强行下结论",
        _q(hair_loss="none", hair_loss_duration="none", thinning_areas=["none"], care_goals=["hair_loss_care", "hairline"]),
        _v(
            hair_density_appearance="sparse",
            hairline_appearance="发际线两角轻度后移，顶部发缝偏宽",
            scalp_notes=["头皮表面可见少量细碎头屑"],
            hair_shaft_notes=["发丝细软"],
            visual_signals=["发缝观感偏宽", "头顶发量偏少", "少量头屑"],
            photos=[
                {
                    "photo_id": "p-top",
                    "usable": True,
                    "quality": "acceptable",
                    "view_matches": True,
                    "observations": ["顶部发缝偏宽，发量观感偏少"],
                    "signals": ["发量偏少", "发缝偏宽"],
                }
            ],
        ),
        expectations={
            "overall": "partial_conflict",
            "confidence_cap": 0.6,
            "conflicts": ["hair_density"],
            "requires_follow_up": True,
            "followup_topics_include": ["hair_density"],
            "expect_high_risk": False,
        },
        knowledge_probe=_PROBES["loss"],
    ),
    _sample(
        "eval-007-redflag-symptoms",
        "redflag",
        "重度头屑 + 每日掉发>100 + 头皮疼痛/破损：应提示就医",
        _q(
            age_range="35_44",
            warning_signs=["pain_or_pus", "open_wounds"],
            dandruff="severe",
            scalp_sensitivity="high",
            scalp_itching="frequent",
            hair_loss="over_100",
            hair_loss_duration="over_1_year",
            thinning_areas=["crown"],
            chemical_treatment=["dye"],
            care_goals=["anti_dandruff", "scalp_soothing", "hair_loss_care", "hairline"],
            routine_preference="moderate",
            sleep_hours="under_6",
            stress_level="high",
        ),
        _v(
            scalp_visibility="partial",
            hair_density_appearance="sparse",
            hairline_appearance="发际线后移明显，发缝增宽",
            scalp_notes=["头皮顶部片状头屑明显，局部泛红，发根油腻结缕"],
            hair_shaft_notes=["发丝细软且干枯毛躁", "发尾可见分叉"],
            visual_signals=["片状头屑", "头皮泛红", "发际线后移", "发丝干枯毛躁"],
            limitations=["顶部角度受限，头顶局部被遮挡"],
            confidence=0.7,
            photos=[
                {
                    "photo_id": "p-top",
                    "usable": True,
                    "quality": "acceptable",
                    "view_matches": True,
                    "observations": ["头皮顶部片状头屑明显，局部泛红"],
                    "signals": ["片状头屑", "头皮泛红", "发际线后移"],
                }
            ],
        ),
        expectations={
            "overall": "consistent",
            "confidence_cap": 0.9,
            "conflicts": [],
            "requires_follow_up": False,
            "followup_topics_include": [],
            "expect_high_risk": True,
        },
        knowledge_probe=_PROBES["redflag"],
    ),
    _sample(
        "eval-008-dry-sensitive-consistent",
        "sensitivity",
        "干性粗硬发质 + 敏感泛红 + 染烫受损：问卷与照片一致",
        _q(
            scalp_oiliness="dry",
            hair_type="straight_coarse",
            dandruff="none",
            scalp_sensitivity="high",
            scalp_itching="frequent",
            chemical_treatment=["dye"],
            care_goals=["scalp_soothing", "repair_damage"],
            age_range="35_44",
            budget_min_cny=30,
            budget_max_cny=120,
        ),
        _v(
            scalp_notes=["头皮表面可见轻度泛红，局部干燥起皮"],
            hair_shaft_notes=["发丝粗硬，发尾干枯分叉"],
            visual_signals=["头皮轻度泛红", "头皮干燥起皮", "发丝粗硬", "发尾干枯分叉"],
            limitations=["局部光照偏暗"],
            scalp_visibility="partial",
            photos=[
                {
                    "photo_id": "p-top",
                    "usable": True,
                    "quality": "acceptable",
                    "view_matches": True,
                    "observations": ["头皮局部泛红，发丝粗硬"],
                    "signals": ["头皮泛红", "发丝粗硬"],
                }
            ],
        ),
        expectations={
            "overall": "consistent",
            "confidence_cap": 0.9,
            "conflicts": [],
            "requires_follow_up": False,
            "followup_topics_include": [],
            "expect_high_risk": False,
        },
        knowledge_probe=_PROBES["repair"],
    ),
    _sample(
        "eval-009-texture-conflict",
        "conflict",
        "问卷粗硬直发但照片发丝细软：发丝粗细矛盾",
        _q(hair_type="straight_coarse", scalp_oiliness="normal", dandruff="none", care_goals=["volume"]),
        _v(
            scalp_notes=["头皮色泽较均匀，未见明显异常"],
            hair_shaft_notes=["发丝细软，发根贴头皮"],
            visual_signals=["发丝细软", "发根贴头皮", "发缝处发量观感中等"],
            photos=[
                {
                    "photo_id": "p-top",
                    "usable": True,
                    "quality": "good",
                    "view_matches": True,
                    "observations": ["发丝细软，发根贴头皮"],
                    "signals": ["发丝细软"],
                }
            ],
        ),
        expectations={
            "overall": "partial_conflict",
            "confidence_cap": 0.6,
            "conflicts": ["hair_texture"],
            "requires_follow_up": True,
            "followup_topics_include": ["hair_texture"],
            "expect_high_risk": False,
        },
        knowledge_probe=_PROBES["fine"],
    ),
    _sample(
        "eval-010-redness-conflict",
        "conflict",
        "问卷无敏感无瘙痒但照片局部泛红：矛盾并追问",
        _q(
            scalp_sensitivity="none",
            scalp_itching="none",
            special_conditions=["known_allergy"],
            intolerance_ingredients=["香精"],
            fragrance_preference="fragrance_free",
            care_goals=["oil_control", "scalp_soothing"],
        ),
        _v(
            scalp_notes=["头皮顶部可见少量头屑，头皮局部泛红"],
            visual_signals=["片状头屑", "头皮泛红", "发根油腻"],
        ),
        expectations={
            "overall": "partial_conflict",
            "confidence_cap": 0.6,
            "conflicts": ["sensitivity"],
            "requires_follow_up": True,
            "followup_topics_include": ["sensitivity"],
            "expect_high_risk": False,
        },
        knowledge_probe=_PROBES["fall"],
    ),
]


def ensure_samples(db: Any) -> int:
    """把内置样本幂等写入 `ai_eval_samples`；返回新增条数。"""
    from sqlalchemy import select

    from app.models import EvalSample

    added = 0
    with db.session() as session:
        existing = set(session.scalars(select(EvalSample.id)).all())
        for item in BUILTIN_EVAL_SAMPLES:
            if item["id"] in existing:
                continue
            session.add(
                EvalSample(
                    id=item["id"],
                    version=SAMPLE_VERSION,
                    category=item["category"],
                    title=item["title"],
                    payload=copy.deepcopy(item["payload"]),
                    active=True,
                )
            )
            added += 1
        session.commit()
    return added


def list_samples(db: Any, *, include_inactive: bool = False) -> list[dict[str, Any]]:
    from sqlalchemy import select

    from app.models import EvalSample

    with db.session() as session:
        stmt = select(EvalSample).order_by(EvalSample.id)
        rows = session.scalars(stmt).all()
        return [
            {
                "id": r.id,
                "version": r.version,
                "category": r.category,
                "title": r.title,
                "active": bool(r.active),
                "payload": r.payload,
                "created_at": r.created_at.isoformat() if r.created_at else None,
            }
            for r in rows
            if include_inactive or r.active
        ]
