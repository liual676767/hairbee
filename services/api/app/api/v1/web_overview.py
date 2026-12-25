"""Round 2 / Agent A：Web 端 remote 模式所需的聚合端点。

范围（冻结文档 §2.2-2、§6 Agent A）
-----------------------------------
1. ``GET /api/v1/home/overview``  Bearer 可选，聚合个人中心概览 / 今日打卡 / 最近一份已投影
   报告摘要 / Top 3 推荐，字段对齐 ``apps/web/src/types/index.ts#HomeOverview``。
2. ``GET /api/v1/questionnaire`` 返回八题发质问卷，结构对齐 ``DiagnosisQuestion[]``
   （题目数据见 ``app/api/v1/questionnaire_data.py``，不 import 任何前端代码）。

诚实性约束
----------
- 所有数字（蜜豆 / 优惠券 / 收藏 / 报告 / 打卡）都来自数据库实时统计，不写死。
- ``latestReport`` 是**个人中心报告投影的摘要**（``uc_reports`` 行），不是完整的
  ``AnalysisReport``：投影表没有发质档案、逐项 issue 与 AI 元数据，因此
  ``profile`` 明确返回 ``null``，并给出 ``analysisId`` / ``reportId`` 让前端按需取详情；
  绝不为了填满字段而编造发质倾向、评分细项或 AI 元数据。
- ``recommendations`` 只来自第四阶段已发布商品数据集（``reco_products`` 审核通过 +
  当前版本），由 ``RecommendationEngine`` 真实计算；画像缺失或数据集未发布时返回空数组，
  并在 ``recommendations_note`` 里说明原因。
- 匿名访问返回 200 + ``demo_mode: true`` 的中性结构（报告/推荐为空，蜜豆等统计为 0）；
  带 Bearer 但凭证无效时返回 401（让前端清理本地令牌），不静默降级成"看似已登录"。

挂载
----
本模块不修改 ``app/main.py``。路由通过 ``app/api/v1/router.py``（本轮 A 专属）挂到
``/api/v1`` 前缀下，由主控在合并时统一生效。
"""

from __future__ import annotations

import logging
from datetime import date, datetime, timedelta, timezone
from typing import Any

from fastapi import APIRouter, Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.api.v1.questionnaire_data import questionnaire_payload

logger = logging.getLogger("hairbee.api.v1.web_overview")

router = APIRouter(tags=["Web 首页聚合"])

_bearer = HTTPBearer(auto_error=False, scheme_name="OptionalBearer", description="可选 Bearer <access_token>")

CYCLE_LENGTH = 21
WEEKDAY_CN = ("日", "一", "二", "三", "四", "五", "六")

# 与 apps/web/src/store/index.ts 的 checkin 里程碑文案一致；reward 一律取后端真实档位。
MILESTONE_COPY: dict[int, tuple[str, str]] = {
    7: ("屏障观察建议", "解锁头皮屏障 7 天观察清单"),
    14: ("成分复盘", "解锁一次成分耐受复盘模板"),
    21: ("趋势证书", "生成 21 天发质趋势证书"),
}

# 个人中心未启用时的冻结常量副本（仅用于中性演示结构，不作为业务写入依据）。
_FALLBACK_BASE_POINTS = 5
_FALLBACK_TIER_POINTS: dict[int, int] = {3: 10, 7: 20, 14: 40, 21: 80}

# 第四阶段 efficacy_tags -> Web HairProfileId（无法对应的标签直接丢弃，不臆造）
_EFFICACY_TO_WEB_TAG: dict[str, str] = {
    "oil_control": "oil_control",
    "volume": "volume_balance",
    "repair_damage": "repair_damaged",
    "anti_dandruff": "anti_dandruff",
    "scalp_soothing": "sensitive_care",
}

# 商品品类 -> 前端瓶型占位（纯视觉键，不构成商品信息）
_CATEGORY_TO_SHAPE: dict[str, str] = {
    "shampoo": "pump",
    "conditioner": "tube",
    "scalp_serum": "amber",
    "hair_mask": "squat",
}
# 功效标签 -> 前端配色占位（纯视觉键）
_EFFICACY_TO_PALETTE: dict[str, str] = {
    "oil_control": "blush",
    "scalp_soothing": "sage",
    "anti_dandruff": "amber",
    "repair_damage": "oat",
    "volume": "honey",
    "hydrating": "ivory",
}
_CATEGORY_SUFFIXES = ("洗发水", "洗发露", "洗发乳", "护发素", "头皮精华", "发膜", "精华液")


# ============================================================================
# 问卷
# ============================================================================
@router.get("/questionnaire", summary="八题发质问卷（Web remote 模式）")
def get_questionnaire() -> dict[str, Any]:
    """返回八题问卷，结构对齐 ``DiagnosisQuestion[]``（额外带 total/version/source）。"""
    return questionnaire_payload()


# ============================================================================
# 首页聚合
# ============================================================================
@router.get("/home/overview", summary="首页聚合（Web remote 模式，Bearer 可选）")
def get_home_overview(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
) -> dict[str, Any]:
    from app.user_center.timeutil import local_today

    today = local_today()
    db = getattr(request.app.state, "db", None)

    if credentials is None or not (credentials.credentials or "").strip():
        payload = _demo_overview(today)
        if db is None:
            payload["notes"].append("个人中心模块未启用，匿名请求只能返回中性演示结构。")
        return payload

    if db is None:
        # 带令牌却没有个人中心模块：无法校验/聚合，明确失败而不是假装成功。
        from app.errors import ServiceError

        raise ServiceError(
            "SERVICE_UNAVAILABLE",
            "当前部署未启用个人中心模块，无法校验登录状态，请以匿名方式访问或联系管理员",
            503,
        )

    from app.integration.auth_bridge import make_unified_require_auth
    from app.user_center import content_service, overview_service
    from app.user_center.models import UCCheckin, UCReport

    with db.session() as session:
        ctx = make_unified_require_auth()(request, credentials, session)
        user = ctx.user
        overview = overview_service.overview_payload(session, user, today)
        checked_dates = {
            row
            for row in session.scalars(
                _checkin_date_stmt(UCCheckin, user.id, today - timedelta(days=CYCLE_LENGTH))
            ).all()
        }
        latest_row = session.scalars(_latest_report_stmt(UCReport, user.id)).first()
        latest = content_service.report_summary(latest_row) if latest_row is not None else None
        if latest is not None:
            latest["analysisId"] = latest_row.source_ref
            latest["score"] = latest_row.overall_score
            latest["reportDate"] = latest_row.report_date.isoformat()
            latest["metrics"] = {key: int((latest_row.metrics or {}).get(key, 0)) for key in (latest_row.metrics or {})}
            latest["isProjection"] = True
            latest["profile"] = None
            latest["profileNote"] = "个人中心报告为投影摘要，不含发质倾向档案；完整报告请按 analysisId 读取。"
        user_payload = _user_payload(user, overview)
        checkin_payload = _checkin_status(
            today=today,
            checked_dates=checked_dates,
            streak=int(overview["checkin"]["current_streak"]),
            today_checked=bool(overview["checkin"]["checked_in_today"]),
            total_checkins=int(overview["stats"]["checkin_days"]),
            base_points=int(overview["checkin"]["base_points"]),
            tier_points={
                int(tier["milestone"]): int(tier["points"])
                for tier in overview["rewards"]["tiers"]
            },
        )
        stats = overview["stats"]
        membership_name = overview["membership"]["plan_name"]
        profile_seed = _profile_seed(user)
        user_key = user.id

    recommendations, reco_note = _recommendations(user_key, profile_seed)

    return {
        "demo_mode": False,
        "user": user_payload,
        "latestReport": latest,
        "checkin": checkin_payload,
        "beans": int(stats["points_balance"]),
        "couponCount": int(stats["coupons_usable"]),
        "favoriteCount": int(stats["favorites"]),
        "reportCount": int(stats["reports"]),
        "recommendations": recommendations,
        "recommendations_note": reco_note,
        "membership": membership_name,
        "server_date": overview["server_date"],
        "notes": [
            "统计数字来自 uc_* 业务表实时查询；推荐来自 reco_products 当前已发布版本。",
        ],
        "sources": {
            "user": "uc_users（经第一阶段 JWT 桥接）",
            "stats": "GET /api/v1/user-center/overview 同源统计（overview_service）",
            "checkin": "uc_checkins / uc_streak_reward_claims",
            "latestReport": "uc_reports 投影摘要",
            "recommendations": "reco_products（当前已发布版本，审核通过）",
        },
    }


# ============================================================================
# 查询语句（只读）
# ============================================================================
def _checkin_date_stmt(model: Any, user_id: str, since: date) -> Any:
    from sqlalchemy import select

    return select(model.checkin_date).where(model.user_id == user_id, model.checkin_date >= since)


def _latest_report_stmt(model: Any, user_id: str) -> Any:
    from sqlalchemy import select

    return (
        select(model)
        .where(model.user_id == user_id)
        .order_by(model.report_date.desc(), model.created_at.desc())
        .limit(1)
    )


# ============================================================================
# 结构组装
# ============================================================================
def _demo_overview(today: date) -> dict[str, Any]:
    return {
        "demo_mode": True,
        "user": {
            "handle": "访客",
            "uid": "",
            "phone": "",
            "member": "未登录",
            "joinedAt": "",
        },
        "latestReport": None,
        "checkin": _checkin_status(
            today=today,
            checked_dates=set(),
            streak=0,
            today_checked=False,
            total_checkins=0,
            base_points=_fallback_constants()[0],
            tier_points=_fallback_constants()[1],
        ),
        "beans": 0,
        "couponCount": 0,
        "favoriteCount": 0,
        "reportCount": 0,
        "recommendations": [],
        "recommendations_note": "未登录，不返回个性化推荐；登录并补充发质资料后按真实商品库计算。",
        "membership": "未登录",
        "server_date": today.isoformat(),
        "notes": [
            "当前为中性演示结构：未登录状态下不返回任何报告或推荐，也不伪造蜜豆/打卡数据。",
        ],
        "sources": {
            "user": "anonymous",
            "stats": "anonymous",
            "checkin": "anonymous",
            "latestReport": "anonymous",
            "recommendations": "anonymous",
        },
    }


def _fallback_constants() -> tuple[int, dict[int, int]]:
    try:
        from app.user_center.constants import CHECKIN_BASE_POINTS, STREAK_REWARDS

        return int(CHECKIN_BASE_POINTS), {int(k): int(v) for k, v in STREAK_REWARDS.items()}
    except Exception:  # noqa: BLE001 - 个人中心未启用时使用冻结常量副本
        return _FALLBACK_BASE_POINTS, dict(_FALLBACK_TIER_POINTS)


def _tier_reward(day: int, base_points: int, tier_points: dict[int, int]) -> int:
    return int(tier_points.get(day, base_points))


def _checkin_status(
    *,
    today: date,
    checked_dates: set[date],
    streak: int,
    today_checked: bool,
    total_checkins: int,
    base_points: int,
    tier_points: dict[int, int],
) -> dict[str, Any]:
    """按 apps/web/src/types/index.ts#CheckinStatus 组装打卡状态（数值全部来自数据库）。"""
    streak = max(0, int(streak))
    cycle_day = 0 if streak == 0 else ((streak - 1) % CYCLE_LENGTH) + 1
    display_day = min(max(cycle_day, 1) if today_checked else streak + 1, CYCLE_LENGTH)
    next_reward = (
        _tier_reward(min(cycle_day + 1, CYCLE_LENGTH), base_points, tier_points)
        if today_checked
        else _tier_reward(display_day, base_points, tier_points)
    )

    milestones: list[dict[str, Any]] = []
    for day in sorted(MILESTONE_COPY):
        title, desc = MILESTONE_COPY[day]
        milestones.append(
            {
                "day": day,
                "title": title,
                "desc": desc,
                "reward": _tier_reward(day, base_points, tier_points),
                "unlocked": streak >= day,
                "isNext": (not today_checked) and display_day == day and streak < day,
            }
        )

    week: list[dict[str, Any]] = []
    for offset in range(6, -1, -1):
        current = today - timedelta(days=offset)
        week.append(
            {
                "date": current.isoformat(),
                "weekday": WEEKDAY_CN[(current.weekday() + 1) % 7],
                "checked": current in checked_dates,
                "isToday": current == today,
                "isFuture": False,
            }
        )

    return {
        "today": today.isoformat(),
        "todayChecked": bool(today_checked),
        "streak": streak,
        "displayDay": display_day,
        "cycleDay": cycle_day,
        "cycleLength": CYCLE_LENGTH,
        "progressPercent": round(display_day / CYCLE_LENGTH * 100),
        "nextReward": int(next_reward),
        "totalCheckins": int(total_checkins),
        "completedCycles": streak // CYCLE_LENGTH,
        "milestones": milestones,
        "week": week,
    }


def _user_payload(user: Any, overview: dict[str, Any]) -> dict[str, Any]:
    from app.user_center.auth_service import mask_phone
    from app.user_center.timeutil import CN_TZ

    created = getattr(user, "created_at", None)
    joined = ""
    if isinstance(created, datetime):
        aware = created.replace(tzinfo=timezone.utc) if created.tzinfo is None else created
        joined = aware.astimezone(CN_TZ).date().isoformat()
    return {
        "handle": (getattr(user, "nickname", "") or getattr(user, "username", "") or "发友"),
        "uid": getattr(user, "username", "") or "",
        "phone": mask_phone(getattr(user, "phone", None)),
        "member": overview["membership"]["plan_name"],
        "joinedAt": joined,
    }


def _profile_seed(user: Any) -> dict[str, Any] | None:
    """把个人中心档案里的发质/头皮字段映射为第四阶段画像输入；缺失则返回 None。"""
    hair_type = (getattr(user, "hair_type", "") or "").strip()
    scalp_type = (getattr(user, "scalp_type", "") or "").strip()
    if not hair_type and not scalp_type:
        return None
    profile: dict[str, Any] = {}
    hair_map = {
        "fine": "straight_fine",
        "medium": "straight_medium",
        "coarse": "straight_coarse",
        "wavy": "wavy",
        "curly": "curly",
    }
    if hair_type in hair_map:
        profile["hair_type"] = hair_map[hair_type]
    if scalp_type in {"oily", "dry", "normal"}:
        profile["scalp_oiliness"] = scalp_type
    elif scalp_type == "sensitive":
        # 第四阶段没有 "sensitive" 头皮枚举，用真实存在的敏感度字段表达，不臆造枚举值。
        profile["scalp_sensitivity"] = "high"
        profile["care_goals"] = ["scalp_soothing"]
    return profile or None


def _recommendations(user_key: str, profile_seed: dict[str, Any] | None) -> tuple[list[dict[str, Any]], str]:
    if profile_seed is None:
        return [], "个人资料未填写发质/头皮类型，暂不生成个性化推荐（不伪造数据）。"
    try:
        from app.recommendation.deps import get_engine
        from app.recommendation.errors import RecoError
        from app.recommendation.schemas import RecommendationOptions, RecommendationRequest, UserProfile

        request = RecommendationRequest(
            user_key=user_key,
            profile=UserProfile(**profile_seed),
            options=RecommendationOptions(limit=3, include_trace=False, use_cache=True),
        )
        engine = get_engine()
        result = engine.recommend(request)
    except RecoError as exc:
        logger.info("首页推荐未生成（推荐域业务错误）: %s", getattr(exc, "message", exc))
        return [], f"推荐暂不可用：{getattr(exc, 'message', '推荐引擎未就绪')}"
    except Exception as exc:  # noqa: BLE001 - 推荐属于增强能力，失败不影响首页其他数据
        logger.warning("首页推荐生成失败: %s", exc)
        return [], "推荐引擎当前不可用（商品数据集未发布或数据库未就绪），本轮返回空列表。"

    items: list[dict[str, Any]] = []
    for item in result.get("recommendations") or []:
        product = item.get("product") or {}
        if not product.get("id"):
            continue
        items.append(
            {
                "product": _web_product(product),
                "fitScore": int(round(float(item.get("final_score") or 0.0) * 100)),
                "reasons": list(item.get("why_recommended") or []),
                "matchedIngredients": _matched_ingredients(product),
            }
        )
    note = "按第四阶段已发布商品库实时计算；匹配度=加权得分×100。"
    if not items:
        note = "当前商品库未命中可用商品，返回空列表（未编造商品）。"
    return items, note


def _matched_ingredients(product: dict[str, Any]) -> list[dict[str, Any]]:
    ingredients = [i for i in product.get("ingredients") or [] if i.get("is_key_active")] or list(
        product.get("ingredients") or []
    )
    out: list[dict[str, Any]] = []
    for ing in ingredients[:3]:
        name = ing.get("display_name") or ing.get("inci_name") or ""
        if not name:
            continue
        benefit = "、".join(str(f) for f in (ing.get("functions") or [])[:2])
        out.append({"name": name, "benefit": benefit, "inci": ing.get("inci_name") or ""})
    return out


def _web_product(product: dict[str, Any]) -> dict[str, Any]:
    """把第四阶段 ``public_product`` 投影成 Web ``Product``。

    说明：``qualityScore`` / ``reviews`` / ``originalPrice`` 在后端商品库中不存在，
    这里分别返回 0 / 空数组 / 缺省，不编造质量分、用户评论或划线价；
    ``visual`` 是按品类与功效标签派生的**视觉占位键**，不代表包装实物。
    """
    name = str(product.get("name") or "")
    short_name = name
    for suffix in _CATEGORY_SUFFIXES:
        if name.endswith(suffix) and len(name) > len(suffix) + 2:
            short_name = name[: -len(suffix)]
            break
    efficacy = [str(t) for t in product.get("efficacy_tags") or []]
    tags = []
    for tag in efficacy:
        mapped = _EFFICACY_TO_WEB_TAG.get(tag)
        if mapped and mapped not in tags:
            tags.append(mapped)
    palette = next((_EFFICACY_TO_PALETTE[t] for t in efficacy if t in _EFFICACY_TO_PALETTE), "ivory")
    shape = _CATEGORY_TO_SHAPE.get(str(product.get("category") or ""), "pump")
    net_ml = product.get("net_content_ml")
    usage_text = str(product.get("usage") or "").strip()
    usage = [part.strip() for part in usage_text.replace("\n", "；").split("；") if part.strip()]
    return {
        "id": product.get("product_uid") or product.get("id"),
        "productUid": product.get("product_uid"),
        "name": name,
        "shortName": short_name,
        "brand": product.get("brand") or "",
        "brandEn": str(product.get("brand_code") or "").upper(),
        "series": product.get("category_label") or "",
        "price": float(product.get("price_yuan") or 0),
        "capacity": f"{net_ml}ml" if net_ml else "",
        "descriptor": product.get("claim_text") or "",
        "tags": tags,
        "ingredients": _matched_ingredients(product),
        "caution": product.get("cautions") or "",
        "qualityScore": 0,
        "commercial": False,
        "visual": {"palette": palette, "shape": shape},
        "usage": usage,
        "reviews": [],
        "dataSource": "reco_products（当前已发布版本）",
        "isDemo": bool(product.get("is_demo")),
        "qualityScoreNote": "后端商品库没有质量评分字段，本字段固定 0，前端不得据此排序。",
    }


__all__ = ["router", "get_home_overview", "get_questionnaire"]
