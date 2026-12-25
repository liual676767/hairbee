"""Round 2 / Agent A：八题发质问卷的**后端权威副本**。

来源与约束
----------
- 题目内容与 ``apps/web/src/data/questionnaire.ts`` 的 ``diagnosisQuestions`` 人工对齐
  （按冻结文档要求「不要 import 前端代码，手写对齐的数据」）。
- 本文件不含任何商品、价格、成分或销量数据，只有题目文案与发质倾向权重 ``effects``。
- ``effects`` 的键只能是下列五种发质倾向之一：油性头皮 / 敏感头皮 / 头屑反复 /
  发丝受损 / 细软塌。权重为前端既有口径（1–3 分），本轮不改权重模型。
- 每道题额外提供 ``label`` 字段（等于 ``title``），便于按冻结契约 §2.2 的单行结构读取。
"""

from __future__ import annotations

from typing import Any

# 发质倾向枚举（与 apps/web/src/types/index.ts#HairProfileId 完全一致）
PROFILE_ORDER: tuple[str, ...] = (
    "oil_control",
    "sensitive_care",
    "anti_dandruff",
    "repair_damaged",
    "volume_balance",
)

QUESTIONNAIRE_VERSION = "web-diagnosis-8q-v1"

QUESTIONNAIRE_SOURCE = "发小蜜八题发质问卷（后端权威副本，手写对齐 apps/web DiagnosisQuestion）"


def _question(
    qid: str,
    eyebrow: str,
    title: str,
    description: str,
    options: list[dict[str, Any]],
) -> dict[str, Any]:
    return {
        "id": qid,
        "label": title,
        "eyebrow": eyebrow,
        "title": title,
        "description": description,
        "options": options,
    }


DIAGNOSIS_QUESTIONS: list[dict[str, Any]] = [
    _question(
        "scalpOil",
        "头皮状态",
        "洗完头多久开始明显出油？",
        "按最近一个月的日常状态选择，不必参考加班或旅行等特殊日子。",
        [
            {"value": "under_12h", "label": "不到半天", "hint": "午后发根已经成缕", "effects": {"oil_control": 3, "volume_balance": 1}},
            {"value": "one_day", "label": "约 1 天", "hint": "第二天早上就需要洗头", "effects": {"oil_control": 2}},
            {"value": "two_days", "label": "约 2 天", "hint": "第二天下午开始变油", "effects": {"oil_control": 1, "volume_balance": 1}},
            {"value": "three_days", "label": "3 天或更久", "hint": "头皮和头发都比较干", "effects": {"sensitive_care": 1, "repair_damaged": 1}},
        ],
    ),
    _question(
        "comfort",
        "头皮感受",
        "洗后或一天结束时，头皮最常是什么感受？",
        "同时考虑刺痒、紧绷，以及更换产品后的耐受反应。",
        [
            {"value": "comfortable", "label": "基本舒适", "hint": "没有明显紧绷、刺痒或泛红", "effects": {}},
            {"value": "reactive", "label": "容易紧绷或刺痛", "hint": "换新产品时更明显", "effects": {"sensitive_care": 3}},
            {"value": "itchy", "label": "经常发痒", "hint": "抓挠后可能有小颗粒", "effects": {"sensitive_care": 2, "anti_dandruff": 2}},
            {"value": "greasy", "label": "又油又闷", "hint": "发根贴头皮，头皮不透气", "effects": {"oil_control": 3, "volume_balance": 1}},
        ],
    ),
    _question(
        "dandruff",
        "头屑观察",
        "肩部或梳子上能看到头屑吗？",
        "自然光下观察即可，不需要刻意用力刮头皮。",
        [
            {"value": "none", "label": "几乎没有", "effects": {}},
            {"value": "occasional", "label": "偶尔少量", "hint": "换季时更明显", "effects": {"anti_dandruff": 2}},
            {"value": "frequent", "label": "经常可见", "hint": "细小白屑反复出现", "effects": {"anti_dandruff": 3, "sensitive_care": 1}},
            {"value": "large_flakes", "label": "有较大片屑", "hint": "可能伴随泛红或厚痂", "effects": {"anti_dandruff": 3, "sensitive_care": 2}},
        ],
    ),
    _question(
        "treatment",
        "染烫与发丝",
        "过去 12 个月染烫过几次？",
        "包括补染、漂发和拉直；发尾如果干燥分叉，可选更高频项。",
        [
            {"value": "none", "label": "没有", "effects": {}},
            {"value": "once", "label": "1 次", "effects": {"repair_damaged": 1}},
            {"value": "multiple", "label": "2 至 3 次", "effects": {"repair_damaged": 2, "sensitive_care": 1}},
            {"value": "frequent", "label": "4 次或更多", "hint": "含漂发、频繁补染", "effects": {"repair_damaged": 3, "sensitive_care": 1}},
        ],
    ),
    _question(
        "washFrequency",
        "洗发频率",
        "最近一个月通常多久洗一次头？",
        "按大多数日子的习惯选择，不计算运动后的临时清洗。",
        [
            {"value": "daily", "label": "几乎每天", "hint": "一天不洗就很难受", "effects": {"oil_control": 2, "sensitive_care": 1}},
            {"value": "alternate", "label": "隔天一次", "effects": {"oil_control": 1}},
            {"value": "twice_week", "label": "每周 2 次左右", "effects": {"volume_balance": 1}},
            {"value": "weekly_or_less", "label": "每周 1 次或更少", "hint": "头皮偏干或发丝较干", "effects": {"sensitive_care": 1, "repair_damaged": 1, "volume_balance": 1}},
        ],
    ),
    _question(
        "climate",
        "城市气候",
        "你所在城市今年的气候更接近哪种？",
        "跨城市生活时，以一年中居住时间更长的城市为准。",
        [
            {"value": "humid_hot", "label": "湿热、出汗多", "hint": "闷热季节长", "effects": {"oil_control": 2, "volume_balance": 1}},
            {"value": "dry_cold", "label": "干冷或湿度低", "hint": "秋冬容易起静电、干枯", "effects": {"sensitive_care": 1, "repair_damaged": 2}},
            {"value": "seasonal", "label": "换季温差明显", "hint": "头屑或刺痒常随季节波动", "effects": {"sensitive_care": 2, "anti_dandruff": 1}},
            {"value": "stable_mild", "label": "气候相对温和稳定", "effects": {}},
        ],
    ),
    _question(
        "stress",
        "作息压力",
        "最近一个月的作息与压力状态如何？",
        "熬夜和持续压力可能影响头皮舒适度，请选择最接近的状态。",
        [
            {"value": "low", "label": "作息规律、压力低", "effects": {}},
            {"value": "occasional", "label": "偶尔熬夜或压力大", "hint": "每周 1 至 2 次", "effects": {"oil_control": 1}},
            {"value": "frequent", "label": "经常熬夜或压力偏高", "hint": "每周 3 次以上", "effects": {"oil_control": 2, "sensitive_care": 1}},
            {"value": "severe", "label": "长期作息不规律、压力高", "effects": {"oil_control": 2, "sensitive_care": 2, "anti_dandruff": 1}},
        ],
    ),
    _question(
        "budget",
        "预算偏好",
        "单瓶洗发水更希望控制在哪个价格带？",
        "预算只影响同匹配度产品的排序，不会改变发质判断。",
        [
            {"value": "value", "label": "80 元以内", "hint": "高性价比优先", "effects": {}},
            {"value": "mid", "label": "80–120 元", "hint": "成分与价格兼顾", "effects": {}},
            {"value": "premium", "label": "120–200 元", "hint": "更关注配方与体验", "effects": {}},
            {"value": "flexible", "label": "200 元以上也可", "hint": "只要真正适合", "effects": {}},
        ],
    ),
]


def questionnaire_payload() -> dict[str, Any]:
    """返回问卷端点的响应体（深拷贝，避免调用方修改模块常量）。"""
    import copy

    return {
        "questions": copy.deepcopy(DIAGNOSIS_QUESTIONS),
        "total": len(DIAGNOSIS_QUESTIONS),
        "version": QUESTIONNAIRE_VERSION,
        "source": QUESTIONNAIRE_SOURCE,
        "profileOrder": list(PROFILE_ORDER),
    }


__all__ = [
    "DIAGNOSIS_QUESTIONS",
    "PROFILE_ORDER",
    "QUESTIONNAIRE_SOURCE",
    "QUESTIONNAIRE_VERSION",
    "questionnaire_payload",
]
