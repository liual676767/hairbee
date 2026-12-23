"""仅用于自动化测试 / 联调的 OpenAI 兼容桩服务（httpx.MockTransport handler）。

这不是生产模型实现：生产环境未配置真实密钥时由 AIGateway 直接报 MODEL_NOT_CONFIGURED，
不会使用本桩。它的作用是用真实 HTTP 语义（OpenAI /v1/chat/completions、/v1/embeddings）
验证网关重试、超时、降级、结构化校验与五智能体编排。
"""
from __future__ import annotations

import asyncio
import hashlib
import json
import math
from typing import Any

import httpx

AGENT_MARKERS = {
    "OrchestratorAgent": "orchestrator",
    "VisionAgent": "vision",
    "HairProfileAgent": "profile",
    "RecommendationAgent": "recommendation",
    "ContentAgent": "content",
}


def detect_agent(messages: list[dict[str, Any]]) -> str:
    """通过系统提示词开头的标题识别智能体（提示词正文中会提到其他 Agent 名称）。"""
    for msg in messages:
        content = msg.get("content")
        if msg.get("role") == "system" and isinstance(content, str):
            head = content[:120]
            for marker, key in AGENT_MARKERS.items():
                if f"# {marker}" in head:
                    return key
            for marker, key in AGENT_MARKERS.items():
                if marker in head:
                    return key
    return "unknown"


def extract_input(messages: list[dict[str, Any]]) -> dict[str, Any]:
    """从首条含 JSON 的 user 消息中提取被测智能体的输入 JSON。"""
    for msg in messages:
        if msg.get("role") != "user":
            continue
        content = msg.get("content")
        if isinstance(content, list):
            text = "\n".join(part.get("text", "") for part in content if part.get("type") == "text")
        else:
            text = str(content or "")
        start = text.find("{")
        if start < 0:
            continue
        try:
            parsed, _ = json.JSONDecoder().raw_decode(text[start:])
            return parsed if isinstance(parsed, dict) else {}
        except json.JSONDecodeError:
            continue
    return {}


def embed_text(text: str, dim: int = 12) -> list[float]:
    raw = hashlib.sha512(text.encode("utf-8")).digest()
    values = [((raw[i] / 255.0) * 2.0 - 1.0) for i in range(dim)]
    norm = math.sqrt(sum(v * v for v in values)) or 1.0
    return [round(v / norm, 8) for v in values]


def _orchestrator_output(payload: dict[str, Any]) -> dict[str, Any]:
    q = payload.get("questionnaire", {})
    photos = payload.get("photos", [])
    warning = [w for w in q.get("warning_signs", ["none"]) if w != "none"]
    risk_alerts = []
    if warning:
        risk_alerts.append("问卷存在需要专业评估的风险信号，后续阶段应提示及时就医")
    if q.get("dandruff") == "severe":
        risk_alerts.append("头屑等级为严重，建议皮肤科评估")
    views = "、".join(sorted({p.get("view_type", "") for p in photos}))
    summary = (
        f"用户主要护理目标为{'、'.join(q.get('care_goals', ['日常护理']))}，"
        f"照片覆盖 {views or '未知'} 角度；本次将优先梳理头皮出油、头屑与掉发风险，再给出温和可执行的日常方案。"
    )
    guidance = [
        {"key": "vision", "objective": "逐张评估照片可用性并记录头皮与发丝可见特征", "focus": ["发缝与头皮可见度", "发根出油与发丝状态", "照片质量与角度局限"]},
        {"key": "profile", "objective": "融合问卷与视觉证据形成保守的发质档案与风险分级", "focus": ["区分自述与图像证据", "明确掉发风险与信息缺口", "识别需要专业评估的信号"]},
        {"key": "recommendation", "objective": "依据档案与知识片段制定可持续的日常护理方案", "focus": ["匹配清洁与头皮护理频率", "成分选择避开刺激与香精", "给出明确就医边界"]},
        {"key": "content", "objective": "把护理方案转成七天内可照着做的温和养护内容", "focus": ["每天一个可完成的小行动", "用平和语言澄清常见误区", "提示需要专业评估的情形"]},
    ]
    return {
        "case_summary": summary[:300],
        "priority_focus": ["温和清洁并稳定头皮状态", "判断掉发与头屑风险层级", "建立可长期坚持的洗护与作息习惯"],
        "stage_guidance": guidance,
        "risk_alerts": risk_alerts,
        "safety_notes": ["不做疾病诊断，不推荐处方药或具体剂量", "出现突发斑片脱发、脓疱或剧烈疼痛时及时就医"],
    }


def _vision_output(payload: dict[str, Any]) -> dict[str, Any]:
    photos = payload.get("photos", [])
    out_photos = []
    for p in photos:
        pid = p["photo_id"]
        status = p.get("local_quality_status", "pass")
        out_photos.append(
            {
                "photo_id": pid,
                "usable": True,
                "quality": "good" if status == "pass" else "acceptable",
                "view_matches": True,
                "observations": [
                    f"{p.get('view_type', '照片')}角度下可见发缝与部分头皮区域，整体光线基本均匀",
                    "发根呈自然贴服观感，未见明显大片鳞屑或破损，具体状态受拍摄距离影响",
                ],
                "signals": ["发根轻度贴头皮", "局部头皮可见"],
            }
        )
    return {
        "photos": out_photos,
        "overall_usable": True,
        "scalp_visibility": "partial",
        "hair_density_appearance": "moderate",
        "hairline_appearance": "发际线轮廓基本连续，额角发丝密度观感中等，未见明显后移",
        "scalp_notes": ["头顶发缝处可见少量反光，可能与光线或皮脂有关", "未见明显红斑、厚痂或渗出"],
        "hair_shaft_notes": ["发丝整体较顺，发根蓬松度一般", "发尾未见明显分叉或大面积毛躁"],
        "visual_signals": ["发缝可见度中等", "发根贴服", "头皮未见明显急性异常"],
        "limitations": ["照片为二维图像，无法评估毛囊微环境或真实发量", "观察结果受光线、角度与近期洗护影响"],
        "confidence": 0.78,
    }


def _profile_output(payload: dict[str, Any]) -> dict[str, Any]:
    q = payload.get("questionnaire", {})
    vision = payload.get("vision", {})
    warning = any(w != "none" for w in q.get("warning_signs", ["none"]))
    special = any(s != "none" for s in q.get("special_conditions", ["none"]))
    high_volume = q.get("hair_loss") == "over_100" or (
        q.get("hair_loss") == "50_to_100" and q.get("hair_loss_duration") == "over_1_year"
    )
    escalate = warning or special or high_volume or q.get("dandruff") == "severe"
    risk = "high" if warning else ("moderate" if (high_volume or q.get("hair_loss") in ("50_to_100", "unsure") or q.get("thinning_areas") != ["none"]) else "low")
    scalable = {"very_oily": "oily", "oily": "oily", "normal": "normal", "dry": "dry", "unsure": "combination"}
    hair_map = {
        "straight_fine": "fine_straight",
        "straight_medium": "medium_straight",
        "straight_coarse": "coarse_straight",
        "wavy": "wavy",
        "curly": "curly",
        "coily": "coily",
    }
    if vision.get("overall_usable") is False:
        return {
            "summary": "照片整体可用性不足，目前仅能依据问卷自述做初步梳理：建议先补拍清晰的头顶与发际线照片，再评估头皮出油与掉发情况。",
            "hair_type_assessment": hair_map.get(q.get("hair_type", "straight_medium"), "medium_straight"),
            "scalp_type": scalable.get(q.get("scalp_oiliness", "normal"), "normal"),
            "oiliness_score": 3,
            "dandruff_level": q.get("dandruff", "none"),
            "hair_loss_risk": "high" if warning else "moderate",
            "hair_quality": "fair",
            "professional_advice_needed": escalate,
            "key_findings": ["本次照片未能提供足够清晰的视觉证据", "问卷自述可用于初步了解清洁与掉发困扰", "建议补拍照片后再确认头皮与发丝状态"],
            "contributing_factors": ["照片质量或角度限制了视觉判断"],
            "information_gaps": ["缺少可用的头皮与发际线清晰照片", "近期洗护与掉发变化时间线仍需补充"],
            "confidence": 0.52,
        }
    return {
        "summary": "综合问卷与照片观察，头皮总体偏油但未见明显急性异常，发丝状态一般；主要困扰集中在出油与发根蓬松度，建议以温和清洁和规律作息为主，并持续观察掉发变化。",
        "hair_type_assessment": hair_map.get(q.get("hair_type", "straight_medium"), "medium_straight"),
        "scalp_type": scalable.get(q.get("scalp_oiliness", "normal"), "normal"),
        "oiliness_score": 4 if q.get("scalp_oiliness") in ("oily", "very_oily") else 3,
        "dandruff_level": q.get("dandruff", "none"),
        "hair_loss_risk": risk,
        "hair_quality": "fair",
        "professional_advice_needed": escalate,
        "key_findings": [
            "头皮出油速度偏快，发根容易出现贴服与扁塌观感",
            "头屑与瘙痒程度以问卷自述为主，照片中未见明显厚痂",
            "掉发风险与稀疏区域需结合持续时间动态观察",
        ],
        "contributing_factors": ["清洁频率与水温可能影响头皮出油", "作息与压力会参与影响头皮状态"],
        "information_gaps": ["缺少连续数周的掉发数量记录", "近期换用的洗护产品清单尚不完整"],
        "confidence": 0.73,
    }


def _recommendation_output(payload: dict[str, Any]) -> dict[str, Any]:
    knowledge = payload.get("knowledge_context", [])
    ids = [k["id"] for k in knowledge][:3] or ["cleanse-frequency"]
    prefs = payload.get("preferences", {})
    simple = prefs.get("routine_preference") == "simple"
    steps = [
        {"order": 1, "timing": "evening", "category": "cleanse", "title": "温和清洁头皮", "frequency": "按出油速度每 1–2 天一次", "how_to": ["用接近体温的温水充分浸湿头发", "洗发水乳化后用指腹分区按摩头皮并冲净"], "cautions": ["不要用指甲抓挠头皮"]},
        {"order": 2, "timing": "evening", "category": "condition", "title": "护发素只涂发尾", "frequency": "每次洗后", "how_to": ["取适量护发素涂在耳下发中至发尾", "停留一分钟后彻底冲净"], "cautions": ["避免护发素接触头皮"]},
        {"order": 3, "timing": "morning", "category": "protect", "title": "吹干发根再整理发尾", "frequency": "每次洗后", "how_to": ["中温档保持十五厘米距离吹干发根", "发尾半干时改用冷风定型"], "cautions": ["避免高温长时间集中吹同一处"]},
        {"order": 4, "timing": "as_needed", "category": "scalp_care", "title": "按需使用去屑护理", "frequency": "有头屑困扰时每周 2–3 次", "how_to": ["选择含吡罗克酮乙醇胺盐或水杨酸的洗剂", "泡沫停留数分钟后冲净并与温和洗发水交替"], "cautions": ["头皮破损或刺痛时暂停使用"]},
        {"order": 5, "timing": "weekly", "category": "lifestyle", "title": "每周复盘作息与掉发", "frequency": "每周固定一次", "how_to": ["记录本周睡眠时长与明显掉发场景", "根据出油变化调整清洁频率"], "cautions": ["不要因一次掉发增多而频繁更换产品"]},
    ]
    if simple:
        steps = steps[:4]
    return {
        "strategy_summary": "先以温和清洁和稳定洗护频率改善头皮出油与发根贴服，再配合规律睡眠与按需去屑护理；若掉发持续加重或出现头皮不适，优先寻求皮肤科评估。",
        "routine": steps,
        "ingredient_guidance": [
            {"goal": "温和清洁多余油脂", "look_for": ["氨基酸类表面活性剂", "甜菜碱类表活"], "avoid_or_limit": ["高浓度酒精", "强刺激性皂基类产品"], "note": "清洁力以洗后头皮不紧绷为准，避免为了去油而过度清洁。"},
            {"goal": "按需改善头屑与瘙痒", "look_for": ["吡罗克酮乙醇胺盐", "水杨酸", "吡硫鎓锌"], "avoid_or_limit": ["不明成分的强效偏方"], "note": "去屑成分需按产品说明使用，症状持续或加重时请就医评估。"},
        ],
        "lifestyle_habits": ["尽量固定入睡与起床时间，成人保证七到八小时睡眠", "每餐安排优质蛋白并减少频繁高糖高油饮食", "运动或工作间隙用几分钟拉伸缓解肩颈与压力"],
        "avoid_list": ["不要用指甲用力抓挠头皮或用手频繁摸发根", "不要长期紧扎马尾或湿发时用力拉扯梳头", "不要自行叠加多种药用洗剂或口服补充剂"],
        "professional_escalation": ["出现突发斑片状脱发、头皮脓疱、明显红肿疼痛或伤口时及时到皮肤科就诊", "掉发持续超过三个月或发缝进行性变宽时，建议专业评估毛囊与营养状态"],
        "knowledge_used": ids,
        "confidence": 0.71,
    }


def _content_output(payload: dict[str, Any]) -> dict[str, Any]:
    days = [
        (1, "温和起步", ["用温水洗头并用指腹按摩头皮一分钟", "今晚把护发素只涂在发尾"], "先把清洁做对，比用力去油更重要"),
        (2, "看清出油节奏", ["记录今晚洗头前发根是否明显结缕", "明天据此决定是否隔天洗"], "观察比猜测更有用"),
        (3, "给发根一点风", ["吹发时保持十五厘米距离先吹干发根", "发尾半干后改用冷风整理"], "温柔的风也能撑起蓬松感"),
        (4, "照顾头皮感受", ["洗头时留意是否有刺痛或紧绷", "如有不适暂停活性洗剂并简化流程"], "舒服是继续坚持的前提"),
        (5, "把睡眠排进日程", ["今晚提前二十分钟放下手机", "睡前做三分钟缓慢拉伸"], "睡好一晚，也是在照顾毛囊"),
        (6, "补充一餐优质蛋白", ["早餐或午餐加入鸡蛋、牛奶或豆制品", "搭配一份深色蔬菜"], "头发需要稳定的原料供应"),
        (7, "一周复盘", ["回看七天的洗头频率与掉发记录", "只保留最适合自己的两到三个习惯"], "能够长期坚持的方案才是好方案"),
    ]
    return {
        "headline": "给头皮一周的温和呼吸",
        "intro": "这份七日养护不追求立刻改变发量，而是帮你把清洁、吹发与作息逐步调回稳定节奏。每天只做一两件小事，配合专业建议持续观察。",
        "seven_day_plan": [
            {"day": d, "theme": t, "actions": actions, "reminder": reminder}
            for d, t, actions, reminder in days
        ],
        "myth_busters": [
            {"myth": "出油多就要用强力洗发水天天搓", "truth": "过度去脂可能让头皮更紧绷，建议按出油速度选择温和清洁并避免指甲抓挠。"},
            {"myth": "护发素涂得越靠近头皮越滋养", "truth": "护发素主要作用在发丝，应避开头皮，只涂耳下至发尾并冲净。"},
        ],
        "key_takeaways": ["温水加指腹按摩，避免用力抓挠头皮", "护发素只涂发尾，吹发先吹干发根", "掉发持续加重时及时寻求专业评估"],
        "share_caption": "收藏这份七日头皮养护计划，从温和清洁和规律作息开始，给头发一点稳定的照顾。",
        "confidence": 0.74,
    }


class StubOpenAI:
    """可编程 OpenAI 兼容桩。"""

    def __init__(self) -> None:
        self.requests: list[dict[str, Any]] = []
        # 以 model 或 agent 为 key；数值表示接下来 N 次返回失败
        self.fail_http: dict[str, int] = {}
        self.fail_status: dict[str, int] = {}
        self.timeout_first: dict[str, int] = {}
        self.raise_timeout: dict[str, int] = {}
        self.sleep_seconds: dict[str, float] = {}
        # 接下来 N 次返回非法 JSON
        self.invalid_first: dict[str, int] = {}
        self.always_invalid: set[str] = set()
        # 强制返回合法 JSON 但违反 schema / 业务规则
        self.bad_schema_first: dict[str, int] = {}
        self.embed_always_fail = False
        self.embed_fail_first = 0
        self.embed_invalid = False
        self.embed_sleep = 0.0
        self.embed_calls = 0

    async def handler(self, request: httpx.Request) -> httpx.Response:
        payload = json.loads(request.content.decode("utf-8"))
        path = request.url.path
        self.requests.append(
            {"path": path, "model": payload.get("model"), "auth": request.headers.get("authorization")}
        )
        if path.endswith("/embeddings"):
            return await self._embeddings(payload)
        return await self._chat(payload)

    async def _chat(self, payload: dict[str, Any]) -> httpx.Response:
        model = payload.get("model", "")
        messages = payload.get("messages", [])
        agent = detect_agent(messages)
        input_payload = extract_input(messages)
        for key in (model, agent):
            delay = self.sleep_seconds.get(key, 0.0)
            if delay:
                await asyncio.sleep(delay)
            if self.raise_timeout.get(key, 0) > 0:
                self.raise_timeout[key] -= 1
                raise httpx.ReadTimeout("stub read timeout")
            if self.timeout_first.get(key, 0) > 0:
                self.timeout_first[key] -= 1
                await asyncio.sleep(max(delay, 2.0))
            fail = self.fail_http.get(key, 0)
            if fail > 0:
                self.fail_http[key] = fail - 1
                status = self.fail_status.get(key, 500)
                return httpx.Response(status, json={"error": {"message": "stub injected failure"}})
        if agent in self.always_invalid or self.invalid_first.get(agent, 0) > 0:
            if self.invalid_first.get(agent, 0) > 0:
                self.invalid_first[agent] -= 1
            return self._completion(model, "这不是合法 JSON，只是桩返回的纯文本。", 120, 20)
        if self.bad_schema_first.get(agent, 0) > 0:
            self.bad_schema_first[agent] -= 1
            return self._completion(model, json.dumps({"unexpected": True}, ensure_ascii=False), 100, 10)
        if agent == "orchestrator":
            out = _orchestrator_output(input_payload)
            p, c = 180, 160
        elif agent == "vision":
            out = _vision_output(input_payload)
            p, c = 420, 180
        elif agent == "profile":
            out = _profile_output(input_payload)
            p, c = 260, 200
        elif agent == "recommendation":
            out = _recommendation_output(input_payload)
            p, c = 380, 320
        elif agent == "content":
            out = _content_output(input_payload)
            p, c = 360, 300
        else:
            return httpx.Response(400, json={"error": {"message": "unknown agent"}})
        return self._completion(model, json.dumps(out, ensure_ascii=False), p, c)

    @staticmethod
    def _completion(model: str, content: str, prompt_tokens: int, completion_tokens: int) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "id": "chatcmpl-stub",
                "object": "chat.completion",
                "model": model,
                "choices": [{"index": 0, "message": {"role": "assistant", "content": content}, "finish_reason": "stop"}],
                "usage": {
                    "prompt_tokens": prompt_tokens,
                    "completion_tokens": completion_tokens,
                    "total_tokens": prompt_tokens + completion_tokens,
                },
            },
        )

    async def _embeddings(self, payload: dict[str, Any]) -> httpx.Response:
        self.embed_calls += 1
        if self.embed_sleep:
            await asyncio.sleep(self.embed_sleep)
        if self.embed_always_fail or self.embed_fail_first > 0:
            if self.embed_fail_first > 0:
                self.embed_fail_first -= 1
            return httpx.Response(503, json={"error": {"message": "stub embedding unavailable"}})
        model = payload.get("model", "")
        texts = payload.get("input", [])
        if isinstance(texts, str):
            texts = [texts]
        if self.embed_invalid:
            return httpx.Response(200, json={"data": [{"index": 0, "embedding": ["not-a-number"]}], "model": model})
        data = [{"object": "embedding", "index": i, "embedding": embed_text(t)} for i, t in enumerate(texts)]
        return httpx.Response(
            200,
            json={
                "object": "list",
                "model": model,
                "data": data,
                "usage": {"prompt_tokens": len(texts) * 12, "total_tokens": len(texts) * 12},
            },
        )

    def transport(self) -> httpx.MockTransport:
        return httpx.MockTransport(self.handler)
