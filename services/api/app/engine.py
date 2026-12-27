"""多智能体任务调度与执行引擎。

真实调度机制：数据库持久化状态机 + 进程内 asyncio 任务 + Redis 运行锁；
每个阶段必须先完成显式状态迁移，然后才调用对应智能体；每个智能体真实调用统一 AI Gateway。
"""
from __future__ import annotations

import asyncio
import logging
import time
import uuid
from datetime import timedelta
from typing import TYPE_CHECKING, Any

from sqlalchemy import select
from sqlalchemy.orm import selectinload

from .ai.contracts import (
    ContentInput,
    HairProfileInput,
    OrchestratorInput,
    PhotoEvidence,
    PreferenceSummary,
    RecommendationInput,
    VisionInput,
    VisionPhotoInput,
)
from .ai.errors import AIError
from .ai.gateway import CallContext, CompletionMeta
from .ai.cross_validation import cross_validate
from .domain.schemas import Questionnaire
from .domain.state_machine import AnalysisState, StateEvent, is_active
from .models import Analysis, utcnow
from .products.catalog import load_catalog
from .products.ranker import recommend_products
from .services.reports import create_report

if TYPE_CHECKING:  # pragma: no cover
    from .runtime import Runtime

logger = logging.getLogger("hairbee.engine")

# 第十一阶段：运行锁 TTL 缩短为 180s，由心跳每 30s 续期；worker 崩溃后锁最多 180s 自动释放。
ANALYSIS_LOCK_TTL_SECONDS = 180
ANALYSIS_LOCK_RENEW_INTERVAL_SECONDS = 30
ACTIVE_EXECUTION_STATES = (
    "queued",
    "planning",
    "vision_analysis",
    "profile_building",
    "recommending",
    "content_generating",
)


def friendly_ai_error(exc: AIError) -> str:
    if exc.code == "MODEL_NOT_CONFIGURED":
        return f"{exc.message}；本次未生成任何替代或伪造结果。"
    if exc.code == "AI_TIMEOUT":
        return "模型服务响应超时，重试后仍未恢复，请稍后重试。"
    if exc.code == "AI_AUTH_FAILED":
        return "模型服务鉴权失败，请检查 API Key 与模型权限后重试。"
    if exc.code == "AI_INVALID_OUTPUT":
        return f"模型输出未通过结构化校验（重试后仍失败）：{exc.message[:200]}"
    if exc.code == "AI_RATE_LIMITED":
        return "模型服务触发限流，重试后仍失败，请稍后重试。"
    return f"模型服务调用失败（{exc.code}）：{exc.message[:200]}"


def trace_entry(agent: str, meta: CompletionMeta, status: str = "success") -> dict[str, Any]:
    return {
        "agent": agent,
        "status": status,
        "provider": meta.provider,
        "model": meta.model,
        "latency_ms": meta.latency_ms,
        "prompt_tokens": meta.prompt_tokens,
        "completion_tokens": meta.completion_tokens,
        "total_tokens": meta.total_tokens,
        "cost_cny": meta.cost_cny,
        "pricing_configured": meta.pricing_configured,
        "repairs": meta.repairs,
        "fallback": meta.is_fallback,
    }


class AnalysisEngine:
    def __init__(self, rt: "Runtime"):
        self.rt = rt
        self._slots = asyncio.Semaphore(1)
        self._tasks: dict[str, asyncio.Task] = {}

    # ------------------------------------------------------------------ scheduling
    def submit(self, analysis_id: str) -> bool:
        """要求当前线程存在运行中的事件循环；同一任务在进程内只允许一个 worker。"""
        current = self._tasks.get(analysis_id)
        if current is not None and not current.done():
            return False
        loop = asyncio.get_running_loop()
        # 第十一阶段：在调度入口就同步获取带 token 的运行锁，确保任意已提交任务都持有存活标记，
        # 其他实例的启动恢复据此跳过"正在运行"的任务；拿不到锁说明已有 worker 在执行。
        token = uuid.uuid4().hex
        lock_name = f"lock:analysis:{analysis_id}"
        if not self.rt.cache.acquire_lock(lock_name, token, ttl_seconds=ANALYSIS_LOCK_TTL_SECONDS):
            logger.warning("分析运行锁由其他 worker 持有，跳过本实例调度：%s", analysis_id)
            return False
        task = loop.create_task(
            self._run_guarded(analysis_id, token=token, lock_name=lock_name),
            name=f"hairbee-analysis-{analysis_id}",
        )
        self._tasks[analysis_id] = task
        task.add_done_callback(lambda t, aid=analysis_id: self._on_done(aid, t))
        return True

    def _on_done(self, analysis_id: str, task: asyncio.Task) -> None:
        if self._tasks.get(analysis_id) is task:
            self._tasks.pop(analysis_id, None)
        if task.cancelled():
            logger.warning("分析任务被取消：%s", analysis_id)
            return
        exc = task.exception()
        if exc is not None:  # pragma: no cover - 已被 _run_guarded 捕获并落库
            logger.error("分析任务未捕获异常 %s: %s", analysis_id, exc, exc_info=exc)

    def active_count(self) -> int:
        return sum(1 for t in self._tasks.values() if not t.done())

    async def wait_idle(self, timeout: float = 60.0) -> None:
        """测试/脚本辅助：等待当前全部任务结束。"""
        pending = [t for t in self._tasks.values() if not t.done()]
        if pending:
            await asyncio.wait(pending, timeout=timeout)

    async def shutdown(self) -> None:
        pending = [t for t in self._tasks.values() if not t.done()]
        for task in pending:
            task.cancel()
        if pending:
            await asyncio.gather(*pending, return_exceptions=True)

    async def _heartbeat(self, lock_name: str, token: str) -> None:
        """长耗时流水线期间为运行锁续期，避免锁过期后被重复调度。"""
        while True:
            await asyncio.sleep(ANALYSIS_LOCK_RENEW_INTERVAL_SECONDS)
            if not self.rt.cache.renew_lock(lock_name, token, ttl_seconds=ANALYSIS_LOCK_TTL_SECONDS):
                logger.warning("分析运行锁续期失败（锁已过期或 Redis 不可用）：%s", lock_name)
                return

    async def _run_guarded(self, analysis_id: str, token: str | None = None, lock_name: str | None = None) -> None:
        if token is None or lock_name is None:
            token = uuid.uuid4().hex
            lock_name = f"lock:analysis:{analysis_id}"
            if not self.rt.cache.acquire_lock(lock_name, token, ttl_seconds=ANALYSIS_LOCK_TTL_SECONDS):
                logger.warning("未获取到分析运行锁，跳过重复调度：%s", analysis_id)
                return
        heartbeat = asyncio.create_task(
            self._heartbeat(lock_name, token), name=f"hairbee-analysis-heartbeat-{analysis_id}"
        )
        try:
            async with self._slots:
                await self._run_pipeline(analysis_id)
        except asyncio.CancelledError:
            raise
        except Exception as exc:  # 兜底：内部异常也必须让任务落到 failed 而不是永远挂起
            logger.exception("分析调度出现未处理异常：%s", analysis_id)
            self._safe_fail(analysis_id, "PIPELINE_INTERNAL_ERROR", "分析调度内部错误，请重试。")
        finally:
            heartbeat.cancel()
            try:
                await heartbeat
            except asyncio.CancelledError:
                pass
            self.rt.cache.release_lock(lock_name, token)

    # ------------------------------------------------------------------ helpers
    def _safe_fail(self, analysis_id: str, code: str, message: str, current_state: str | None = None) -> None:
        try:
            with self.rt.db.session() as session:
                analysis = session.get(Analysis, analysis_id)
                state = current_state or (analysis.state if analysis else None)
            if state and (state == AnalysisState.QUEUED or is_active(state)):
                self.rt.store.transition(
                    analysis_id,
                    StateEvent.FAIL,
                    AnalysisState.FAILED,
                    detail=message,
                    error_code=code,
                    error_message=message,
                    completed=True,
                )
        except Exception:  # pragma: no cover
            logger.exception("写入失败状态时出错：%s", analysis_id)

    def _transition(self, analysis_id: str, event: str, target: str, detail: str) -> str:
        return self.rt.store.transition(analysis_id, event, target, detail=detail)

    def _load_inputs(self, analysis_id: str):
        with self.rt.db.session() as session:
            analysis = session.scalars(
                select(Analysis)
                .where(Analysis.id == analysis_id)
                .options(
                    selectinload(Analysis.photos),
                    selectinload(Analysis.questionnaire),
                    selectinload(Analysis.report),
                )
            ).first()
            if analysis is None:
                raise RuntimeError("分析任务不存在")
            if analysis.state != AnalysisState.QUEUED:
                logger.info("任务 %s 当前状态为 %s，跳过执行", analysis_id, analysis.state)
                return None
            if analysis.questionnaire is None:
                raise ValueError("缺少问卷数据")
            questionnaire = Questionnaire.model_validate(analysis.questionnaire.payload)
            photos = sorted(
                [p for p in analysis.photos if p.quality_passed], key=lambda p: p.created_at
            )
            if not photos and (analysis.photos or self.rt.settings.min_photos or self.rt.settings.required_views):
                raise ValueError("没有通过质检的照片")
            photo_records = [
                {
                    "id": p.id,
                    "view_type": p.view_type,
                    "width": p.width,
                    "height": p.height,
                    "quality_status": p.quality_status,
                    "quality_json": p.quality_json or {},
                    "filename": p.filename,
                }
                for p in photos
            ]
            return questionnaire, photo_records

    async def _run_pipeline(self, analysis_id: str) -> None:
        rt = self.rt
        try:
            loaded = self._load_inputs(analysis_id)
        except Exception as exc:
            self._safe_fail(analysis_id, "INVALID_INPUT", f"输入资料不完整：{exc}", AnalysisState.QUEUED)
            return
        if loaded is None:
            return
        questionnaire, photo_records = loaded
        current_state = AnalysisState.QUEUED
        trace: list[dict[str, Any]] = []
        degradation_notes: list[str] = []
        cross_validation: dict[str, Any] | None = None
        product_recommendations: dict[str, Any] | None = None

        try:
            # ---------------- 1. OrchestratorAgent ----------------
            self._transition(
                analysis_id, StateEvent.STAGE_PLAN, AnalysisState.PLANNING, "OrchestratorAgent 开始制定分析计划"
            )
            current_state = AnalysisState.PLANNING
            photo_evidence = [
                PhotoEvidence(
                    photo_id=p["id"],
                    view_type=p["view_type"],
                    width=p["width"],
                    height=p["height"],
                    local_quality_status=p["quality_status"],
                    local_quality_issues=[
                        str(issue.get("code", "issue"))
                        for issue in (p["quality_json"].get("issues") or [])
                        if isinstance(issue, dict)
                    ],
                )
                for p in photo_records
            ]
            orch_input = OrchestratorInput(questionnaire=questionnaire, photos=photo_evidence)
            plan_out, plan_meta = await rt.orchestrator.run(analysis_id, orch_input)
            trace.append(trace_entry("OrchestratorAgent", plan_meta))
            plan = plan_out.model_dump(mode="json")

            # ---------------- 2. VisionAgent ----------------
            vision_out = None
            vision = {}
            if photo_records:
                self._transition(
                    analysis_id,
                    StateEvent.STAGE_VISION,
                    AnalysisState.VISION_ANALYSIS,
                    "OrchestratorAgent 完成，VisionAgent 开始观察照片",
                )
                current_state = AnalysisState.VISION_ANALYSIS
                image_urls = {p["id"]: rt.storage.data_url(p["filename"]) for p in photo_records}
                vision_guidance = next(s for s in plan_out.stage_guidance if s.key == "vision")
                vision_input = VisionInput(
                    plan_focus=[plan_out.case_summary, *vision_guidance.focus],
                    photos=[
                        VisionPhotoInput(
                            photo_id=p["id"],
                            view_type=p["view_type"],
                            width=p["width"],
                            height=p["height"],
                            local_quality_status=p["quality_status"],
                            local_quality_issues=[
                                str(issue.get("message", issue.get("code", "issue")))
                                for issue in (p["quality_json"].get("issues") or [])
                                if isinstance(issue, dict)
                            ],
                        )
                        for p in photo_records
                    ],
                )
                vision_out, vision_meta = await rt.vision.run(analysis_id, vision_input, image_urls)
                trace.append(trace_entry("VisionAgent", vision_meta))
                vision = vision_out.model_dump(mode="json")

                # 双模态交叉验证：确定性规则比较问卷自述与照片可见表现，不调用模型
                cross_validation = cross_validate(questionnaire, vision_out)

            # ---------------- 3. HairProfileAgent ----------------
            self._transition(
                analysis_id,
                StateEvent.STAGE_PROFILE if vision else StateEvent.SKIP_VISION,
                AnalysisState.PROFILE_BUILDING,
                "VisionAgent 完成，HairProfileAgent 开始生成发质档案" if vision else "仅根据问卷生成档案，未进行照片分析",
            )
            current_state = AnalysisState.PROFILE_BUILDING
            profile_input = HairProfileInput(questionnaire=questionnaire, plan=plan_out, vision=vision_out)
            profile_out, profile_meta = await rt.hair_profile.run(analysis_id, profile_input)
            # 强制置信度上限：存在矛盾 / 证据不足时，任何下游结论不得超过交叉验证给出的上限
            cap = (cross_validation or {}).get("confidence_cap")
            updates: dict[str, Any] = {}
            if isinstance(cap, (int, float)) and profile_out.confidence > cap:
                updates["confidence"] = float(cap)
            if (cross_validation or {}).get("requires_follow_up") and len(profile_out.information_gaps) < 4:
                labels = "、".join(c["label"] for c in (cross_validation or {}).get("conflicts") or []) or "照片可见信息不足"
                updates["information_gaps"] = [
                    *profile_out.information_gaps,
                    f"问卷与照片存在需要补充确认的信息（{labels}），请回答补充问题或重新拍摄清晰照片。",
                ]
            if updates:
                profile_out = profile_out.model_copy(update=updates)
            trace.append(trace_entry("HairProfileAgent", profile_meta))
            profile = profile_out.model_dump(mode="json")

            # ---------------- 4. RecommendationAgent ----------------
            self._transition(
                analysis_id,
                StateEvent.STAGE_RECOMMEND,
                AnalysisState.RECOMMENDING,
                "HairProfileAgent 完成，RecommendationAgent 开始检索并生成护理建议",
            )
            current_state = AnalysisState.RECOMMENDING
            query = " ".join(
                [
                    profile["summary"],
                    " ".join(profile["key_findings"]),
                    "护理目标：" + "、".join(questionnaire.care_goals),
                    f"头皮类型 {profile['scalp_type']}，头屑 {profile['dandruff_level']}，掉发风险 {profile['hair_loss_risk']}",
                ]
            )
            # 生产库不允许访问演示商品和全站用户反馈。检索随父任务一起取消。
            retrieval = await rt.knowledge.retrieve(
                query, CallContext(analysis_id=analysis_id, agent="RecommendationAgent", step="recommending")
            )
            if rt.settings.app_env.lower() in {"prod", "production"}:
                product_recommendations = {
                    "selected": [], "notices": ["报告未绑定已审核商品，请另行查询正式商品库。"]
                }
            else:
                try:
                    product_recommendations = await asyncio.to_thread(
                        recommend_products,
                        questionnaire=questionnaire.model_dump(mode="json"),
                        profile=profile, feedback_history=[], limit=3, catalog=load_catalog(),
                    )
                except Exception as exc:
                    logger.warning("商品候选过滤失败：%s", type(exc).__name__)
                    product_recommendations = {"selected": [], "notices": ["商品服务不可用"]}
            if retrieval.degraded:
                rt.store.add_degraded_service(analysis_id, "embedding")
                degradation_notes.append(
                    "Embedding 向量服务不可用，知识检索已降级为本地关键词检索（未伪造语义向量结果）："
                    + (retrieval.fallback_reason or "UNKNOWN")
                )
            preference = PreferenceSummary(
                care_goals=questionnaire.care_goals,
                routine_preference=questionnaire.routine_preference,
                fragrance_preference=questionnaire.fragrance_preference,
                special_conditions=questionnaire.special_conditions,
            )
            vision_summary = {
                "overall_usable": vision["overall_usable"],
                "scalp_visibility": vision["scalp_visibility"],
                "hair_density_appearance": vision["hair_density_appearance"],
                "hairline_appearance": vision["hairline_appearance"],
                "scalp_notes": vision["scalp_notes"],
                "hair_shaft_notes": vision["hair_shaft_notes"],
                "limitations": vision["limitations"],
            } if vision else {"available": False}
            rec_input = RecommendationInput(
                profile=profile_out,
                plan=plan_out,
                preferences=preference,
                knowledge_context=retrieval.prompt_payload(),
                vision_summary=vision_summary,
            )
            rec_out, rec_meta = await rt.recommendation.run(analysis_id, rec_input)
            trace.append(trace_entry("RecommendationAgent", rec_meta))
            recommendations = rec_out.model_dump(mode="json")

            # ---------------- 5. ContentAgent ----------------
            self._transition(
                analysis_id,
                StateEvent.STAGE_CONTENT,
                AnalysisState.CONTENT_GENERATING,
                "RecommendationAgent 完成，ContentAgent 开始撰写 7 日养护内容",
            )
            current_state = AnalysisState.CONTENT_GENERATING
            content_out = None
            content: dict[str, Any] | None = None
            content_input = ContentInput(
                profile=profile_out,
                recommendations=rec_out,
                plan=plan_out,
                care_goals=questionnaire.care_goals,
                routine_preference=questionnaire.routine_preference,
            )
            content_started = time.perf_counter()
            try:
                content_out, content_meta = await rt.content.run(analysis_id, content_input)
                trace.append(trace_entry("ContentAgent", content_meta))
                content = content_out.model_dump(mode="json")
            except AIError as exc:
                # 非核心内容生成失败：核心档案与建议保留，报告明确标记降级
                note = f"ContentAgent 未能完成 7 日养护内容生成（{exc.code}）：{exc.message[:200]}"
                degradation_notes.append(note + "；核心发质档案与护理建议已保留，未伪造内容。")
                trace.append(
                    {
                        "agent": "ContentAgent",
                        "status": "degraded",
                        "provider": exc.provider,
                        "model": exc.model,
                        "latency_ms": int((time.perf_counter() - content_started) * 1000),
                        "prompt_tokens": None,
                        "completion_tokens": None,
                        "total_tokens": None,
                        "cost_cny": 0.0,
                        "pricing_configured": False,
                        "repairs": 0,
                        "fallback": False,
                        "error_code": exc.code,
                        "error_message": exc.message[:300],
                    }
                )
                logger.warning("ContentAgent 降级：%s (%s)", analysis_id, exc.code)

            # ---------------- 6. 保存报告 & 完成 ----------------
            if not vision:
                from .ai.production_policy import validate_claims
                from .ai.errors import AIInvalidOutputError
                try:
                    validate_claims([plan, profile, recommendations, content], text_only=True)
                except ValueError as exc:
                    raise AIInvalidOutputError(str(exc)) from exc
            report_id = create_report(
                rt.db,
                analysis_id=analysis_id,
                plan=plan,
                vision=vision,
                profile=profile,
                recommendations=recommendations,
                retrieval={
                    "mode": retrieval.mode,
                    "degraded": retrieval.degraded,
                    "fallback_reason": retrieval.fallback_reason,
                    "sources": retrieval.public_sources(),
                    "meta": retrieval.meta,
                },
                content=content,
                degradation_notes=degradation_notes,
                agent_trace=trace,
                cross_validation=cross_validation,
                product_recommendations=product_recommendations,
            )
            final_state = AnalysisState.COMPLETED_DEGRADED if degradation_notes else AnalysisState.COMPLETED
            detail = (
                "分析完成并保存报告（降级：" + "；".join(degradation_notes)[:300] + "）"
                if degradation_notes
                else "全流程分析完成，报告已保存"
            )
            self.rt.store.transition(
                analysis_id,
                StateEvent.STAGE_COMPLETE,
                final_state,
                detail=f"{detail}；report_id={report_id}",
                error_code=None,
                error_message=None,
                completed=True,
            )
        except AIError as exc:
            message = friendly_ai_error(exc)
            logger.warning("分析 %s 在 %s 阶段失败：%s %s", analysis_id, current_state, exc.code, exc.message)
            self._safe_fail(analysis_id, exc.code, message, current_state)
        except Exception as exc:
            logger.exception("分析 %s 在 %s 阶段发生内部错误", analysis_id, current_state)
            self._safe_fail(
                analysis_id,
                "PIPELINE_INTERNAL_ERROR",
                f"分析流程内部错误（{exc.__class__.__name__}），请重试。",
                current_state,
            )

    # ------------------------------------------------------------------ recovery
    def recover_interrupted(self) -> int:
        """服务重启时，把已无 worker 持有的中断任务标记为失败并允许用户重试，避免虚假进度。

        第十一阶段：多 worker 安全——
        - 通过 ``lock:startup-recovery`` 选举单一恢复者（重启风暴时只有一个实例执行回收）；
        - 仍被任意 worker 持有运行锁（``lock:analysis:{id}``，带心跳续期）的任务跳过，避免误杀；
        - 无锁的 queued/planning/... 行（原 worker 已崩溃或单进程重启）仍立即标记失败。
        """
        recovery_token = uuid.uuid4().hex
        if not self.rt.cache.acquire_lock("lock:startup-recovery", recovery_token, ttl_seconds=60):
            logger.info("其他实例正在执行启动恢复，本实例跳过")
            return 0
        try:
            with self.rt.db.session() as session:
                ids = list(
                    session.scalars(select(Analysis.id).where(Analysis.state.in_(ACTIVE_EXECUTION_STATES))).all()
                )
            recovered = 0
            for analysis_id in ids:
                lock_name = f"lock:analysis:{analysis_id}"
                if self.rt.cache.is_locked(lock_name):
                    logger.info("任务正由其他 worker 执行（运行锁存活），跳过恢复：%s", analysis_id)
                    continue
                try:
                    self.rt.store.transition(
                        analysis_id,
                        StateEvent.FAIL,
                        AnalysisState.FAILED,
                        detail="服务重启导致分析中断，可点击重试重新执行",
                        error_code="WORKER_RESTARTED",
                        error_message="服务重启导致分析中断，请点击重试。",
                        completed=True,
                    )
                    recovered += 1
                except Exception:  # pragma: no cover
                    logger.exception("恢复中断任务失败：%s", analysis_id)
            return recovered
        finally:
            self.rt.cache.release_lock("lock:startup-recovery", recovery_token)

    def recover_stale_active(self, stale_seconds: float = 300.0) -> int:
        """周期性清理：无运行锁且长时间未更新的活跃任务判定为孤儿并置失败。"""
        from .models import Analysis as _Analysis

        cutoff = utcnow() - timedelta(seconds=stale_seconds)
        with self.rt.db.session() as session:
            ids = list(
                session.scalars(
                    select(_Analysis.id).where(
                        _Analysis.state.in_(ACTIVE_EXECUTION_STATES), _Analysis.updated_at < cutoff
                    )
                ).all()
            )
        recovered = 0
        for analysis_id in ids:
            if self.rt.cache.is_locked(f"lock:analysis:{analysis_id}"):
                continue
            try:
                self.rt.store.transition(
                    analysis_id,
                    StateEvent.FAIL,
                    AnalysisState.FAILED,
                    detail="任务长时间无进展且没有存活 worker，可点击重试重新执行",
                    error_code="WORKER_LOST",
                    error_message="任务执行中断（worker 失联），请点击重试。",
                    completed=True,
                )
                recovered += 1
            except Exception:  # pragma: no cover
                logger.exception("清理失联任务失败：%s", analysis_id)
        return recovered

    def resubmit_orphaned_queued(self, older_than_seconds: float = 90.0) -> int:
        """重新调度长时间停在 queued 且无运行锁的孤儿任务（例如调度瞬间进程崩溃）。"""
        cutoff = utcnow() - timedelta(seconds=older_than_seconds)
        with self.rt.db.session() as session:
            ids = list(
                session.scalars(
                    select(Analysis.id).where(
                        Analysis.state == AnalysisState.QUEUED, Analysis.updated_at < cutoff
                    )
                ).all()
            )
        requeued = 0
        for analysis_id in ids:
            if self.rt.cache.is_locked(f"lock:analysis:{analysis_id}"):
                continue
            try:
                if self.submit(analysis_id):
                    requeued += 1
            except Exception:  # pragma: no cover
                logger.exception("重新调度排队任务失败：%s", analysis_id)
        return requeued
