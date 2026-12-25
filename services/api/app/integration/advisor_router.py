"""Round 2 / Agent A：AI 顾问聊天端点的**规则降级版**（B 未交付前的占位实现）。

冻结契约（docs/round2/INTERFACE_FREEZE.md §2.2-1）
--------------------------------------------------
- ``GET  /api/v1/advisor/messages`` → ``{"messages":[{role,text,productIds?,ingredientIds?,
  suggestions?,disclaimer?,link?}], "suggestions":[str]}``
- ``POST /api/v1/advisor/messages`` body ``{"text": str}`` → ``{"reply": {...同上单条}}``；
  空文本 400、限流 429。
- 匿名可用；若带合法 Bearer 则记录 user_id 用于个性化。
- 底层应调用 AI Gateway（DeepSeek）。**本文件是 A 的规则降级实现**：不调用任何模型，
  回复全部由关键词规则 + 真实商品库数据生成，并在每条 assistant 消息上标
  ``disclaimer: true`` 与 ``engine: "rule_engine"``，绝不伪造模型输出。
- 有 ``DEEPSEEK_API_KEY`` 时本文件仍走规则（B 负责接入真实网关）；这一点在响应
  ``meta.model_ready`` 与 ``meta.implementation`` 中如实标注。

挂载
----
本文件提供 ``def register(app)``，由主控在合并时挂载到统一入口（不修改 main.py）：

    from app.integration.advisor_router import register as register_advisor
    register_advisor(app)

规则
----
- 限流 10 次/分钟/IP（复用第一阶段 Redis 固定窗口；第一阶段未启用时降级为进程内窗口）。
- 会话历史：登录用户按 user_id、匿名按客户端 IP 维度保存，最近 40 条，TTL 1 天；
  Redis 不可用时降级为进程内有界字典（单进程有效，多 worker 不共享）。
- 商品 ID 一律来自第四阶段当前已发布商品库（``reco_products``，审核通过）；取不到时
  返回空数组并说明原因，不编造商品。
"""

from __future__ import annotations

import json
import logging
import threading
import time
from collections import defaultdict, deque
from typing import Any

from fastapi import APIRouter, Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, ConfigDict, Field

logger = logging.getLogger("hairbee.integration.advisor_router")

IMPLEMENTATION = "agent-a-rule-fallback/v1"
MAX_MESSAGE_LENGTH = 500
HISTORY_LIMIT = 40
HISTORY_TTL_SECONDS = 24 * 3600
RATE_LIMIT_PER_MINUTE = 10

SUGGESTIONS = [
    "为什么给我推荐这款？",
    "头皮出油快怎么办？",
    "洗头频率要调整吗？",
    "帮我安排这周的洗护",
]

INTRO_TEXT = (
    "嗨，我是小蜜。\n"
    "我可以按你的实际发质资料解释洗护思路，也可以直接说明推荐依据。\n"
    "想从哪聊起？"
)

DISCLAIMER_TEXT = (
    "以上内容由规则引擎结合你的资料与商品库数据生成，不是模型输出；"
    "仅作日常护理参考，不构成医疗诊断或治疗建议。"
)

_bearer = HTTPBearer(auto_error=False, scheme_name="OptionalBearer", description="可选 Bearer <access_token>")

# 进程内降级存储（Redis 不可用时使用）
_memory_lock = threading.Lock()
_memory_history: dict[str, deque[dict[str, Any]]] = defaultdict(lambda: deque(maxlen=HISTORY_LIMIT))
_memory_expiry: dict[str, float] = {}
_memory_rate: dict[str, deque[float]] = defaultdict(deque)


class AdvisorMessageIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    text: str = Field(default="", max_length=MAX_MESSAGE_LENGTH)


class AdvisorReply(BaseModel):
    role: str = "assistant"
    text: str
    productIds: list[str] = Field(default_factory=list)
    ingredientIds: list[str] = Field(default_factory=list)
    suggestions: list[str] = Field(default_factory=list)
    disclaimer: bool = True
    link: dict[str, str] | None = None


# ============================================================================
# 身份 / 会话
# ============================================================================
def _client_key(request: Request, user_id: str | None) -> str:
    if user_id:
        return f"u:{user_id}"
    host = request.client.host if request.client else "unknown"
    return f"ip:{host}"


def _resolve_identity(credentials: HTTPAuthorizationCredentials | None) -> str | None:
    if credentials is None or credentials.scheme.lower() != "bearer" or not credentials.credentials.strip():
        return None
    try:
        from app.integration.auth_bridge import resolve_foundation_user

        return str(resolve_foundation_user(credentials.credentials.strip())["id"])
    except Exception as exc:  # noqa: BLE001 - 无效/过期令牌按匿名处理，顾问页对游客开放
        logger.info("顾问接口忽略无效令牌：%s", exc.__class__.__name__)
        return None


def _redis_client() -> Any:
    try:
        import redis as sync_redis

        from app.core.config import settings

        return sync_redis.Redis.from_url(
            settings.REDIS_URL, socket_timeout=0.5, socket_connect_timeout=0.5, decode_responses=True
        )
    except Exception:  # noqa: BLE001 - 无第一阶段配置/驱动时降级
        return None


def _load_history(key: str) -> list[dict[str, Any]]:
    client = _redis_client()
    if client is not None:
        try:
            raw = client.get(f"hairbee:advisor:hist:{key}")
            if raw:
                data = json.loads(raw)
                if isinstance(data, list):
                    return [m for m in data if isinstance(m, dict)][-HISTORY_LIMIT:]
            return []
        except Exception as exc:  # noqa: BLE001
            logger.warning("顾问历史读取失败，降级为进程内存储：%s", exc)
        finally:
            try:
                client.close()
            except Exception:  # noqa: BLE001
                pass
    with _memory_lock:
        if _memory_expiry.get(key, 0) < time.time():
            _memory_history.pop(key, None)
            _memory_expiry.pop(key, None)
            return []
        return list(_memory_history.get(key, []))


def _save_history(key: str, messages: list[dict[str, Any]]) -> None:
    trimmed = messages[-HISTORY_LIMIT:]
    client = _redis_client()
    if client is not None:
        try:
            client.set(
                f"hairbee:advisor:hist:{key}",
                json.dumps(trimmed, ensure_ascii=False),
                ex=HISTORY_TTL_SECONDS,
            )
            return
        except Exception as exc:  # noqa: BLE001
            logger.warning("顾问历史写入失败，降级为进程内存储：%s", exc)
        finally:
            try:
                client.close()
            except Exception:  # noqa: BLE001
                pass
    with _memory_lock:
        _memory_history[key] = deque(trimmed, maxlen=HISTORY_LIMIT)
        _memory_expiry[key] = time.time() + HISTORY_TTL_SECONDS


# ============================================================================
# 限流
# ============================================================================
async def _enforce_rate_limit(request: Request) -> None:
    try:
        from app.core.rate_limit import enforce_rate_limit

        await enforce_rate_limit(request, "advisor", RATE_LIMIT_PER_MINUTE)
        return
    except Exception as exc:  # noqa: BLE001 - 第一阶段未启用时使用本地窗口
        from app.core.exceptions import AppError

        if isinstance(exc, AppError):
            raise
        logger.warning("统一限流不可用，使用进程内限流：%s", exc)

    host = request.client.host if request.client else "unknown"
    now = time.time()
    with _memory_lock:
        window = _memory_rate[host]
        while window and now - window[0] > 60:
            window.popleft()
        if len(window) >= RATE_LIMIT_PER_MINUTE:
            retry = max(1, int(60 - (now - window[0])))
            from app.errors import ServiceError

            raise ServiceError("RATE_LIMITED", f"操作过于频繁，请 {retry} 秒后再试", 429, {"retry_after": retry})
        window.append(now)


# ============================================================================
# 真实商品库查询
# ============================================================================
def _current_products() -> list[dict[str, Any]] | None:
    """返回当前已发布商品库的商品列表；推荐域未就绪时返回 None（不伪造）。"""
    try:
        from app.recommendation.deps import get_engine

        engine = get_engine()
        current = engine.repo.get_current_version("product")
        if not current:
            return None
        return engine.repo.load_products(current["id"], approved_only=True)
    except Exception as exc:  # noqa: BLE001 - 推荐域未启用/未迁移
        logger.info("顾问规则无法访问商品库：%s", exc.__class__.__name__)
        return None


def _pick_products(products: list[dict[str, Any]] | None, tag: str, limit: int = 3) -> list[dict[str, Any]]:
    if not products:
        return []
    matched = [p for p in products if tag in (p.get("efficacy_tags") or []) and p.get("review_status") == "approved"]
    matched.sort(key=lambda p: (int(p.get("price_cents") or 0), str(p.get("product_uid"))))
    return matched[:limit]


def _cheapest(products: list[dict[str, Any]] | None, limit: int = 3) -> list[dict[str, Any]]:
    if not products:
        return []
    items = [p for p in products if p.get("review_status") == "approved"]
    items.sort(key=lambda p: (int(p.get("price_cents") or 0), str(p.get("product_uid"))))
    return items[:limit]


def _names(items: list[dict[str, Any]]) -> str:
    return "、".join(f"《{p.get('name')}》（{round(int(p.get('price_cents') or 0) / 100, 2)} 元）" for p in items)


def _uids(items: list[dict[str, Any]]) -> list[str]:
    return [str(p.get("product_uid")) for p in items if p.get("product_uid")]


def _latest_report_summary(user_id: str | None, request: Request) -> dict[str, Any] | None:
    if not user_id:
        return None
    db = getattr(request.app.state, "db", None)
    if db is None:
        return None
    try:
        from sqlalchemy import select

        from app.user_center.models import UCReport

        with db.session() as session:
            row = session.scalars(
                select(UCReport)
                .where(UCReport.user_id == user_id)
                .order_by(UCReport.report_date.desc(), UCReport.created_at.desc())
                .limit(1)
            ).first()
            if row is None:
                return None
            return {
                "id": row.id,
                "title": row.title,
                "score": int(row.overall_score),
                "report_date": row.report_date.isoformat(),
            }
    except Exception as exc:  # noqa: BLE001 - 顾问不因报告读取失败而不可用
        logger.warning("顾问读取最新报告失败：%s", exc)
        return None


def _profile_seed(request: Request, user_id: str | None) -> dict[str, Any] | None:
    if not user_id:
        return None
    db = getattr(request.app.state, "db", None)
    if db is None:
        return None
    try:
        from app.user_center.models import UCUser

        with db.session() as session:
            user = session.get(UCUser, user_id)
            if user is None:
                return None
            hair_type = (user.hair_type or "").strip()
            scalp_type = (user.scalp_type or "").strip()
            if not hair_type and not scalp_type:
                return None
            seed: dict[str, Any] = {}
            hair_map = {
                "fine": "straight_fine",
                "medium": "straight_medium",
                "coarse": "straight_coarse",
                "wavy": "wavy",
                "curly": "curly",
            }
            if hair_type in hair_map:
                seed["hair_type"] = hair_map[hair_type]
            if scalp_type in {"oily", "dry", "normal"}:
                seed["scalp_oiliness"] = scalp_type
            elif scalp_type == "sensitive":
                seed["scalp_sensitivity"] = "high"
                seed["care_goals"] = ["scalp_soothing"]
            return seed or None
    except Exception as exc:  # noqa: BLE001
        logger.warning("顾问读取用户发质资料失败：%s", exc)
        return None


# ============================================================================
# 规则引擎
# ============================================================================
def _has_any(text: str, words: tuple[str, ...]) -> bool:
    return any(word in text for word in words)


def _reply(
    text: str,
    *,
    product_ids: list[str] | None = None,
    ingredient_ids: list[str] | None = None,
    suggestions: list[str] | None = None,
    link: dict[str, str] | None = None,
    disclaimer: bool = True,
) -> dict[str, Any]:
    return {
        "role": "assistant",
        "text": text,
        "productIds": product_ids or [],
        "ingredientIds": ingredient_ids or [],
        "suggestions": suggestions or [],
        "disclaimer": disclaimer,
        "link": link,
        # 契约外的补充字段：明确告知这不是模型输出（诚实性要求优先于字段最小化）
        "engine": "rule_engine",
        "implementation": IMPLEMENTATION,
    }


def _build_reply(
    *,
    text: str,
    request: Request,
    user_id: str | None,
    report: dict[str, Any] | None,
) -> dict[str, Any]:
    query = text.strip().lower()
    report_hint = ""
    if report:
        report_hint = f"我看过你最近一份报告「{report['title']}」（{report['score']} 分）。"

    # 1. 推荐依据 / 为什么推荐
    if _has_any(query, ("推荐", "为什么", "哪款", "哪瓶", "首选", "适合我", "买什么")):
        seed = _profile_seed(request, user_id)
        if seed is None:
            return _reply(
                "我还没拿到你的发质资料，所以不会凭空给商品排序。\n"
                "你可以先在「个人中心 → 资料」填写发质与头皮类型，或完成一次八题检测，我再按真实商品库解释推荐顺序。\n"
                "现在也可以直接告诉我：头皮是偏油、偏干还是敏感？最近有没有头屑或染烫？",
                suggestions=["头皮出油快怎么办？", "洗头频率要调整吗？", "怎么填写发质资料？"],
            )
        try:
            from app.recommendation.deps import get_engine
            from app.recommendation.schemas import RecommendationOptions, RecommendationRequest, UserProfile

            engine = get_engine()
            result = engine.recommend(
                RecommendationRequest(
                    user_key=user_id or "advisor",
                    profile=UserProfile(**seed),
                    options=RecommendationOptions(limit=3, include_trace=False, use_cache=True),
                )
            )
            recs = result.get("recommendations") or []
        except Exception as exc:  # noqa: BLE001 - 推荐域未就绪时如实说明
            logger.info("顾问推荐规则未取到商品：%s", exc.__class__.__name__)
            return _reply(
                f"{report_hint}商品推荐库当前不可用，我不编造商品给你。\n"
                "可以先按「温和清洁 + 稳定频率 + 规律作息」护理，等商品库恢复后我再给出具体排序。",
                suggestions=["头皮出油快怎么办？", "洗头频率要调整吗？"],
            )
        if not recs:
            return _reply(
                f"{report_hint}按你目前的资料，商品库里没有命中可用商品（可能被预算或成分排除条件过滤）。\n"
                "可以放宽预算或成分排除范围后再试，我不会用不存在的商品凑数。",
                suggestions=["为什么会被过滤？", "怎么调整我的发质资料？"],
            )
        lines = [f"{report_hint}按商品库实时计算，匹配度前三名是："]
        for idx, item in enumerate(recs, start=1):
            product = item.get("product") or {}
            lines.append(
                f"{idx}. 《{product.get('name')}》 {round(float(item.get('final_score') or 0) * 100)}%"
            )
            why = (item.get("why_recommended") or [])[:2]
            for reason in why:
                lines.append(f"   · {reason}")
        lines.append("排序依据是匹配度，不是广告出价。")
        return _reply(
            "\n".join(lines),
            product_ids=[str((i.get("product") or {}).get("product_uid")) for i in recs if (i.get("product") or {}).get("product_uid")],
            suggestions=["榜首这款怎么用？", "有更平价的吗？", "需要每天洗头吗？"],
            link={"label": "查看商品推荐", "to": "/products"},
        )

    # 2. 出油 / 控油
    if _has_any(query, ("出油", "油", "控油", "扁塌", "贴头皮", "清爽")):
        items = _pick_products(_current_products(), "oil_control")
        if items:
            tail = f"商品库里控油向的可选项有：{_names(items)}。先连续用 2 周观察出油节奏变化。"
        else:
            tail = "商品库当前不可用，我不给你编造具体产品；先把清洁频率与水温稳定下来。"
        return _reply(
            f"{report_hint}出油快不等于要洗得更狠，过度清洁反而容易让头皮紧绷。\n\n"
            "我会这样调：\n"
            "① 洗头频率先稳定在每 1–2 天一次，水温接近体温；\n"
            "② 洗发水只重点清洁头皮，发尾带过，护发素避开发根；\n"
            "③ 白天少摸头发，枕套 3–4 天换一次。\n\n" + tail,
            product_ids=_uids(items),
            suggestions=["这款怎么用？", "需要每天洗头吗？", "有更平价的吗？"],
            link={"label": "查看控油商品", "to": "/products"},
        )

    # 3. 头屑 / 瘙痒
    if _has_any(query, ("头屑", "屑", "发痒", "痒")):
        items = _pick_products(_current_products(), "anti_dandruff")
        tail = (
            f"商品库里去屑向的可选项有：{_names(items)}。建议每周 2–3 次与温和洗发水交替使用。"
            if items
            else "商品库当前不可用，我不给你编造具体产品；先避免高频叠加多种强功效产品。"
        )
        return _reply(
            f"{report_hint}头屑反复时，重点不是洗得更勤，而是周期性使用功效成分并观察耐受。\n\n"
            "① 功效型洗发水每周 2–3 次，与温和洗发水交替；\n"
            "② 泡沫在头皮停留 2–3 分钟再冲净，避免用力抓挠；\n"
            "③ 若出现明显红斑、厚痂、渗液或突然大量脱发，请及时就医。\n\n" + tail,
            product_ids=_uids(items),
            suggestions=["用多久能改善？", "可以每天用吗？", "敏感头皮能用吗？"],
        )

    # 4. 敏感 / 屏障
    if _has_any(query, ("敏感", "泛红", "刺痒", "紧绷", "刺痛", "屏障")):
        items = _pick_products(_current_products(), "scalp_soothing")
        tail = (
            f"商品库里舒缓向的可选项有：{_names(items)}。"
            if items
            else "商品库当前不可用，我不给你编造具体产品。"
        )
        return _reply(
            f"{report_hint}头皮敏感时，原则是「先减负，再修护」。\n\n"
            "① 暂停去角质、强清洁和多款功效产品叠加；\n"
            "② 优先低致敏香、含泛醇/神经酰胺等舒缓成分的配方；\n"
            "③ 新产品先在耳后做 24 小时局部测试。\n\n"
            "若刺痒持续超过两周或出现明显红斑，请先就医。\n\n" + tail,
            product_ids=_uids(items),
            ingredient_ids=["panthenol", "ceramide"],
            suggestions=["敏感头皮怎么洗头？", "低致敏香是什么？"],
        )

    # 5. 染烫 / 受损
    if _has_any(query, ("染", "烫", "受损", "干枯", "分叉", "毛躁", "漂", "发膜")):
        items = _pick_products(_current_products(), "repair_damage")
        tail = (
            f"商品库里修护向的可选项有：{_names(items)}。"
            if items
            else "商品库当前不可用，我不给你编造具体产品。"
        )
        return _reply(
            f"{report_hint}染烫后的修护重点在发中到发尾，而不是头皮。\n\n"
            "① 洗发后用毛巾按压吸水，不要来回搓；\n"
            "② 护发素/发膜只涂发中至发尾，停留 2 分钟再冲；\n"
            "③ 吹风机保持 15cm 距离，半干切冷风，减少高温夹板。\n\n" + tail,
            product_ids=_uids(items),
            ingredient_ids=["keratin", "panthenol"],
            suggestions=["发膜多久用一次？", "头皮也要修护吗？"],
        )

    # 6. 洗头频率
    if _has_any(query, ("频率", "多久洗", "洗几次", "天天洗", "每天洗")):
        return _reply(
            f"{report_hint}洗头频率没有统一标准，按出油速度来定更稳：\n\n"
            "① 明显出油、发根成缕：可以每天或隔天一次，重点是温和表活 + 只清洁头皮；\n"
            "② 两天左右开始出油：隔天一次通常够用；\n"
            "③ 头皮偏干、紧绷：每周 2–3 次，水温不要过热。\n\n"
            "判断标准是洗后头皮是否紧绷、发尾是否干涩，而不是「必须隔天」。",
            suggestions=["头皮出油快怎么办？", "水温多少合适？"],
        )

    # 7. 预算 / 价格
    if _has_any(query, ("预算", "便宜", "平价", "价格", "多少钱", "性价比")):
        items = _cheapest(_current_products())
        if items:
            return _reply(
                f"{report_hint}按商品库现价排序，价格较低的几款是：{_names(items)}。\n"
                "价格只影响同匹配度商品的排序，不改变发质判断；我不会为了低价推荐不适合你头皮的产品。",
                product_ids=_uids(items),
                suggestions=["哪款最适合我？", "便宜的和贵的差别在哪？"],
                link={"label": "查看全部商品", "to": "/products"},
            )
        return _reply(
            f"{report_hint}商品库当前不可用，我无法给出真实价格排序，也就不会报一个编造的价格。",
            suggestions=["商品库什么时候恢复？", "先聊护理思路"],
        )

    # 8. 成分
    if _has_any(query, ("成分", "水杨酸", "硅油", "香精", "酒精", "硫酸盐", "皂基", "泛醇")):
        return _reply(
            f"{report_hint}看成分先抓三件事：清洁表活温不温和、有没有匹配你头皮状态的功效成分、"
            "以及需不需要控制使用频率。\n\n"
            "具体成分的 INCI 名称、作用与注意事项，可以在「成分速查」里按名称检索；"
            "我不会凭印象给你编造浓度或功效结论。",
            ingredient_ids=["salicylic", "silicone", "panthenol"],
            suggestions=["水杨酸安全吗？", "硅油会堵毛囊吗？"],
            link={"label": "打开成分速查", "to": "/ingredients"},
        )

    # 9. 打卡
    if _has_any(query, ("打卡", "签到", "蜜豆")):
        return _reply(
            f"{report_hint}打卡和蜜豆都在「养护打卡」里，每天可领基础蜜豆，连续 3/7/14/21 天还有额外奖励。\n"
            "打卡记录会实时反映到首页，不用手动刷新。",
            suggestions=["第 7 天看什么？", "帮我安排这周的洗护"],
            link={"label": "打开养护打卡", "to": "/checkin"},
        )

    # 10. 兜底
    if report:
        return _reply(
            f"{report_hint}你可以问我：为什么推荐某款商品、出油/头屑/敏感怎么护理、"
            "洗头频率怎么定，或者直接问预算范围内的选择。\n"
            "涉及药品或持续加重的症状，请以皮肤科医生意见为准。",
            suggestions=SUGGESTIONS,
        )
    return _reply(
        "我还不知道你的发质情况，所以先不给具体商品建议。\n"
        "你可以完成一次八题检测，或者直接告诉我：头皮偏油/偏干/敏感？有没有头屑？最近染烫过吗？",
        suggestions=SUGGESTIONS,
        link={"label": "开始发质检测", "to": "/detect/photo"},
    )


# ============================================================================
# 路由
# ============================================================================
def build_advisor_router() -> APIRouter:
    router = APIRouter(prefix="/advisor", tags=["AI 顾问（规则降级版）"])

    @router.get("/messages", summary="顾问会话历史（匿名可用）")
    async def list_messages(
        request: Request,
        credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
    ) -> dict[str, Any]:
        user_id = _resolve_identity(credentials)
        key = _client_key(request, user_id)
        messages = _load_history(key)
        if not messages:
            report = _latest_report_summary(user_id, request)
            intro = INTRO_TEXT
            if report:
                intro = (
                    f"嗨，我是小蜜。\n我看过你最新的报告：「{report['title']}」，综合状态 {report['score']} 分。"
                    "今天想从哪聊起？"
                )
            messages = [
                {
                    "role": "assistant",
                    "text": intro,
                    "productIds": [],
                    "ingredientIds": [],
                    "suggestions": SUGGESTIONS,
                    "disclaimer": True,
                    "engine": "rule_engine",
                }
            ]
            _save_history(key, messages)
        model_ready = bool(__import__("os").getenv("DEEPSEEK_API_KEY", "").strip())
        return {
            "messages": messages,
            "suggestions": SUGGESTIONS,
            "meta": {
                "implementation": IMPLEMENTATION,
                "engine": "rule_engine",
                "model_ready": model_ready,
                "model_note": (
                    "已配置 DEEPSEEK_API_KEY，但本构建的顾问端点仍是规则降级实现，未调用模型。"
                    if model_ready
                    else "未配置模型密钥，按冻结契约走规则降级并标记 disclaimer。"
                ),
                "auth": "user" if user_id else "anonymous",
                "rate_limit": f"{RATE_LIMIT_PER_MINUTE}/min/IP",
            },
        }

    @router.post("/messages", summary="发送顾问消息（规则降级版，10 次/分钟/IP）")
    async def send_message(
        payload: AdvisorMessageIn,
        request: Request,
        credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
    ) -> dict[str, Any]:
        text = (payload.text or "").strip()
        if not text:
            from app.errors import ServiceError

            raise ServiceError("EMPTY_MESSAGE", "消息内容不能为空", 400)

        await _enforce_rate_limit(request)

        user_id = _resolve_identity(credentials)
        key = _client_key(request, user_id)
        report = _latest_report_summary(user_id, request)
        reply = _build_reply(text=text, request=request, user_id=user_id, report=report)

        history = _load_history(key)
        history.append({"role": "user", "text": text})
        history.append(reply)
        _save_history(key, history)
        return {"reply": reply}

    return router


def register(app: Any) -> None:
    """供主控在合并阶段挂载：``register(app)`` 即挂到 /api/v1 前缀（幂等）。"""
    # FastAPI 0.168+ 的 include_router 是惰性的（app.routes 里是 _IncludedRouter 包装），
    # 不能靠遍历 app.routes 判断是否已挂载，因此用 app.state 标记位保证幂等。
    if getattr(app.state, "advisor_router_registered", False):
        logger.info("advisor 路由已挂载，跳过重复注册")
        return
    app.include_router(build_advisor_router(), prefix="/api/v1")
    app.state.advisor_router_registered = True


__all__ = [
    "AdvisorMessageIn",
    "IMPLEMENTATION",
    "RATE_LIMIT_PER_MINUTE",
    "build_advisor_router",
    "register",
]
