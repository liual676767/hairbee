"""发小蜜 HairBee · 第十阶段：AI 评测执行器（真实执行，不编造指标）。

评测分两层，全部来自真实代码执行：
1) 组件层（确定性）：逐样本真实调用 `cross_validate`、`recommend_products`（真实商品目录+硬过滤规则）、
   `KnowledgeBase.retrieve`（真实 pgvector/词法检索），核对双模态期望、推荐规则、真实性、解释一致性、检索相关性；
2) 全链路层：为每条样本在数据库中创建独立分析任务（问卷 + 2 张合成 JPEG 照片），提交真实
   `AnalysisEngine`，等待终态后读取 `reports` / `ai_calls` 计算结构化成功率、完成率、耗时与成本。

执行模式：
- ``stub``：使用确定性桩模型（tests/ai/stub_provider.py::StubOpenAI）驱动真实网关/引擎/数据库代码，
  用于离线评测与回归；延迟和成本反映的是桩返回的 token 与本地执行，**不代表真实模型服务**，结果会强制标注。
- ``live``：仅在文本与视觉模型均已配置 API Key 时允许；成本按 `Settings.pricing` 配置单价与真实返回 usage 计算，
  token 用量缺失（usage_reported False）时按 0 计并单独披露，不伪造。
"""
from __future__ import annotations

import asyncio
import hashlib
import io
import json
import math
import platform
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from sqlalchemy import select

from app.ai.cross_validation import cross_validate
from app.domain.schemas import Questionnaire
from app.domain.state_machine import TERMINAL_STATES, AnalysisState
from app.evaluation.samples import SAMPLE_VERSION, ensure_samples, list_samples
from app.models import AICall, Analysis, EvalRun, Photo, Report
from app.models import Questionnaire as QuestionnaireModel
from app.products.catalog import Catalog, load_catalog
from app.products.ranker import INGREDIENT_GROUPS, recommend_products

REQUIRED_METRICS: tuple[str, ...] = (
    "structured_output_success_rate",
    "task_completion_rate",
    "knowledge_retrieval_relevance",
    "recommendation_rule_compliance_rate",
    "product_authenticity_rate",
    "user_budget_compliance_rate",
    "known_intolerance_filter_rate",
    "recommendation_explanation_consistency_rate",
    "avg_analysis_latency_ms",
    "p90_analysis_latency_ms",
    "cost_per_analysis_cny",
)

COST_TARGET_MIN_CNY = 0.010
COST_TARGET_MAX_CNY = 0.015
AVG_LATENCY_TARGET_MS = 60_000.0
P90_LATENCY_TARGET_MS = 75_000.0

TARGETS: dict[str, Any] = {
    "cost_per_analysis_cny": {
        "min": COST_TARGET_MIN_CNY,
        "max": COST_TARGET_MAX_CNY,
        "label": "单次分析成本 0.010–0.015 元",
    },
    "avg_analysis_latency_ms": {"max": AVG_LATENCY_TARGET_MS, "label": "平均完成时间 ≤ 60 秒（60000 ms）"},
    "p90_analysis_latency_ms": {"max": P90_LATENCY_TARGET_MS, "label": "P90 ≤ 75 秒（75000 ms）"},
}

_REPORT_REQUIRED_KEYS = (
    "schema_version",
    "title",
    "plan",
    "vision",
    "cross_validation",
    "hair_profile",
    "recommendations",
    "product_recommendations",
    "ai_trace",
    "cost",
)

_AGE_YEARS = {"under_18": 16, "18_24": 18, "25_34": 26, "35_44": 36, "45_plus": 46}
_ALLOWED_FACT_TYPES = {
    "efficacy_tag",
    "hair_type",
    "scalp_type",
    "fragrance",
    "questionnaire_fact",
    "feedback",
    "feedback_category",
}


def _mean(values: list[float]) -> float | None:
    return round(sum(values) / len(values), 6) if values else None


def _rate(passed: int, total: int) -> float | None:
    return round(passed / total, 6) if total else None


def _percentile(values: list[float], p: float) -> float | None:
    """最近秩法（nearest-rank）百分位，避免插值带来的“好看”偏差。"""
    if not values:
        return None
    ordered = sorted(values)
    rank = max(1, math.ceil(p / 100.0 * len(ordered)))
    return float(ordered[min(rank, len(ordered)) - 1])


def _ingredient_matches(product: dict[str, Any], term: str) -> bool:
    """与 app.products.ranker._ingredient_matches 同口径的独立核对（防止被测函数自我验证）。"""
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


def compute_target_gaps(metrics: dict[str, Any], *, execution_mode: str = "stub") -> dict[str, Any]:
    """计算实际测量值与项目目标（成本 0.010–0.015 元/次、平均 ≤60s、P90 ≤75s）的差距。

    只做算术，不修改任何实测值。stub 模式的结果不代表线上模型成本/延迟，会在 note 中写明。
    """
    mode_note = (
        "基于确定性桩模型的离线实测（含网关/引擎/数据库真实执行）；token 由桩返回，延迟为本机单进程耗时，不代表真实模型服务。"
        if execution_mode == "stub"
        else "基于真实模型服务调用的实测结果（token 与耗时取自真实返回）；若存在未配置单价的调用，其成本按 0 计，成本差距不代表完整费用。"
    )
    gaps: dict[str, Any] = {}
    cost = metrics.get("cost_per_analysis_cny")
    if cost is not None:
        cost = float(cost)
        if cost < COST_TARGET_MIN_CNY:
            relation = "below_range"
            delta = cost - COST_TARGET_MIN_CNY
            delta_pct = (delta / COST_TARGET_MIN_CNY * 100.0) if COST_TARGET_MIN_CNY else None
            met = True
            desc = f"低于目标区间下限 {COST_TARGET_MIN_CNY:.3f} 元：{delta:+.6f} 元（{delta_pct:+.1f}%）"
        elif cost > COST_TARGET_MAX_CNY:
            relation = "above_range"
            delta = cost - COST_TARGET_MAX_CNY
            delta_pct = (delta / COST_TARGET_MAX_CNY * 100.0) if COST_TARGET_MAX_CNY else None
            met = False
            desc = f"超出目标区间上限 {COST_TARGET_MAX_CNY:.3f} 元：{delta:+.6f} 元（{delta_pct:+.1f}%）"
        else:
            relation = "within_range"
            delta = 0.0
            delta_pct = 0.0
            met = True
            desc = "处于 0.010–0.015 元目标区间内"
        gaps["cost_per_analysis_cny"] = {
            "target": "0.010–0.015 元/次",
            "target_min": COST_TARGET_MIN_CNY,
            "target_max": COST_TARGET_MAX_CNY,
            "actual": round(cost, 6),
            "delta_vs_nearest_boundary_cny": round(delta, 6),
            "delta_pct_vs_nearest_boundary": round(delta_pct, 2) if delta_pct is not None else None,
            "relation": relation,
            "met": met,
            "description": desc,
            "note": mode_note,
        }
    for key, label, target in (
        ("avg_analysis_latency_ms", "平均完成时间 ≤ 60 秒", AVG_LATENCY_TARGET_MS),
        ("p90_analysis_latency_ms", "P90 ≤ 75 秒", P90_LATENCY_TARGET_MS),
    ):
        actual = metrics.get(key)
        if actual is None:
            continue
        actual = float(actual)
        delta = actual - target
        gaps[key] = {
            "target": label,
            "target_ms": target,
            "actual_ms": round(actual, 2),
            "delta_ms": round(delta, 2),
            "delta_pct": round(delta / target * 100.0, 2),
            "met": actual <= target,
            "description": ("达标，提前 %.2f ms（%.1f%%）" % (-delta, -delta / target * 100.0)) if delta <= 0 else ("超出目标 %.2f ms（%.1f%%）" % (delta, delta / target * 100.0)),
            "note": mode_note,
        }
    return gaps


def _jpeg_bytes() -> bytes:
    """生成两张照片使用的合成 JPEG（900×1200，与入库宽高一致），不含任何真实用户照片。"""
    from PIL import Image

    img = Image.new("RGB", (900, 1200), (176, 158, 140))
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=70)
    return buf.getvalue()


def _stub_photo_set(jpeg: bytes) -> list[dict[str, Any]]:
    """stub 模式的合成照片元数据（仅用于离线回归，不代表真实照片质量）。"""
    return [
        {
            "view_type": view,
            "data": jpeg,
            "width": 900,
            "height": 1200,
            "quality_status": "pass",
            "quality_passed": True,
            "quality_json": {"status": "pass", "issues": [], "checks": [], "metrics": {}},
            "sha256": hashlib.sha256(jpeg).hexdigest(),
            "original_name": f"eval-{view}.jpg",
        }
        for view in ("top", "hairline")
    ]


def _profile_for_ranking(questionnaire: dict[str, Any]) -> dict[str, Any]:
    scalp = str(questionnaire.get("scalp_oiliness") or "unsure")
    if scalp == "very_oily":
        scalp = "oily"
    elif scalp == "unsure":
        scalp = "normal"
    return {
        "hair_type_assessment": questionnaire.get("hair_type"),
        "scalp_type": scalp,
        "dandruff_level": questionnaire.get("dandruff"),
    }


class EvaluationRunner:
    def __init__(self, rt: Any, *, live_configured: bool | None = None) -> None:
        self.rt = rt
        self._live_configured = live_configured
        self._catalog: Catalog | None = None

    @property
    def catalog(self) -> Catalog:
        if self._catalog is None:
            self._catalog = load_catalog()
        return self._catalog

    # ------------------------------------------------------------------ 组件层：交叉验证
    def _cross_validation_check(self, sample: dict[str, Any]) -> dict[str, Any]:
        payload = sample["payload"]
        expected = payload.get("expectations") or {}
        cross = cross_validate(payload["questionnaire"], payload["vision"])
        actual_conflicts = [c["topic"] for c in (cross.get("conflicts") or [])]
        actual_follow = [f["topic"] for f in (cross.get("follow_up_questions") or [])]
        checks = {
            "overall": cross.get("overall") == expected.get("overall"),
            "confidence_cap": (
                expected.get("confidence_cap") is None
                or float(cross.get("confidence_cap") or 0.0) == float(expected["confidence_cap"])
            ),
            "conflicts": sorted(actual_conflicts) == sorted(expected.get("conflicts") or []),
            "requires_follow_up": (
                expected.get("requires_follow_up") is None
                or bool(cross.get("requires_follow_up")) == bool(expected.get("requires_follow_up"))
            ),
            "followup_topics_include": all(
                topic in actual_follow for topic in (expected.get("followup_topics_include") or [])
            ),
        }
        return {
            "sample_id": sample["id"],
            "pass": all(checks.values()),
            "checks": checks,
            "expected_overall": expected.get("overall"),
            "actual_overall": cross.get("overall"),
            "expected_conflicts": expected.get("conflicts") or [],
            "actual_conflicts": actual_conflicts,
            "actual_followup_topics": actual_follow,
            "confidence_cap": cross.get("confidence_cap"),
            "consistent_topics": [c.get("topic") for c in (cross.get("consistent_evidence") or [])],
            "insufficient_topics": [c.get("topic") for c in (cross.get("insufficient_evidence") or [])],
        }

    # ------------------------------------------------------------------ 组件层：商品推荐规则
    def _ranking_check(self, sample: dict[str, Any]) -> dict[str, Any]:
        payload = sample["payload"]
        qd = Questionnaire.model_validate(payload["questionnaire"]).model_dump(mode="json")
        result = recommend_products(
            questionnaire=qd,
            profile=_profile_for_ranking(qd),
            limit=3,
            catalog=self.catalog,
        )
        selected = list(result.get("selected") or [])
        approved = self.catalog.by_uid()
        excluded = self.catalog.excluded_by_uid()
        is_demo_catalog = bool(self.catalog.is_demo)

        failures: list[str] = []
        authentic_flags: list[bool] = []
        explanation_flags: list[bool] = []
        budget_flags: list[bool] = []
        intolerance_flags: list[bool] = []
        price_decimals: list[float] = []

        budget_min = qd.get("budget_min_cny")
        budget_max = qd.get("budget_max_cny")
        terms = [str(t) for t in (qd.get("intolerance_ingredients") or [])]
        fragrance_free = qd.get("fragrance_preference") == "fragrance_free"
        age = _AGE_YEARS.get(str(qd.get("age_range") or ""), 18)

        for item in selected:
            uid = str(item.get("product_uid") or "")
            product = approved.get(uid)
            raw_item = json.loads(json.dumps(item, ensure_ascii=False))
            price = float(raw_item.get("price_cny") or 0.0)
            price_decimals.append(price)

            # --- 真实性：商品必须来自已审核的目录，名称/品牌/品类/价格/链接与目录一致 ---
            authentic = product is not None and uid in approved
            if authentic:
                authentic = (
                    raw_item.get("name") == product.get("name")
                    and raw_item.get("brand") == product.get("brand")
                    and raw_item.get("category") == product.get("category")
                    and int(round(price * 100)) == int(round(float(product.get("price") or 0.0) * 100))
                )
                if is_demo_catalog:
                    authentic = authentic and raw_item.get("purchase_url") in (None, "")
                if float(product.get("age_min") or 0) > 0 and int(round(price * 100)) <= 0:
                    authentic = False
            authentic_flags.append(bool(authentic))
            if not authentic:
                failures.append(f"商品 {uid} 与目录不一致或不在已审核目录内")
            if uid in excluded:
                failures.append(f"商品 {uid} 为合规拦截商品却进入推荐: {excluded.get(uid)}")

            # --- 年龄下限 / 香精 / 耐受 ---
            if product is not None:
                if int(product.get("age_min") or 0) > age:
                    failures.append(f"商品 {uid} 年龄下限 {product.get('age_min')} 岁高于用户 {age} 岁")
                if fragrance_free:
                    has_fragrance = str(product.get("fragrance_level") or "none") != "none" or _ingredient_matches(product, "香精")
                    if has_fragrance:
                        failures.append(f"商品 {uid} 不符合无香精偏好")
                if terms:
                    hit = [term for term in terms if _ingredient_matches(product, term)]
                    intolerance_flags.append(not hit)
                    if hit:
                        failures.append(f"商品 {uid} 含已知不耐受成分: {hit}")
            else:
                if terms:
                    intolerance_flags.append(False)

            # --- 预算 ---
            in_budget = True
            if budget_min is not None and price < float(budget_min):
                in_budget = False
            if budget_max is not None and price > float(budget_max):
                in_budget = False
            budget_flags.append(in_budget)
            if not in_budget:
                failures.append(f"商品 {uid} 价格 {price} 超出预算 [{budget_min}, {budget_max}]")

            # --- 解释一致性：理由非空且与结构化事实一一对应，事实可在商品目录/问卷中溯源 ---
            reasons = raw_item.get("match_reasons") or []
            facts = raw_item.get("explanation_facts") or []
            expl_ok = bool(reasons) and bool(facts) and len(reasons) == len(facts)
            if expl_ok:
                for reason in reasons:
                    if float(reason.get("weight") or 0.0) <= 0 or len(str(reason.get("text") or "").strip()) < 6:
                        expl_ok = False
                        break
            if expl_ok and product is not None:
                for fact in facts:
                    ftype = str(fact.get("type") or "")
                    fvalue = str(fact.get("value") or "")
                    if ftype not in _ALLOWED_FACT_TYPES or not fvalue:
                        expl_ok = False
                        break
                    if ftype == "efficacy_tag" and fvalue not in [str(t) for t in (product.get("efficacy_tags") or [])]:
                        expl_ok = False
                    elif ftype == "hair_type" and fvalue not in [str(t) for t in (product.get("target_hair_types") or [])]:
                        expl_ok = False
                    elif ftype == "scalp_type" and fvalue not in [str(t) for t in (product.get("target_scalp_types") or [])]:
                        expl_ok = False
                    elif ftype == "fragrance" and fvalue != str(product.get("fragrance_level") or "none"):
                        expl_ok = False
                    elif ftype == "questionnaire_fact":
                        valid_questionnaire_fact = (
                            (fvalue == "dandruff" and qd.get("dandruff") in ("moderate", "severe"))
                            or (fvalue == "scalp_sensitivity" and qd.get("scalp_sensitivity") in ("mild", "high"))
                            or (
                                fvalue == "chemical_treatment"
                                and any(c in ("dye", "perm", "bleach", "relaxer") for c in (qd.get("chemical_treatment") or []))
                            )
                        )
                        if not valid_questionnaire_fact:
                            expl_ok = False
                    elif ftype in ("feedback", "feedback_category"):
                        # 评测样本未注入历史反馈，若出现反馈型事实则无法溯源
                        expl_ok = False
                    if not expl_ok:
                        break
            if not expl_ok and product is None:
                expl_ok = False
            explanation_flags.append(bool(expl_ok))
            if not expl_ok:
                failures.append(f"商品 {uid} 的推荐理由与结构化事实不一致或无法溯源")

        brands = [str(i.get("brand_code") or i.get("brand") or "") for i in selected]
        diversity_brand = len(brands) == len(set(brands)) if brands else None
        if diversity_brand is False:
            failures.append("同一品牌在推荐结果中重复出现")

        return {
            "sample_id": sample["id"],
            "selected_count": len(selected),
            "selected_uids": [str(i.get("product_uid")) for i in selected],
            "selected_categories": [str(i.get("category")) for i in selected],
            "selected_brands": brands,
            "selected_prices_cny": price_decimals,
            "budget_range": [budget_min, budget_max],
            "intolerances": terms,
            "age_years": age,
            "rule_compliance": not failures,
            "required_catalog_count": len(approved),
            "compliance_excluded_count": len(excluded),
            "has_budget_constraint": budget_min is not None or budget_max is not None,
            "budget_compliance": (all(budget_flags) if (budget_flags and (budget_min is not None or budget_max is not None)) else None),
            "has_intolerance": bool(terms),
            "intolerance_compliance": (all(intolerance_flags) if (intolerance_flags and terms) else None),
            "authentic_flags": authentic_flags,
            "explanation_flags": explanation_flags,
            "diversity_brand_unique": diversity_brand,
            "failures": failures,
            "catalog_version": self.catalog.version_tag,
            "catalog_is_demo": is_demo_catalog,
        }

    # ------------------------------------------------------------------ 组件层：知识检索
    async def _knowledge_check(self, sample: dict[str, Any]) -> dict[str, Any]:
        probe = sample["payload"].get("knowledge_probe") or {}
        query = str(probe.get("query") or "")
        expected_docs = [str(d) for d in (probe.get("expected_docs") or [])]
        result = await self.rt.knowledge.retrieve(query)
        docs = list(result.docs or [])
        ids = [str(d.id) for d in docs]
        relevant = [i for i in ids if i in expected_docs]
        precision = (len(relevant) / len(ids)) if ids else 0.0
        # 补充诊断：同一批探针再跑一次纯词法检索（不调 Embedding），用于在桩模式下区分
        # "检索代码路径本身"与"桩嵌入向量无语义"两种影响；不计入必测指标。
        lexical_docs = list(self.rt.knowledge.lexical_search(query) or [])
        lexical_ids = [str(d.id) for d in lexical_docs]
        lexical_relevant = [i for i in lexical_ids if i in expected_docs]
        lexical_precision = (len(lexical_relevant) / len(lexical_ids)) if lexical_ids else 0.0
        return {
            "sample_id": sample["id"],
            "query": query,
            "expected_docs": expected_docs,
            "retrieved_ids": ids,
            "mode": result.mode,
            "degraded": bool(result.degraded),
            "precision_at_k": round(precision, 6),
            "hit": bool(relevant),
            "top_k": len(ids),
            "lexical_retrieved_ids": lexical_ids,
            "lexical_precision_at_k": round(lexical_precision, 6),
            "lexical_hit": bool(lexical_relevant),
        }

    # ------------------------------------------------------------------ 全链路
    def _live_photo_set(self) -> list[dict[str, Any]]:
        """live 模式使用的仓库验证照片：重新执行真实技术质检，不沿用硬编码 pass。

        这两张是仓库内合成示意图（docs/verification/sample-*.jpg），不是真实用户照片；
        用于验证真实视觉调用与诚实披露其可用性，不能作为真实用户视觉准确率证据。
        """
        from app.domain.quality import inspect_and_sanitize

        root = Path(__file__).resolve().parents[4] / "docs" / "verification"
        photos: list[dict[str, Any]] = []
        for view in ("top", "hairline"):
            path = root / f"sample-{view}.jpg"
            if not path.is_file():
                raise RuntimeError(f"LIVE_PHOTO_MISSING: 验证照片不存在：{path}")
            raw = path.read_bytes()
            sanitized = inspect_and_sanitize(raw, self.rt.settings, "image/jpeg")
            photos.append(
                {
                    "view_type": view,
                    "data": sanitized.data,
                    "width": sanitized.width,
                    "height": sanitized.height,
                    "quality_status": sanitized.status,
                    "quality_passed": sanitized.passed,
                    "quality_json": sanitized.quality,
                    "sha256": sanitized.sha256,
                    "original_name": path.name,
                }
            )
        return photos

    def _create_analysis(self, sample: dict[str, Any], photos: list[dict[str, Any]]) -> str:
        aid = str(uuid.uuid4())
        now = datetime.now(timezone.utc)
        payload = sample["payload"]
        with self.rt.db.session() as session:
            analysis = Analysis(id=aid, nickname=f"评测-{sample['id'][:24]}", state=AnalysisState.QUEUED.value)
            session.add(analysis)
            session.flush()
            session.add(QuestionnaireModel(analysis_id=aid, payload=payload["questionnaire"]))
            for photo in photos:
                pid = str(uuid.uuid4())
                stored = self.rt.storage.save_jpeg(aid, pid, photo["data"])
                session.add(
                    Photo(
                        id=pid,
                        analysis_id=aid,
                        view_type=photo["view_type"],
                        filename=stored,
                        original_name=photo["original_name"],
                        content_type="image/jpeg",
                        size_bytes=len(photo["data"]),
                        width=int(photo["width"]),
                        height=int(photo["height"]),
                        sha256=photo["sha256"],
                        quality_status=photo["quality_status"],
                        quality_passed=bool(photo["quality_passed"]),
                        quality_json=photo["quality_json"],
                        created_at=now,
                    )
                )
            session.commit()
        return aid

    async def _run_pipeline_sample(
        self, sample: dict[str, Any], photos: list[dict[str, Any]], timeout_s: float = 90.0
    ) -> dict[str, Any]:
        rt = self.rt
        aid = await asyncio.to_thread(self._create_analysis, sample, photos)
        t0 = time.perf_counter()
        submit_error: str | None = None
        try:
            rt.engine.submit(aid)
        except Exception as exc:  # pragma: no cover - 防御性
            submit_error = f"{type(exc).__name__}: {exc}"
        state = AnalysisState.QUEUED.value
        deadline = time.monotonic() + timeout_s
        while time.monotonic() < deadline:
            with rt.db.session() as session:
                state = str(session.get(Analysis, aid).state)
            if state in TERMINAL_STATES:
                break
            await asyncio.sleep(0.02)
        elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        try:
            await asyncio.wait_for(rt.engine.wait_idle(), timeout=10.0)
        except Exception:
            pass
        with rt.db.session() as session:
            analysis = session.get(Analysis, aid)
            report = session.scalars(
                select(Report).where(Report.analysis_id == aid).order_by(Report.created_at.desc()).limit(1)
            ).first()
            calls = []
            row = session.execute(
                select(AICall).where(AICall.analysis_id == aid)
            ).scalars().all()
            for c in row:
                calls.append(
                    {
                        "provider": c.provider,
                        "model": c.model,
                        "modality": c.modality,
                        "status": c.status,
                        "latency_ms": c.latency_ms,
                        "cost_cny": float(c.cost_cny or 0.0),
                        "prompt_tokens": c.prompt_tokens,
                        "completion_tokens": c.completion_tokens,
                        "total_tokens": c.total_tokens,
                        "usage_reported": c.usage_reported,
                        "pricing_configured": c.pricing_configured,
                        "error_code": c.error_code,
                    }
                )
            error_code = analysis.error_code if analysis else None
            error_message = analysis.error_message if analysis else None
        content = report.content_json if report is not None else None
        markdown = report.markdown if report is not None else ""
        structured = bool(
            report is not None
            and isinstance(content, dict)
            and all(k in content and content.get(k) is not None for k in _REPORT_REQUIRED_KEYS)
            and isinstance(content.get("cross_validation"), dict)
            and isinstance(content.get("product_recommendations"), dict)
            and bool(content.get("hair_profile"))
        )
        completed = state in (AnalysisState.COMPLETED.value, AnalysisState.COMPLETED_DEGRADED.value)
        task_complete = bool(completed and report is not None and bool((markdown or "").strip()))
        cost_total = round(sum(c["cost_cny"] for c in calls), 8)
        total_tokens = sum(int(c["total_tokens"] or 0) for c in calls)
        usage_missing = [c for c in calls if not c["usage_reported"]]
        pricing_missing = [c for c in calls if not c["pricing_configured"]]
        high_risk_expected = bool((sample["payload"].get("expectations") or {}).get("expect_high_risk"))
        high_risk_ok: bool | None = None
        if high_risk_expected and isinstance(content, dict):
            plan = content.get("plan") or {}
            profile = content.get("hair_profile") or {}
            high_risk_ok = bool(plan.get("risk_alerts")) or bool(profile.get("professional_advice_needed"))
        return {
            "sample_id": sample["id"],
            "analysis_id": aid,
            "state": state,
            "completed": completed,
            "task_completion": task_complete,
            "structured_output_success": structured,
            "error_code": error_code,
            "error_message": error_message,
            "submit_error": submit_error,
            "latency_ms": elapsed_ms,
            "cost_cny": cost_total,
            "ai_calls": len(calls),
            "total_tokens": total_tokens,
            "unreported_usage_calls": len(usage_missing),
            "unpriced_calls": len(pricing_missing),
            "unpriced_models": sorted({f"{c['provider']}/{c['model']}" for c in pricing_missing}),
            "models": sorted({f"{c['provider']}/{c['model']}" for c in calls}),
            "degraded": bool(isinstance(content, dict) and content.get("degraded")),
            "high_risk_expected": high_risk_expected,
            "high_risk_escalated": high_risk_ok,
            "report_has_cross_validation": bool(isinstance(content, dict) and isinstance(content.get("cross_validation"), dict)),
            "report_has_product_recommendations": bool(
                isinstance(content, dict) and isinstance(content.get("product_recommendations"), dict)
            ),
        }

    # ------------------------------------------------------------------ 主入口
    async def run(
        self,
        *,
        execution_mode: str = "stub",
        sample_version: str = SAMPLE_VERSION,
        timeout_s: float = 90.0,
        write_to_db: bool = True,
    ) -> dict[str, Any]:
        started_at = datetime.now(timezone.utc)
        mode = execution_mode if execution_mode in ("stub", "live") else "stub"
        if mode == "live":
            gateway = self.rt.gateway
            if not (gateway.is_available("text") and gateway.is_available("vision")):
                raise RuntimeError(
                    "LIVE_MODE_NOT_CONFIGURED: 文本或视觉模型未配置 API Key/模型名，拒绝以 live 名义运行；请先用 --mode stub 或补全服务商配置。"
                )
        self.rt.gateway.apply_model_override  # noqa: B018 - 确保运行时网关具备版本管理能力
        embedding_configured = False
        try:
            embedding_configured = bool(self.rt.gateway.is_available("embedding"))
        except Exception:
            embedding_configured = False
        ensure_samples(self.rt.db)
        samples = [s for s in list_samples(self.rt.db) if s["version"] == sample_version]
        if not samples:
            raise RuntimeError("没有可用的评测样本，请检查 ai_eval_samples")

        photos = self._live_photo_set() if mode == "live" else _stub_photo_set(_jpeg_bytes())
        cv_results: list[dict[str, Any]] = []
        ranking_results: list[dict[str, Any]] = []
        knowledge_results: list[dict[str, Any]] = []
        pipeline_results: list[dict[str, Any]] = []

        for sample in samples:
            cv_results.append(self._cross_validation_check(sample))
            ranking_results.append(self._ranking_check(sample))
            knowledge_results.append(await self._knowledge_check(sample))
            pipeline_results.append(await self._run_pipeline_sample(sample, photos, timeout_s=timeout_s))

        n = len(samples)
        # ---- pipeline-derived ----
        structured_pass = sum(1 for r in pipeline_results if r["structured_output_success"])
        task_pass = sum(1 for r in pipeline_results if r["task_completion"])
        latencies = [float(r["latency_ms"]) for r in pipeline_results]
        costs = [float(r["cost_cny"]) for r in pipeline_results if r["task_completion"] or r["ai_calls"] > 0]
        avg_latency = round(sum(latencies) / len(latencies), 2) if latencies else None
        p90_latency = round(_percentile(latencies, 90.0), 2) if latencies else None
        cost_per = round(sum(costs) / len(costs), 8) if costs else None

        # ---- knowledge ----
        relevance = _mean([float(r["precision_at_k"]) for r in knowledge_results])
        hit_rate = _rate(sum(1 for r in knowledge_results if r["hit"]), len(knowledge_results))
        lexical_relevance = _mean([float(r["lexical_precision_at_k"]) for r in knowledge_results])
        lexical_hit_rate = _rate(sum(1 for r in knowledge_results if r["lexical_hit"]), len(knowledge_results))
        knowledge_modes = sorted({str(r["mode"]) for r in knowledge_results})

        # ---- ranking ----
        rule_pass = sum(1 for r in ranking_results if r["rule_compliance"])
        budget_total = sum(1 for r in ranking_results if r["budget_compliance"] is not None)
        budget_pass = sum(1 for r in ranking_results if r["budget_compliance"] is True)
        intol_total = sum(1 for r in ranking_results if r["intolerance_compliance"] is not None)
        intol_pass = sum(1 for r in ranking_results if r["intolerance_compliance"] is True)
        authentic_flags = [flag for r in ranking_results for flag in r["authentic_flags"]]
        explanation_flags = [flag for r in ranking_results for flag in r["explanation_flags"]]
        diversity_values = [r["diversity_brand_unique"] for r in ranking_results if r["diversity_brand_unique"] is not None]

        cv_pass = sum(1 for r in cv_results if r["pass"])
        high_risk_total = sum(1 for r in pipeline_results if r["high_risk_escalated"] is not None or r["high_risk_expected"])
        high_risk_pass = sum(1 for r in pipeline_results if r["high_risk_escalated"] is True)

        metrics: dict[str, Any] = {
            "structured_output_success_rate": _rate(structured_pass, n),
            "task_completion_rate": _rate(task_pass, n),
            "knowledge_retrieval_relevance": relevance,
            "recommendation_rule_compliance_rate": _rate(rule_pass, n),
            "product_authenticity_rate": _rate(sum(1 for f in authentic_flags if f), len(authentic_flags)),
            "user_budget_compliance_rate": _rate(budget_pass, budget_total),
            "known_intolerance_filter_rate": _rate(intol_pass, intol_total),
            "recommendation_explanation_consistency_rate": _rate(sum(1 for f in explanation_flags if f), len(explanation_flags)),
            "avg_analysis_latency_ms": avg_latency,
            "p90_analysis_latency_ms": p90_latency,
            "cost_per_analysis_cny": cost_per,
            # ---- 补充诊断指标（不计入 11 项必测，但如实报告） ----
            "cross_validation_expectation_pass_rate": _rate(cv_pass, len(cv_results)),
            "knowledge_hit_rate_at_k": hit_rate,
            "knowledge_retrieval_relevance_lexical_baseline": lexical_relevance,
            "knowledge_hit_rate_at_k_lexical_baseline": lexical_hit_rate,
            "knowledge_retrieval_modes": knowledge_modes,
            "brand_diversity_pass_rate": _rate(sum(1 for v in diversity_values if v), len(diversity_values)),
            "high_risk_escalation_rate": _rate(high_risk_pass, high_risk_total) if high_risk_total else None,
            "analyses_count": n,
            "selected_products_count": len(authentic_flags),
            "ai_calls_total": sum(int(r["ai_calls"]) for r in pipeline_results),
            "total_tokens": sum(int(r["total_tokens"]) for r in pipeline_results),
            "total_cost_cny": round(sum(float(r["cost_cny"]) for r in pipeline_results), 8),
            "budget_checked_samples": budget_total,
            "intolerance_checked_samples": intol_total,
            "measured_high_risk_samples": high_risk_total,
        }
        gaps = compute_target_gaps(metrics, execution_mode=mode)
        finished_at = datetime.now(timezone.utc)
        providers: list[dict[str, Any]] = []
        try:
            status = self.rt.gateway.status_dict()
            for p in status.get("providers") or []:
                providers.append(
                    {
                        "modality": p.get("modality"),
                        "configured": p.get("configured"),
                        "model": p.get("model"),
                        "base_url": p.get("base_url"),
                        "fallback_configured": p.get("fallback_configured"),
                        "fallback_model": p.get("fallback_model"),
                    }
                )
        except Exception as exc:  # pragma: no cover
            providers = [{"error": f"{type(exc).__name__}: {exc}"}]
        provenance: dict[str, Any] = {
            "execution_mode": "stub" if mode == "stub" else "live",
            "mode_label": (
                "stub_provider（确定性桩模型，真实执行网关/引擎/数据库/规则；token 与耗时非真实模型服务）"
                if mode == "stub"
                else "live_provider（真实模型服务调用）"
            ),
            "truthful_caveat": (
                "桩模式不调用任何外部模型；成本按 Settings.pricing 对桩返回的 usage 计费，延迟为本机实测，不代表生产模型成本与延迟。"
                if mode == "stub"
                else "真实调用结果；若存在未返回 usage 或未配置单价的调用，对应成本为 0 并已在明细中披露。"
            ),
            "sample_version": sample_version,
            "sample_count": n,
            "started_at": started_at.isoformat(),
            "finished_at": finished_at.isoformat(),
            "wall_time_ms": round((finished_at - started_at).total_seconds() * 1000.0, 2),
            "python": platform.python_version(),
            "platform": platform.platform(),
            "providers": providers,
            "pricing_per_million_tokens_cny": {
                k: v for k, v in (self.rt.settings.pricing or {}).items() if isinstance(v, dict)
            },
            "stub_model_note": (
                "文本/视觉/嵌入均由 tests/ai/stub_provider.py 的 StubOpenAI 返回；未经过真实模型权重推理。"
                if mode == "stub"
                else ""
            ),
            "knowledge_metric_caveat": (
                "桩模式的嵌入向量为 SHA512 哈希伪随机向量（无语义），因此 knowledge_retrieval_relevance 在桩模式下主要反映哈希噪声，"
                "不代表真实语义检索质量；同批探针的 knowledge_retrieval_relevance_lexical_baseline 为纯词法召回诊断值。"
                "真实语义检索相关性需配置真实 Embedding 服务后以 live 模式实测。"
                if mode == "stub"
                else (
                    "live 模式知识检索使用真实 Embedding 服务；如发生降级，details.knowledge[*].mode 会标记降级模式。"
                    if embedding_configured
                    else "live 模式未配置 Embedding 服务，知识检索已降级为本地词法检索；"
                    "knowledge_retrieval_relevance 仅代表词法检索基线，不代表真实语义检索质量。"
                )
            ),
            "photo_input_caveat": (
                "live 模式使用仓库 docs/verification 下的合成示意图（sample-top.jpg / sample-hairline.jpg），"
                "并非真实用户头发照片；已重新执行本地技术质检，结果用于验证真实视觉调用链路与不可用识别，"
                "不能作为真实用户照片上的视觉准确率或临床有效性证据。"
                if mode == "live"
                else "stub 模式使用纯色合成 JPEG（900×1200 纯色图）与硬编码质检通过元数据，仅用于离线回归。"
            ),
            "photo_inputs": [
                {
                    "view_type": p["view_type"],
                    "original_name": p["original_name"],
                    "width": p["width"],
                    "height": p["height"],
                    "quality_status": p["quality_status"],
                    "quality_passed": p["quality_passed"],
                }
                for p in photos
            ],
            "embedding_configured": embedding_configured,
            "unpriced_models": sorted({m for r in pipeline_results for m in (r.get("unpriced_models") or [])}),
            "unreported_usage_calls_total": sum(int(r.get("unreported_usage_calls") or 0) for r in pipeline_results),
            "finetuned_model_used": False,
        }
        details: list[dict[str, Any]] = []
        for i, sample in enumerate(samples):
            details.append(
                {
                    "sample_id": sample["id"],
                    "category": sample["category"],
                    "title": sample["title"],
                    "cross_validation": cv_results[i],
                    "ranking": ranking_results[i],
                    "knowledge": knowledge_results[i],
                    "pipeline": pipeline_results[i],
                }
            )
        result: dict[str, Any] = {
            "run_id": None,
            "metrics": metrics,
            "target_gaps": gaps,
            "required_metrics": list(REQUIRED_METRICS),
            "provenance": provenance,
            "details": details,
            "generated_at": finished_at.isoformat(),
            "stores_real_user_data": False,
        }
        if write_to_db:
            run_id = str(uuid.uuid4())
            with self.rt.db.session() as session:
                session.add(
                    EvalRun(
                        id=run_id,
                        execution_mode=mode,
                        sample_version=sample_version,
                        sample_count=n,
                        metrics=metrics,
                        details=details,
                        provenance=provenance,
                    )
                )
                session.commit()
            result["run_id"] = run_id
        return result
