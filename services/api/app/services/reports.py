"""报告组装、Markdown 导出与持久化。"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from sqlalchemy import func, select

from ..db import Database
from ..errors import NotFoundError
from ..models import AICall, Analysis, Report
from .store import iso

DISCLAIMER = (
    "本报告由发小蜜 AI 多智能体基于你提供的照片与问卷生成，仅用于日常头皮与头发护理参考，"
    "不构成医疗诊断、处方或治疗建议。照片受光线、角度与画质影响，结论存在局限；"
    "如出现持续或加重的头皮/掉发问题，请前往正规医院皮肤科就诊。"
)


def _usage_summary(db: Database, analysis_id: str) -> dict[str, Any]:
    with db.session() as session:
        row = session.execute(
            select(
                func.coalesce(func.sum(AICall.cost_cny), 0.0),
                func.coalesce(func.sum(AICall.total_tokens), 0),
                func.count(AICall.id),
            ).where(AICall.analysis_id == analysis_id)
        ).one()
    with db.session() as session:
        unpriced = session.scalar(
            select(func.count(AICall.id)).where(
                AICall.analysis_id == analysis_id,
                AICall.status.in_(["success", "invalid_output"]),
                AICall.pricing_configured.is_(False),
            )
        )
    return {
        "cny": round(float(row[0] or 0.0), 6),
        "total_tokens": int(row[1] or 0),
        "calls": int(row[2] or 0),
        "all_calls_priced": int(unpriced or 0) == 0,
    }


def compose_report_content(
    *,
    analysis_id: str,
    nickname: str,
    plan: dict[str, Any],
    vision: dict[str, Any],
    profile: dict[str, Any],
    recommendations: dict[str, Any],
    retrieval: dict[str, Any],
    content: dict[str, Any] | None,
    degradation_notes: list[str],
    agent_trace: list[dict[str, Any]],
    cost: dict[str, Any],
    cross_validation: dict[str, Any] | None = None,
    product_recommendations: dict[str, Any] | None = None,
    generated_at: datetime | None = None,
) -> dict[str, Any]:
    now = generated_at or datetime.now(timezone.utc)
    return {
        "schema_version": "1.0",
        "title": "发小蜜 · 专属头皮发质分析报告",
        "subject": {"nickname": nickname or "发友", "generated_at": iso(now)},
        "degraded": bool(degradation_notes),
        "degradation_notes": degradation_notes,
        "plan": plan,
        "vision": vision or None,
        "sources": {
            "vision": "照片可见特征" if vision else None,
            "hair_profile": ["用户问卷自述", "AI综合建议"] + (["照片可见特征"] if vision else []),
            "cross_validation": "确定性规则计算" if cross_validation else None,
            "recommendations": "AI综合建议",
        },
        "cross_validation": cross_validation,
        "hair_profile": profile,
        "recommendations": recommendations,
        "product_recommendations": product_recommendations,
        "content": content,
        "retrieval": retrieval,
        "ai_trace": {"agents": agent_trace},
        "cost": cost,
        "disclaimer": DISCLAIMER if vision else "仅依据问卷自述生成，未分析照片。仅供日常护理参考，不能用于诊断。持续不适请就医。",
    }


def render_markdown(report: dict[str, Any]) -> str:
    lines: list[str] = []
    plan = report.get("plan") or {}
    vision = report.get("vision") or {}
    profile = report.get("hair_profile") or {}
    recs = report.get("recommendations") or {}
    content = report.get("content")
    retrieval = report.get("retrieval") or {}
    cross = report.get("cross_validation") or {}
    products = report.get("product_recommendations") or {}

    def add(text: str = "") -> None:
        lines.append(text)

    def bullets(items: list[Any]) -> None:
        for item in items or []:
            add(f"- {item}")

    add(f"# {report.get('title', '发小蜜 · 专属头皮发质分析报告')}")
    add()
    add(f"- 报告对象：{report['subject']['nickname']}")
    add(f"- 生成时间：{report['subject']['generated_at']}")
    add(f"- 报告状态：{'降级完成' if report.get('degraded') else '完整'}（任务 ID：{report.get('analysis_id', '')}）")
    if report.get("degraded"):
        add("- 降级说明：")
        bullets(report.get("degradation_notes") or [])
    add()
    add("## 一、核心结论")
    add(profile.get("summary", ""))
    add()
    add("## 二、发质档案")
    add(f"- 发质类型：{profile.get('hair_type_assessment', '')}")
    add(f"- 头皮类型：{profile.get('scalp_type', '')}")
    add(f"- 出油评分：{profile.get('oiliness_score', '')} / 5")
    add(f"- 头屑等级：{profile.get('dandruff_level', '')}")
    add(f"- 掉发风险：{profile.get('hair_loss_risk', '')}")
    add(f"- 发丝状态：{profile.get('hair_quality', '')}")
    add(f"- 是否需要专业评估：{'是' if profile.get('professional_advice_needed') else '否'}")
    add(f"- 置信度：{profile.get('confidence', '')}")
    add()
    add("### 关键发现")
    bullets(profile.get("key_findings") or [])
    add()
    add("### 可能的影响因素")
    bullets(profile.get("contributing_factors") or [])
    if profile.get("information_gaps"):
        add()
        add("### 信息缺口与局限")
        bullets(profile.get("information_gaps") or [])
    add()
    if vision:
        add("## 三、问卷 × 照片双模态交叉验证")
        if cross:
            add(cross.get("summary", ""))
            add(f"- 一致性结论：{cross.get('overall', '')}")
            cap = cross.get("confidence_cap")
            add(f"- 结论置信度上限：{cap if cap is not None else '未设定（不限制）'}")
            add()
            conflicts = cross.get("conflicts") or []
            if conflicts:
                add("### 需要补充确认的不一致点")
                for item in conflicts:
                    add(f"- **{item.get('label')}**：{item.get('questionnaire')}；{item.get('photo')}。{item.get('note')}")
                add()
            consistent = cross.get("consistent_evidence") or []
            if consistent:
                add("### 一致证据")
                for item in consistent:
                    add(f"- **{item.get('label')}**：{item.get('questionnaire')}；{item.get('photo')}。{item.get('note')}")
                add()
            insufficient = cross.get("insufficient_evidence") or []
            if insufficient:
                add("### 证据不足（不判定为矛盾，仅降低确定性）")
                for item in insufficient:
                    add(f"- **{item.get('label')}**：{item.get('note')}")
                add()
            follow_ups = cross.get("follow_up_questions") or []
            if follow_ups:
                add("### 建议补充的问题")
                for item in follow_ups:
                    add(f"- {item.get('question')}（{item.get('label')}）")
                add()
            advice = cross.get("photo_advice") or []
            if advice:
                add("### 重新拍摄提示")
                bullets(advice)
                add()
            if cross.get("disclaimer"):
                add(f"> {cross.get('disclaimer')}")
        else:
            add("本次报告未包含交叉验证结果。")
        add()
        add("## 四、拍照观察（非诊断）")
        add(f"- 头皮可见度：{vision.get('scalp_visibility', '')}")
        add(f"- 发量观感：{vision.get('hair_density_appearance', '')}")
        add(f"- 发际线观感：{vision.get('hairline_appearance', '')}")
        add(f"- 视觉置信度：{vision.get('confidence', '')}")
        add()
        add("### 头皮观察")
        bullets(vision.get("scalp_notes") or [])
        add()
        add("### 发丝观察")
        bullets(vision.get("hair_shaft_notes") or [])
        add()
        add("### 视觉局限")
        bullets(vision.get("limitations") or [])
        add()
    else:
        add("本次仅分析问卷，未进行照片识别或交叉验证。")
    add("## 五、护理建议")
    add(recs.get("strategy_summary", ""))
    add()
    add("### 日常护理流程")
    for step in recs.get("routine") or []:
        add(
            f"{step.get('order')}. **{step.get('title')}**（{step.get('timing')} / {step.get('frequency')}）"
        )
        for how in step.get("how_to") or []:
            add(f"   - {how}")
        for caution in step.get("cautions") or []:
            add(f"   - 注意：{caution}")
    add()
    add("### 成分选择方向")
    for item in recs.get("ingredient_guidance") or []:
        add(f"- **{item.get('goal')}**：关注 {'、'.join(item.get('look_for') or [])}")
        if item.get("avoid_or_limit"):
            add(f"  - 避免/限制：{'、'.join(item.get('avoid_or_limit') or [])}")
        add(f"  - {item.get('note')}")
    add()
    add("### 生活习惯")
    bullets(recs.get("lifestyle_habits") or [])
    add()
    add("### 常见误区与应避免做法")
    bullets(recs.get("avoid_list") or [])
    add()
    add("### 何时寻求专业帮助")
    bullets(recs.get("professional_escalation") or [])
    add()
    add("## 六、商品候选推荐（确定性规则过滤与排序）")
    if products:
        catalog = products.get("catalog") or {}
        notices = products.get("notices") or []
        if catalog.get("is_demo", True):
            add("> 当前商品库为合成演示数据集（所有品牌、价格、功效、备案信息均为演示占位，非真实在售商品、不含购买链接）。以下仅用于展示过滤、排序与可解释推荐流程。")
        filters = products.get("filters") or {}
        if filters.get("total_products") is not None:
            add(f"- 商品库共 {filters.get('total_products')} 条，通过合规核验 {filters.get('approved_products', 0)} 条（排除 {filters.get('excluded_by_compliance', 0)} 条违规/无法核验样本）")
            filtered = filters.get("filtered_out") or {}
            if filtered:
                add("- 硬性条件过滤：" + "；".join(f"{k} 排除 {v} 条" for k, v in filtered.items()) + f"；剩余候选 {filters.get('remaining_candidates', 0)} 条")
        selected = products.get("selected") or []
        if selected:
            add()
            for item in selected:
                flag = "【演示商品】" if item.get("is_demo", True) else ""
                add(f"### {item.get('rank')}. {item.get('name')}（{item.get('brand')}）{flag} ¥{item.get('price_cny', item.get('price_cents', 0) / 100 if item.get('price_cents') else 0)}")
                reasons = "；".join(r.get("text", "") for r in item.get("match_reasons") or [])
                if reasons:
                    add(f"- 入选理由：{reasons}")
                if item.get("cautions"):
                    add(f"- 注意：{item.get('cautions')}")
                if item.get("purchase_url") is None:
                    add("- 购买链接：无（演示商品不提供购买链接）")
        else:
            add("- 在满足预算、不耐受成分过滤与合规要求后暂无合适候选商品；不编造商品，建议放宽预算或参考通用护理建议。")
        if notices:
            add("- 提示：" + " ".join(str(n) for n in notices))
    else:
        add("本次未生成商品候选推荐。")
    add()
    add("## 七、7 日养护内容")
    if content:
        add(f"### {content.get('headline', '')}")
        add(content.get("intro", ""))
        add()
        for day in content.get("seven_day_plan") or []:
            add(f"**Day {day.get('day')} · {day.get('theme')}**")
            for action in day.get("actions") or []:
                add(f"- {action}")
            add(f"- 温柔提醒：{day.get('reminder')}")
            add()
        add("### 误区澄清")
        for item in content.get("myth_busters") or []:
            add(f"- 误区：{item.get('myth')}")
            add(f"  - 事实：{item.get('truth')}")
        add()
        add("### 可收藏要点")
        bullets(content.get("key_takeaways") or [])
        add()
        add(f"> {content.get('share_caption', '')}")
    else:
        add("本次未能生成 7 日养护内容（ContentAgent 调用失败），核心发质档案与护理建议已正常保存。")
    add()
    add("## 八、依据与可追溯信息")
    add(f"- 知识检索模式：{retrieval.get('mode', '')}{'（降级）' if retrieval.get('degraded') else ''}")
    sources = retrieval.get("sources") or []
    if sources:
        add("- 参考知识条目：")
        bullets([f"{s.get('title')}（{s.get('id')}）" for s in sources])
    if retrieval.get("degraded"):
        add(f"- 检索降级原因：{retrieval.get('fallback_reason', '')}")
    add("- 智能体调用轨迹：")
    for item in (report.get("ai_trace") or {}).get("agents") or []:
        add(
            f"  - {item.get('agent')}：{item.get('status', 'success')}，"
            f"模型 {item.get('provider', '-')}/{item.get('model', '-')}，"
            f"耗时 {item.get('latency_ms', 0)}ms，tokens {item.get('total_tokens', '-')}，"
            f"费用 ¥{item.get('cost_cny', 0):.6f}"
        )
    cost = report.get("cost") or {}
    add(f"- 本次模型调用：{cost.get('calls', 0)} 次，共 {cost.get('total_tokens', 0)} tokens，费用 ¥{cost.get('cny', 0.0):.6f} 元")
    if not cost.get("all_calls_priced", True):
        add("- 费用说明：部分模型未配置单价（AI_PRICING_JSON），对应调用费用记为 0。")
    add()
    add("## 九、免责声明")
    add(report.get("disclaimer", DISCLAIMER))
    add()
    return "\n".join(lines)


def create_report(
    db: Database,
    *,
    analysis_id: str,
    plan: dict[str, Any],
    vision: dict[str, Any],
    profile: dict[str, Any],
    recommendations: dict[str, Any],
    retrieval: dict[str, Any],
    content: dict[str, Any] | None,
    degradation_notes: list[str],
    agent_trace: list[dict[str, Any]],
    cross_validation: dict[str, Any] | None = None,
    product_recommendations: dict[str, Any] | None = None,
) -> str:
    """在调用全部结束后汇总费用并保存报告（幂等：同一分析重复保存递增 version）。"""
    now = datetime.now(timezone.utc)
    cost = _usage_summary(db, analysis_id)
    with db.session() as session:
        analysis = session.get(Analysis, analysis_id)
        if analysis is None:
            raise NotFoundError("分析任务不存在")
        payload = compose_report_content(
            analysis_id=analysis_id,
            nickname=analysis.nickname,
            plan=plan,
            vision=vision,
            profile=profile,
            recommendations=recommendations,
            retrieval=retrieval,
            content=content,
            degradation_notes=degradation_notes,
            agent_trace=agent_trace,
            cost=cost,
            cross_validation=cross_validation,
            product_recommendations=product_recommendations,
            generated_at=now,
        )
        payload["analysis_id"] = analysis_id
        markdown = render_markdown(payload)
        status = "degraded" if degradation_notes else "final"
        existing = session.scalars(select(Report).where(Report.analysis_id == analysis_id)).first()
        if existing is None:
            report = Report(
                analysis_id=analysis_id,
                status=status,
                version=1,
                content_json=payload,
                markdown=markdown,
                created_at=now,
            )
            session.add(report)
            session.flush()
            report_id = report.id
        else:
            existing.status = status
            existing.version = (existing.version or 1) + 1
            existing.content_json = payload
            existing.markdown = markdown
            existing.created_at = now
            session.flush()
            report_id = existing.id
    return report_id


def get_report_payload(db: Database, analysis_id: str | None = None, report_id: str | None = None) -> dict[str, Any]:
    with db.session() as session:
        stmt = select(Report)
        if report_id:
            stmt = stmt.where(Report.id == report_id)
        elif analysis_id:
            stmt = stmt.where(Report.analysis_id == analysis_id)
        else:
            raise ValueError("缺少报告标识")
        report = session.scalars(stmt).first()
        if report is None:
            raise NotFoundError("报告尚未生成")
        return {
            "id": report.id,
            "analysis_id": report.analysis_id,
            "status": report.status,
            "version": report.version,
            "created_at": iso(report.created_at),
            "content": report.content_json,
            "markdown": report.markdown,
        }
