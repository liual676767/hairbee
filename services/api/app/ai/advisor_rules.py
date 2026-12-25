"""AI 顾问的规则降级引擎（无模型密钥 / 模型失败 / 输出不合法时使用）。

设计依据
--------
- 冻结契约：`docs/round2/INTERFACE_FREEZE.md` §2.2-1；
- 意图分类移植自 Web 前端 `apps/web/src/domain/advisor.ts`（11 类关键意图：成分、推荐理由、
  出油、头屑、敏感、染烫受损、细软塌、历史趋势、见效周期、21 天计划、用法/频率、预算…）；
- **诚实约束**：后端不查商品库、也读不到用户的报告，因此规则回复不使用「你的报告显示…」
  一类只有前端 mock 才能支撑的说法，只在调用方显式传入 `available_products` 白名单时引用商品 ID；
  每条规则回复都带 ``disclaimer: true`` 并在正文末尾注明「本次为内置规则建议，未调用在线大模型」，
  绝不冒充模型输出。
"""

from __future__ import annotations

import json
import logging
from typing import Any, Iterable

logger = logging.getLogger("hairbee.ai.advisor_rules")

# 与冻结契约 GET /api/v1/advisor/messages 的默认建议保持一致
ADVISOR_SUGGESTIONS: list[str] = [
    "为什么给我推荐这款？",
    "头皮出油快怎么办？",
    "洗头频率要调整吗？",
    "帮我安排这周的洗护",
]

RULE_NOTICE = "（本次为内置规则建议，未调用在线大模型；模型接入后可以得到更贴合你情况的回答。）"

# 成分速查（与 Web 端 apps/web/src/data/ingredients.ts 的公开条目对齐；仅作为解释性知识）
INGREDIENTS: dict[str, dict[str, str]] = {
    "amino-acid": {
        "name": "氨基酸表活",
        "verdict": "good",
        "what": "以氨基酸为亲水头的表面活性剂，泡沫细腻，脱脂力通常比皂基、硫酸盐表活更温和。",
        "note": "适合油性、敏感头皮作为日常清洁主力；大油头可搭配周期性深层清洁，不必天天用强清洁。",
    },
    "pca-zinc": {
        "name": "PCA 锌",
        "verdict": "good",
        "what": "一种锌盐，常见于控油型头皮护理配方，帮助减少头皮油腻与异味感。",
        "note": "控油感受因人而异，建议连续使用 2–4 周观察，不要频繁更换产品。",
    },
    "panthenol": {
        "name": "泛醇（维生素 B5）",
        "verdict": "good",
        "what": "维生素 B5 的稳定形式，可附着在发丝与头皮表面形成保湿层，改善干涩与洗后紧绷。",
        "note": "洗护产品中常见，通常耐受性良好，对敏感头皮与受损发丝都算友好。",
    },
    "ceramide": {
        "name": "神经酰胺",
        "verdict": "good",
        "what": "头皮角质层脂质的重要组成，帮助维持屏障完整，减少水分流失。",
        "note": "更适合敏感、干燥或换季不稳的头皮；需要连续使用才能感受到变化。",
    },
    "asiaticoside": {
        "name": "积雪草苷",
        "verdict": "good",
        "what": "积雪草提取物中的活性成分，常用于舒缓型头皮护理，帮助缓解刺痒与紧绷感。",
        "note": "若头皮有破损、明显红肿或渗液，请先就医，不要只依赖洗护产品。",
    },
    "caffeine": {
        "name": "咖啡因",
        "verdict": "good",
        "what": "常与蓬松、活力类头皮配方搭配，帮助发根保持清爽支撑感。",
        "note": "蓬松效果更多来自整体配方与吹整方式，建议配合低温逆吹发根。",
    },
    "keratin": {
        "name": "水解角蛋白",
        "verdict": "good",
        "what": "小分子蛋白，可附着在受损毛鳞片处，改善干枯、分叉的手感与光泽。",
        "note": "重点涂抹发中至发尾，避开头皮；染烫后可规律做集中护理。",
    },
    "glycerin": {
        "name": "甘油",
        "verdict": "good",
        "what": "吸湿性保湿剂，帮助洗后维持头皮与发丝的水润感，降低清洁后的干绷。",
        "note": "温和友好，适合多数发质，也是敏感头皮配方中的常见成分。",
    },
    "salicylic": {
        "name": "水杨酸",
        "verdict": "caution",
        "what": "脂溶性 β-羟基酸，常见于去屑、控油配方，帮助清理头皮角质与油脂堆积。",
        "note": "孕期、哺乳期或正在使用处方外用药时先咨询专业人士；不建议与多种强功效产品高频叠加。",
    },
    "piroctone": {
        "name": "吡罗克酮乙醇胺盐",
        "verdict": "caution",
        "what": "通过帮助抑制马拉色菌过度繁殖来减少头屑，常见于周期性去屑配方。",
        "note": "建议按产品说明周期使用；若头屑持续加重或伴随红斑、渗液，请及时就医。",
    },
    "selenium": {
        "name": "二硫化硒",
        "verdict": "caution",
        "what": "常见的抗屑功效成分，多用于周期性护理产品，需要严格控制接触时间。",
        "note": "严格按说明书控制用量、频率与停留时间；避免入眼，头皮破损时勿用。",
    },
    "silicone": {
        "name": "硅油",
        "verdict": "caution",
        "what": "在发丝表面形成轻薄保护膜，减少毛躁与打结，让梳理更顺滑。",
        "note": "并不是「有害成分」；油性、细软发质建议只用于发中至发尾，避免接触发根。",
    },
    "sulfate": {
        "name": "硫酸盐表活",
        "verdict": "caution",
        "what": "起泡丰富、去脂力强的阴离子表面活性剂，常见于清爽型洗发产品。",
        "note": "健康油性头皮可偶尔使用；敏感、屏障受损或刚做完染烫时，优先选择氨基酸表活。",
    },
    "alcohol": {
        "name": "变性乙醇",
        "verdict": "caution",
        "what": "常用作溶剂，带来清爽、快干的肤感，但高浓度时可能加重干燥与紧绷。",
        "note": "头皮紧绷、刺痒或屏障不稳时，尽量选择酒精排名靠后的配方。",
    },
    "fragrance": {
        "name": "香精",
        "verdict": "caution",
        "what": "香气来源，成分表中常以「香精 / Parfum」标注，可能包含多种致敏原。",
        "note": "首次使用新产品建议先在耳后做局部测试；敏感期优先选择低致敏香或无香配方。",
    },
}

INGREDIENT_IDS = frozenset(INGREDIENTS)

# 允许前端跳转的站内路由（与 Web 路由对齐，避免模型或规则生成任意链接）
ALLOWED_LINKS = {
    "/checkin",
    "/history",
    "/products",
    "/ingredients",
    "/report",
}

_SUGGESTIONS_BY_INTENT: dict[str, list[str]] = {
    "oil": ["需要每天洗头吗？", "为什么发根还是塌？", "帮我安排这周的洗护"],
    "dandruff": ["去屑成分用多久能改善？", "可以每天用吗？"],
    "sensitive": ["敏感头皮怎么洗头？", "低致敏香是什么？"],
    "damaged": ["发膜一周用几次？", "头皮油发尾干怎么办？"],
    "volume": ["可以两款交替用吗？", "为什么发根还是塌？"],
    "frequency": ["帮我安排这周的洗护", "早上洗还是晚上洗？"],
    "budget": ["它和榜首差在哪？", "怎么用更省？"],
    "recommendation": ["榜首这款怎么用？", "有更平价的吗？", "为什么不是最贵的那款？"],
    "ingredient": ["看看我的成分重点", "水杨酸安全吗？", "硅油会堵毛囊吗？"],
    "plan": ["带我去打卡", "第 7 天看什么？"],
    "duration": ["帮我安排这周的洗护", "看看我的历史趋势"],
    "history": ["多久复测一次？", "帮我安排这周的洗护"],
    "usage": ["需要每天洗头吗？", "可以两款交替用吗？"],
    "compare": ["有更平价的吗？", "榜首这款怎么用？"],
    "report": ["那我现在最该注意什么？", "多久复测一次？"],
    "wash_time": ["洗头频率要调整吗？", "帮我安排这周的洗护"],
    "checkin": ["第 7 天看什么？", "帮我安排这周的洗护"],
    "stages": ["帮我安排这周的洗护", "多久复测一次？"],
    "greeting": ADVISOR_SUGGESTIONS[:3],
    "default": ["为什么给我推荐这款？", "头皮出油快怎么办？", "看看我的成分重点"],
}

_INGREDIENT_SYNONYMS: list[tuple[tuple[str, ...], str]] = [
    (("香精", "香味", "香气", "香氛", "无香", "低敏香"), "fragrance"),
    (("硅油", "聚二甲基硅氧烷", "硅氧烷"), "silicone"),
    (("酒精", "乙醇"), "alcohol"),
    (("硫酸盐", "sls", "sles", "皂基"), "sulfate"),
    (("泛醇", "b5", "维生素b"), "panthenol"),
    (("神经酰胺",), "ceramide"),
    (("积雪草",), "asiaticoside"),
    (("咖啡因",), "caffeine"),
    (("角蛋白",), "keratin"),
    (("甘油",), "glycerin"),
    (("水杨酸",), "salicylic"),
    (("吡罗克酮", "oct", "去屑成分"), "piroctone"),
    (("二硫化硒", "硒"), "selenium"),
    (("pca", "锌"), "pca-zinc"),
    (("氨基酸", "氨基酸表活"), "amino-acid"),
]


def _has_any(text: str, words: Iterable[str]) -> bool:
    return any(word in text for word in words)


def detect_ingredient(text: str) -> str | None:
    """识别用户提到的成分；「香」单独出现时也按香精处理（与前端规则一致）。"""
    for words, ingredient_id in _INGREDIENT_SYNONYMS:
        if _has_any(text, words):
            return ingredient_id
    return None


def classify_intent(text: str) -> str:
    """规则意图分类。顺序与前端 `buildAdvisorReply` 保持一致，先命中先返回。"""
    lowered = text.strip().lower()
    if not lowered:
        return "default"
    if "成分" in lowered or detect_ingredient(lowered):
        return "ingredient"
    if _has_any(lowered, ("带我去打卡", "去打卡", "打开打卡")):
        return "checkin"
    if _has_any(lowered, ("推荐", "哪款", "哪瓶", "买什么", "为什么", "首选", "适合我", "适合哪")):
        return "recommendation"
    if _has_any(lowered, ("出油", "油", "控油", "油腻", "扁塌", "贴头皮")):
        return "oil"
    if _has_any(lowered, ("头屑", "屑", "发痒", "痒")):
        return "dandruff"
    if _has_any(lowered, ("敏感", "泛红", "刺痒", "紧绷", "刺痛", "屏障")):
        return "sensitive"
    if _has_any(lowered, ("染", "烫", "受损", "干枯", "分叉", "毛躁", "漂", "发膜")):
        return "damaged"
    if _has_any(lowered, ("蓬松", "细软", "塌", "发量", "颅顶")):
        return "volume"
    if _has_any(lowered, ("历史趋势", "历史报告", "趋势曲线", "看趋势", "看看趋势")):
        return "history"
    if _has_any(lowered, ("多久", "见效", "改善", "复测", "几次才")):
        return "duration"
    if _has_any(lowered, ("第 7 天", "第7天", "屏障观察", "成分复盘", "趋势证书", "勋章")):
        return "stages"
    if _has_any(lowered, ("打卡", "计划", "安排", "本周", "这周", "节奏", "怎么护", "日常")):
        return "plan"
    if _has_any(lowered, ("怎么用", "用法", "怎么洗", "每天用", "交替", "轮换", "怎么选")):
        return "usage"
    if _has_any(lowered, ("差在哪", "区别", "对比", "哪款更")):
        return "compare"
    if _has_any(lowered, ("预算", "价格", "便宜", "平价", "性价比", "贵")):
        return "budget"
    if _has_any(lowered, ("报告", "得分", "分数", "置信", "准不准", "准吗", "怎么算", "依据")):
        return "report"
    if _has_any(lowered, ("早上洗", "晚上洗", "睡前洗", "几点洗")):
        return "wash_time"
    if _has_any(lowered, ("洗头", "频率", "多久洗", "水温", "吹干", "怎么洗")):
        return "frequency"
    if _has_any(lowered, ("你好", "嗨", "在吗", "hi", "hello", "小蜜")):
        return "greeting"
    return "default"


def _haystack(product: Any) -> str:
    if isinstance(product, dict):
        parts: list[str] = []
        for key in ("id", "name", "shortName", "brand", "descriptor", "category"):
            value = product.get(key)
            if isinstance(value, str):
                parts.append(value)
        tags = product.get("tags")
        if isinstance(tags, list):
            parts.extend(str(t) for t in tags)
        return " ".join(parts).lower()
    return str(product).lower()


def pick_products(
    available_products: Iterable[Any] | None,
    keywords: Iterable[str],
    limit: int = 3,
    *,
    max_price: float | None = None,
    cheapest_first: bool = False,
) -> list[str]:
    """从调用方给的商品白名单里挑选候选 ID。

    后端不查商品库（契约要求），默认白名单为空 → 返回空列表，绝不自造商品 ID。
    ``cheapest_first`` 用于预算类意图：同匹配度里优先价格更轻的选项。
    """
    if not available_products:
        return []
    wanted = [k.lower() for k in keywords if k]
    candidates: list[tuple[str, float | None]] = []
    seen: set[str] = set()
    for product in available_products:
        pid = product.get("id") if isinstance(product, dict) else None
        if not isinstance(pid, str) or not pid.strip() or pid in seen:
            continue
        price: float | None = None
        if isinstance(product, dict):
            raw_price = product.get("price")
            if isinstance(raw_price, (int, float)) and not isinstance(raw_price, bool):
                price = float(raw_price)
            if max_price is not None and price is not None and price > max_price:
                continue
        haystack = _haystack(product)
        if wanted and not any(keyword in haystack for keyword in wanted):
            continue
        seen.add(pid)
        candidates.append((pid, price))
    if cheapest_first:
        candidates.sort(key=lambda item: (item[1] is None, item[1] if item[1] is not None else 0.0))
    return [pid for pid, _price in candidates[:limit]]


def _reply(
    text: str,
    *,
    intent: str,
    product_ids: list[str] | None = None,
    ingredient_ids: list[str] | None = None,
    link: dict[str, str] | None = None,
    suggestions: list[str] | None = None,
) -> dict[str, Any]:
    reply: dict[str, Any] = {
        "role": "assistant",
        "text": f"{text.rstrip()}\n\n{RULE_NOTICE}",
        "productIds": [pid for pid in (product_ids or []) if pid],
        "ingredientIds": [iid for iid in (ingredient_ids or []) if iid in INGREDIENT_IDS],
        "suggestions": list(suggestions or _SUGGESTIONS_BY_INTENT.get(intent, ADVISOR_SUGGESTIONS[:3])),
        "disclaimer": True,
    }
    if link:
        reply["link"] = dict(link)
    return reply


def _ingredient_reply(text: str, available_products: Iterable[Any] | None, ingredient_id: str | None) -> dict[str, Any]:
    if ingredient_id and ingredient_id in INGREDIENTS:
        item = INGREDIENTS[ingredient_id]
        tone = (
            "它属于比较温和、友好的成分，可以作为日常护理的一部分。"
            if item["verdict"] == "good"
            else "它不是「不能用」，而是要看你的发质与使用频率。"
        )
        return _reply(
            f"你问的是「{item['name']}」。\n\n{item['what']}\n\n{tone}{item['note']}\n\n"
            "成分只是配方的一部分，实际感受还和浓度、复配与使用频率有关；先从低频率开始观察更稳妥。",
            intent="ingredient",
            ingredient_ids=[ingredient_id],
            product_ids=pick_products(available_products, [item["name"], ingredient_id]),
        )
    return _reply(
        "看成分时不用背名词，先抓住三件事：清洁表活温不温和、有没有匹配你当前困扰的功效成分、"
        "以及使用频率是否合适。\n\n一般可以先看排在前面的清洁表活（氨基酸类通常更温和），"
        "再看功效成分（去屑、控油、舒缓），最后留意香精、酒精这类可能让敏感头皮不适的辅助成分。\n\n"
        "你可以在成分速查里逐条对照，看到不确定的成分名也可以直接问我。",
        intent="ingredient",
        ingredient_ids=["amino-acid", "panthenol", "salicylic"],
    )


def build_rule_reply(
    text: str,
    available_products: Iterable[Any] | None = None,
    *,
    intent: str | None = None,
) -> dict[str, Any]:
    """按意图生成规则回复（ChatMessage 形状，带 disclaimer=true）。"""
    category = intent or classify_intent(text)
    lowered = (text or "").strip().lower()
    products = list(available_products or [])

    if category == "ingredient":
        return _ingredient_reply(text, products, detect_ingredient(lowered))

    if category == "checkin":
        return _reply(
            "好，这就带你去养护打卡。\n\n21 天分成三个小阶段：第 7 天解锁「屏障观察建议」，"
            "第 14 天做一次「成分复盘」，第 21 天生成「趋势证书」。打卡只需十几秒，"
            "清单是给自己的提醒，不影响蜜豆发放。",
            intent="checkin",
            link={"label": "打开 21 天养护打卡", "to": "/checkin"},
        )

    if category == "recommendation":
        picked = pick_products(products, ["控油", "清爽", "舒缓", "修护", "蓬松"], limit=3)
        tail = (
            "具体商品会按你的报告匹配度排序，排序依据是匹配度，不是广告出价。"
            if picked
            else "我这边没有读取到你的报告与商品库，所以先不点名某款产品；"
            "在检测页完成一次分析后，推荐理由会结合你的发质与困扰给出。"
        )
        return _reply(
            "选洗发水可以先按三个问题排序：\n"
            "① 清洁力是否匹配你的出油速度（出油快选清爽但不猛的去脂力）；\n"
            "② 有没有针对你主要困扰的成分（头屑、敏感、受损各有侧重）；\n"
            "③ 是否避开了你明确不适的成分（香精、酒精、强表活等）。\n\n"
            f"{tail}",
            intent="recommendation",
            product_ids=picked,
        )

    if category == "oil":
        return _reply(
            "头皮出油快，不等于要洗得更狠，过度清洁反而会让头皮更紧绷。建议这样调：\n"
            "① 洗头频率先稳定在每 1–2 天一次，水温接近体温；\n"
            "② 洗发水只重点清洁头皮，发尾带过，护发素避开发根；\n"
            "③ 白天尽量少摸头发，枕套 3–4 天换一次，洗后把发根吹干再睡。\n\n"
            "控油型配方可以先连续用 2 周观察出油速度的变化，不要一天洗两次。",
            intent="oil",
            product_ids=pick_products(products, ["控油", "清爽", "oil", "蓬松"]),
            ingredient_ids=["pca-zinc", "amino-acid"],
        )

    if category == "dandruff":
        return _reply(
            "头屑要分情况处理：\n"
            "① 如果确实有反复头屑，可以周期性使用含吡罗克酮乙醇胺盐、吡硫鎓锌或水杨酸的去屑产品，"
            "每周 2–3 次，与温和洗发水交替，泡沫在头皮停留 2–3 分钟就冲净；\n"
            "② 如果只是偶尔少量头屑，不建议急着上强效去屑产品，先把清洁与作息稳定下来；\n"
            "③ 不要抓挠头皮，水温不要过热。\n\n"
            "提醒一句：如果出现明显红斑、厚痂、渗液或突然大量脱发，洗护产品帮不上忙，请及时到皮肤科。",
            intent="dandruff",
            product_ids=pick_products(products, ["去屑", "净屑", "dandruff"]),
            ingredient_ids=["piroctone", "salicylic", "panthenol"],
        )

    if category == "sensitive":
        return _reply(
            "头皮敏感时，护理原则是「先减负，再修护」：\n"
            "① 暂停去角质、强清洁和多款功效产品叠加；\n"
            "② 选低致敏香、含泛醇 / 神经酰胺 / 积雪草这类舒缓成分的洗发水；\n"
            "③ 新产品先在耳后做 24 小时局部测试，头皮上先小面积试用；\n"
            "④ 水温不要过高，减少指甲抓挠与高温吹头皮。\n\n"
            "若刺痒持续超过两周或出现明显红斑、渗液，请先就医。",
            intent="sensitive",
            product_ids=pick_products(products, ["舒缓", "敏感", "屏障", "sensitive"]),
            ingredient_ids=["ceramide", "panthenol", "asiaticoside"],
        )

    if category == "damaged":
        return _reply(
            "染烫后的修护重点不在头皮，而在发中到发尾：\n"
            "① 洗发后用毛巾按压吸水，不要来回搓；\n"
            "② 护发素 / 发膜只涂发中至发尾，停留 2 分钟再冲；\n"
            "③ 吹风机保持 15cm 距离，半干时切冷风，减少高温夹板；\n"
            "④ 集中修护每周 1–2 次即可，不必每次洗头都叠加。\n\n"
            "含水解角蛋白与泛醇的产品在发尾柔顺上通常更有针对性。",
            intent="damaged",
            product_ids=pick_products(products, ["修护", "受损", "柔顺", "repair"]),
            ingredient_ids=["keratin", "panthenol"],
        )

    if category == "volume":
        return _reply(
            "细软发最怕「压」。想让发根更蓬松，可以这样做：\n"
            "① 选轻量、无重硅油负担的洗发水；\n"
            "② 吹发时低头逆着发流吹发根，八成干后切冷风定型；\n"
            "③ 护发素只碰发尾，发根 3cm 内留白；\n"
            "④ 不要长期紧扎马尾，湿发时也别用力拉扯。",
            intent="volume",
            product_ids=pick_products(products, ["蓬松", "轻盈", "volume"]),
            ingredient_ids=["caffeine"],
        )

    if category == "history":
        return _reply(
            "看趋势时别只盯单次涨跌：重点看主要信号有没有从偏重回到轻度，"
            "以及同样的产品用满 3–4 周后分数是否稳住。\n\n"
            "历史报告里可以按发质方向筛选，也能直接翻看旧报告；"
            "建议每 3–4 周在相似光线下复测一次。",
            intent="history",
            link={"label": "查看历史报告与趋势", "to": "/history"},
        )

    if category == "duration":
        return _reply(
            "头皮的代谢与适应大约以 4 周为一个观察单位，所以别用两三天就下结论。\n\n"
            "· 第 7 天：先看洗后紧绷、刺痒有没有减轻；\n"
            "· 第 14 天：看出油速度和头屑变化，做一次成分复盘；\n"
            "· 第 21–28 天：在相似光线下复测，看趋势而不是只盯单次分数。\n\n"
            "这期间尽量一次只换一个变量。如果出现明显红斑、渗液或突然大量脱发，请直接就医。",
            intent="duration",
        )

    if category == "stages":
        return _reply(
            "21 天分成三个小阶段，每个阶段只做一件小事：\n\n"
            "· 第 7 天「屏障观察建议」：连续 7 天留意洗后紧绷、刺痒和泛红的变化，先不急着换产品。\n"
            "· 第 14 天「成分复盘」：把正在用的洗发水对照宜 / 忌清单，删掉一个不必要的强功效。\n"
            "· 第 21 天「趋势证书」：生成 21 天发质趋势，配合复测看整体走向。",
            intent="stages",
            link={"label": "打开 21 天养护打卡", "to": "/checkin"},
        )

    if category == "plan":
        return _reply(
            "给你一份这周就能执行的「3 步养护节奏」：\n\n"
            "周一 / 周四 · 净澈日：重点清洁头皮，指腹按摩 1 分钟；\n"
            "周三 / 周日 · 修护日：发尾用护发素或发膜，避开头皮，停留 2 分钟；\n"
            "每天 · 小习惯：23:30 前睡、枕套定期换、少用手摸头发。\n\n"
            "配合 21 天养护打卡，第 7 天会解锁「屏障观察建议」，第 14 天做一次成分复盘，"
            "第 21 天生成趋势证书。今天可以先打个卡。",
            intent="plan",
            link={"label": "打开 21 天养护打卡", "to": "/checkin"},
            product_ids=pick_products(products, ["控油", "修护", "温和"]),
        )

    if category == "usage":
        if _has_any(lowered, ("交替", "轮换")):
            return _reply(
                "可以交替，但要有主次。\n\n"
                "日常主力选一瓶最匹配你当前困扰的温和款，占每周洗头次数的 2/3；"
                "另一瓶只在出油特别多或需要修护发尾时用。\n\n"
                "不建议同一晚叠加多款强功效产品，也不建议一周换三四种——"
                "头皮很难判断是哪一瓶在起作用。",
                intent="usage",
                product_ids=pick_products(products, ["温和", "控油", "修护"], limit=2),
            )
        return _reply(
            "洗发水的通用用法：\n"
            "① 温水预洗 30 秒，让头皮和发丝充分浸湿；\n"
            "② 洗发水在手心加水乳化后再上头，重点清洁头皮，用指腹按摩；\n"
            "③ 温水冲净 30 秒以上，护发素只涂发中至发尾；\n"
            "④ 毛巾按压吸水后及时吹干发根。\n\n"
            "日常型配方按出油节奏隔天或每天使用都可以，"
            "真正需要严格控制频率的是含功效成分的去屑产品。",
            intent="usage",
            product_ids=pick_products(products, ["控油", "温和"], limit=1),
        )

    if category == "compare":
        picked = pick_products(products, ["控油", "舒缓", "修护", "蓬松"], limit=2)
        basis = (
            "这两款都可以从清洁力、功效成分侧重和是否避开发根负担三方面对比。"
            if len(picked) >= 2
            else "两款产品的差异通常在清洁力、功效成分侧重和使用感上；"
            "我没有读到你的报告与商品库，所以先给判断方法而不点名。"
        )
        return _reply(
            f"{basis}\n\n"
            "如果预算有限，建议先买小瓶装试 2 周；不要为了凑单同时开两三瓶，"
            "头皮会分不清是谁在起作用。",
            intent="compare",
            product_ids=picked,
        )

    if category == "budget":
        affordable = pick_products(
            products, ["控油", "温和", "舒缓", "修护"], limit=1, max_price=90.0, cheapest_first=True
        )
        if affordable:
            return _reply(
                "按「同匹配度里价格更轻」的原则，可以先看这一款；"
                "价格更高不一定更适合，配方浓度与使用感才是差价的主要来源。\n\n"
                "建议先买小瓶装试 2 周，再决定是否升级。",
                intent="budget",
                product_ids=affordable,
            )
        return _reply(
            "按预算选洗发水，优先级建议是：先保证清洁力与头皮匹配，再看功效成分，最后才看价格。\n\n"
            "通常 60–90 元区间已经能覆盖温和清洁与基础功效；"
            "预算宽松时再考虑浓度更高或使用感更好的产品，不需要为了「更贵」而升级。\n"
            "如果你告诉我具体预算，我可以按同匹配度里价格更轻的思路再帮你排序。",
            intent="budget",
        )

    if category == "report":
        return _reply(
            "报告里的分数来自问卷信号（出油、敏感、头屑、受损、扁塌等维度）与照片观察的综合，"
            "置信度反映的是信息完整度——照片清晰、问卷完整时更高。\n\n"
            "它是一次「护理方向」的参考，不是医学诊断；"
            "建议每 3–4 周复测一次，看趋势比看单次分数更有意义。",
            intent="report",
        )

    if category == "wash_time":
        return _reply(
            "早晚都可以，关键只有一条：洗后把发根彻底吹干再睡。\n\n"
            "晚上洗：尽量在睡前 1 小时完成，湿着头发睡觉容易让头皮闷着，第二天更油、更痒。\n"
            "早上洗：水温接近体温，出门前一定吹干发根，别让冷风直吹头皮。",
            intent="wash_time",
            product_ids=pick_products(products, ["清爽", "控油", "温和"], limit=1),
        )

    if category == "frequency":
        return _reply(
            "洗头频率要按出油速度调整，不必固定一个数字：\n\n"
            "· 出油快：每 1–2 天一次，不要因为一时油就一天洗两次；\n"
            "· 偏干或敏感：每 2–3 天一次，水温接近体温；\n"
            "· 运动出汗多的日子，可以只清水冲或只洗头皮一次。\n\n"
            "正确顺序：温水预洗 30 秒 → 洗发水乳化后上头 → 指腹按摩头皮（别用指甲）"
            "→ 温水冲净 → 发尾护发素避开头皮 → 毛巾按压吸水后及时吹干发根。",
            intent="frequency",
            product_ids=pick_products(products, ["控油", "温和", "蓬松"], limit=1),
        )

    if category == "greeting":
        return _reply(
            "我在的。今天想从哪儿聊起？\n\n"
            "可以问我为什么推荐某款、怎么调整洗头频率，或者让我帮你排一周的洗护节奏；"
            "也可以直接问某个成分适不适合你。",
            intent="greeting",
        )

    return _reply(
        "我记下你的问题了。为了给出更贴合的建议，可以再具体一点吗？比如是想问：\n\n"
        "· 某款产品适不适合你\n"
        "· 出油、头屑、敏感中的某个困扰\n"
        "· 洗头频率与日常护理节奏\n\n"
        "也可以直接点下面的快捷问题，我来展开说。",
        intent="default",
    )


def dump_reply(reply: dict[str, Any]) -> str:
    """调试用：稳定序列化（测试与日志共用，避免中文被转义）。"""
    return json.dumps(reply, ensure_ascii=False, sort_keys=True)


__all__ = [
    "ADVISOR_SUGGESTIONS",
    "RULE_NOTICE",
    "INGREDIENTS",
    "INGREDIENT_IDS",
    "ALLOWED_LINKS",
    "detect_ingredient",
    "classify_intent",
    "pick_products",
    "build_rule_reply",
    "dump_reply",
]
