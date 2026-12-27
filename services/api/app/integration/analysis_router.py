"""第六阶段集成：登录用户 ↔ 第三阶段 AI 分析任务 的桥接路由。

为什么不直接复用第三阶段 ``/api/v1/analyses/*``
------------------------------------------------
第三阶段的 18 个接口是**匿名会话**设计（分析任务只靠 ``analysis_id`` 访问，
``analyses`` 表没有 ``user_id``）。统一入口下不能让登录用户的报告被任意
``analysis_id`` 读取，因此本路由提供「带归属校验」的同名能力：

- 路径：``/api/v1/user-center/analyses/*``（与第五阶段 ``/api/v1/user-center/*`` 同前缀，
  不与第三阶段原接口冲突；第三阶段原接口仍然原样保留且行为不变）。
- 归属：``integration_analysis_links`` 表（第六阶段新增，幂等建表）。
- 业务逻辑：**直接调用第三阶段 ``app.api.router`` 中已存在的路由函数**，本文件不含
  任何分析 / 质检 / 状态机 / 模型逻辑，只做「鉴权 + 归属校验 + 报告投影」。

本文件为第六阶段新增接线代码，不改写任何阶段实现。
"""

from __future__ import annotations

import logging
from typing import Any

from fastapi import APIRouter, Depends, File, Query, Request, UploadFile
from sqlalchemy import create_engine, select
from sqlalchemy.engine import Engine

from app.integration.auth_bridge import make_unified_require_auth
from app.integration.models import AnalysisLink, DDL
from app.integration.report_bridge import sync_report

# 注意：请求体模型必须在**模块顶层**导入。本文件启用了 ``from __future__ import annotations``，
# FastAPI 通过 ``get_type_hints`` 在模块全局解析注解；若在工厂函数内部导入，
# 注解无法解析会被误判为 query 参数（曾实测报 ``query.payload Field required``）。
from app.domain.schemas import AnalysisCreate, Questionnaire  # noqa: E402  isort:skip

logger = logging.getLogger("hairbee.integration.analysis_router")

_ENGINE: Engine | None = None


def _engine() -> Engine:
    """集成层自用同步连接（与统一库同实例，只操作 integration_analysis_links）。"""
    global _ENGINE
    if _ENGINE is None:
        from app.integration.env import resolve_database_urls

        sync_url, _ = resolve_database_urls()
        _ENGINE = create_engine(sync_url, pool_pre_ping=True, pool_size=2, max_overflow=1, future=True)
    return _ENGINE


def ensure_schema() -> None:
    """幂等创建归属表（``CREATE TABLE IF NOT EXISTS``，无破坏性）。"""
    with _engine().begin() as conn:
        for statement in [s.strip() for s in DDL.split(";") if s.strip()]:
            conn.exec_driver_sql(statement)


def _owned(analysis_id: str, user_id: str) -> None:
    from app.errors import NotFoundError

    with _engine().connect() as conn:
        row = conn.execute(
            select(AnalysisLink.id).where(
                AnalysisLink.analysis_id == analysis_id, AnalysisLink.user_id == user_id
            )
        ).first()
    if row is None:
        raise NotFoundError("分析任务不存在或无权访问")


def _link(analysis_id: str, user_id: str) -> None:
    from sqlalchemy.orm import Session

    with Session(_engine()) as session:
        exists = session.scalar(select(AnalysisLink.id).where(AnalysisLink.analysis_id == analysis_id))
        if exists is None:
            session.add(AnalysisLink(analysis_id=analysis_id, user_id=user_id))
            session.commit()


def build_analysis_router() -> APIRouter:
    # 第三阶段既有实现（只调用，不修改）
    from app.api.router import analysis_report as ai_analysis_report
    from app.api.router import create as ai_create
    from app.api.router import get_analysis as ai_get_analysis
    from app.api.router import put_questionnaire as ai_put_questionnaire
    from app.services.analysis_service import delete_photo as ai_remove_photo
    from app.api.router import start as ai_start
    from app.api.router import upload as ai_upload
    from app.errors import ServiceError

    router = APIRouter(prefix="/user-center/analyses", tags=["AI 分析（登录用户）"])
    require_auth = make_unified_require_auth()

    @router.post("", status_code=201, summary="创建分析任务并绑定到当前账号")
    def create(payload: AnalysisCreate, request: Request, ctx=Depends(require_auth)):
        from app.integration.ai_access import assert_sensitive_consent

        assert_sensitive_consent(ctx.user.id)
        snapshot = ai_create(payload, request)
        _link(snapshot["id"], ctx.user.id)
        return snapshot

    @router.get("", summary="我的分析任务列表")
    def list_analyses(request: Request, ctx=Depends(require_auth), limit: int = Query(default=20, ge=1, le=100)):
        with _engine().connect() as conn:
            rows = conn.execute(
                select(AnalysisLink.analysis_id)
                .where(AnalysisLink.user_id == ctx.user.id)
                .order_by(AnalysisLink.created_at.desc())
                .limit(limit)
            ).all()
        items: list[dict[str, Any]] = []
        for row in rows:
            try:
                items.append(ai_get_analysis(row.analysis_id, request))
            except Exception as exc:  # noqa: BLE001 - 归属表与任务表不一致时跳过，不阻断列表
                logger.warning("归属表存在但分析任务不可读 analysis_id=%s err=%s", row.analysis_id, exc)
        return {"items": items, "total": len(items)}

    @router.get("/{analysis_id}", summary="分析任务快照")
    def detail(analysis_id: str, request: Request, ctx=Depends(require_auth)):
        _owned(analysis_id, ctx.user.id)
        return ai_get_analysis(analysis_id, request)

    @router.post("/{analysis_id}/photos", status_code=201, summary="上传照片（multipart: file + view_type）")
    async def upload(
        analysis_id: str,
        request: Request,
        view_type: str = Query(...),
        file: UploadFile = File(...),
        ctx=Depends(require_auth),
    ):
        from app.integration.ai_access import assert_sensitive_consent

        assert_sensitive_consent(ctx.user.id)
        _owned(analysis_id, ctx.user.id)
        return await ai_upload(analysis_id, request, view_type, file)

    @router.delete("/{analysis_id}/photos/{photo_id}", summary="删除照片")
    def delete_photo(analysis_id: str, photo_id: str, request: Request, ctx=Depends(require_auth)):
        _owned(analysis_id, ctx.user.id)
        return ai_remove_photo(request.app.state.runtime, analysis_id, photo_id, owner_verified=True)

    @router.put("/{analysis_id}/questionnaire", summary="提交 / 更新问卷")
    def put_questionnaire(analysis_id: str, payload: Questionnaire, request: Request, ctx=Depends(require_auth)):
        from app.integration.ai_access import assert_sensitive_consent
        assert_sensitive_consent(ctx.user.id)
        _owned(analysis_id, ctx.user.id)
        return ai_put_questionnaire(analysis_id, payload, request)

    @router.post("/{analysis_id}/start", status_code=202, summary="启动分析（模型未配置时进入 blocked_config）")
    async def start(analysis_id: str, request: Request, ctx=Depends(require_auth)):
        from app.integration.ai_access import assert_sensitive_consent

        assert_sensitive_consent(ctx.user.id)
        _owned(analysis_id, ctx.user.id)
        return await ai_start(analysis_id, request)

    @router.post("/{analysis_id}/cancel", summary="取消本机排队或执行中的分析")
    async def cancel(analysis_id: str, request: Request, ctx=Depends(require_auth)):
        import asyncio
        from starlette.concurrency import run_in_threadpool

        await run_in_threadpool(_owned, analysis_id, ctx.user.id)
        engine = request.app.state.runtime.engine
        task = engine._tasks.get(analysis_id)
        if task and not task.done():
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)
            engine._safe_fail(analysis_id, "ANALYSIS_CANCELLED", "用户已取消分析")
        return await run_in_threadpool(ai_get_analysis, analysis_id, request)

    @router.get("/{analysis_id}/report", summary="分析报告（并同步到个人中心历史）")
    def report(analysis_id: str, request: Request, ctx=Depends(require_auth)):
        _owned(analysis_id, ctx.user.id)
        payload = ai_analysis_report(analysis_id, request)
        content = payload.get("content") or {}
        if not isinstance(content, dict):
            raise ServiceError("REPORT_PAYLOAD_INVALID", "报告内容结构异常，无法同步到个人中心", 500)

        if not content.get("vision") or not content["vision"].get("overall_usable"):
            return {"report": payload, "personal_center": None, "note": "视觉信息不足，报告已保存在分析历史，不生成综合评分"}
        uc_db = getattr(request.app.state, "db", None)
        if uc_db is None:
            return {"report": payload, "personal_center": None, "note": "个人中心模块未启用，未做历史同步"}

        from app.user_center.content_service import report_detail

        with uc_db.session() as session:
            row, derived = sync_report(
                session,
                user_id=ctx.user.id,
                analysis_id=analysis_id,
                report=content,
            )
            detail_payload = report_detail(row)
        return {
            "report": payload,
            "personal_center": detail_payload,
            "projection": {
                "formula": "deterministic-projection/v1",
                "assumptions": derived["assumptions"],
                # 诚实性：本次分析是否降级（真实模型未全程参与）必须对用户可见。
                # uc_reports 无对应列且本轮不改表结构，故在同步响应里实时透出，
                # 不混入 metrics（metrics 契约只含六项指标）。
                "analysis_degraded": derived["provenance"]["degraded"],
                "degradation_notes": derived["provenance"]["degradation_notes"],
            },
        }

    return router


__all__ = ["build_analysis_router", "ensure_schema"]
