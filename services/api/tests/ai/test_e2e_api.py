"""端到端接口测试：真实 FastAPI + PostgreSQL/pgvector + Redis + 本地模型桩 HTTP 语义。"""
from __future__ import annotations

import time
from typing import Any

from fastapi.testclient import TestClient

from app.config import Settings
from app.db import Database
from app.domain.state_machine import STATE_PROGRESS
from app.main import create_app
from app.models import Analysis
from tests.ai.factories import seed_analysis
from tests.ai.stub_provider import StubOpenAI

TERMINAL = {"completed", "completed_degraded", "failed"}
ACTIVE = {"queued", "planning", "vision_analysis", "profile_building", "recommending", "content_generating"}


def make_client(settings: Settings, stub: StubOpenAI) -> TestClient:
    return TestClient(create_app(settings, http_transport=stub.transport()))


def wait_terminal(client: TestClient, aid: str, timeout: float = 20.0) -> tuple[dict[str, Any], list[tuple[str, int]]]:
    observed: list[tuple[str, int]] = []
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        response = client.get(f"/api/v1/analyses/{aid}")
        assert response.status_code == 200, response.text
        snap = response.json()
        pair = (snap["state"], snap["progress"]["percent"])
        if not observed or observed[-1] != pair:
            observed.append(pair)
        if snap["state"] in TERMINAL:
            return snap, observed
        time.sleep(0.025)
    raise AssertionError(f"分析未在 {timeout}s 内到达终态，进度：{observed}")


def prepare_ready(client: TestClient, q: dict[str, Any], photo_bytes) -> str:
    created = client.post("/api/v1/analyses", json={"nickname": "小禾"})
    assert created.status_code == 201, created.text
    aid = created.json()["id"]
    for idx, view in enumerate(("top", "hairline")):
        uploaded = client.post(
            f"/api/v1/analyses/{aid}/photos?view_type={view}",
            files={"file": (f"{view}.jpg", photo_bytes(seed=idx + 1), "image/jpeg")},
        )
        assert uploaded.status_code == 201, uploaded.text
    saved = client.put(f"/api/v1/analyses/{aid}/questionnaire", json=q)
    assert saved.status_code == 200, saved.text
    assert saved.json()["state"] == "ready"
    return aid


# --------------------------------------------------------------------------- 1. full chain
def test_full_business_chain_with_real_progress_and_logs(configured_settings, stub, questionnaire_payload, photo_bytes):
    stub.sleep_seconds["deepseek-v4-flash"] = 0.12
    stub.sleep_seconds["qwen-vl-max"] = 0.12
    with make_client(configured_settings, stub) as client:
        health = client.get("/api/v1/health").json()
        assert health["status"] == "ok" and health["database"] == "ok" and health["cache"] == "ok"
        assert health["ai"]["ready"] is True and health["ai"]["fully_configured"] is True
        status = client.get("/api/v1/ai/status").json()
        assert status["ready"] is True and status["fully_configured"] is True
        assert len(status["providers"]) == 3 and all(p["configured"] for p in status["providers"])

        created = client.post("/api/v1/analyses", json={"nickname": "小禾"})
        assert created.status_code == 201
        snap = created.json()
        aid = snap["id"]
        assert snap["state"] == "draft" and snap["progress"]["percent"] == 8
        assert snap["progress"]["mode"] == "workflow"
        assert snap["progress"]["steps"][0]["status"] == "current"
        assert snap["can_start"] is False

        # 上传前无法启动
        conflict = client.post(f"/api/v1/analyses/{aid}/start")
        assert conflict.status_code == 409
        assert conflict.json()["error"]["code"] == "ANALYSIS_STATE_CONFLICT"

        # 第一张照片：通过本地质检，但仍缺发际线
        up1 = client.post(
            f"/api/v1/analyses/{aid}/photos?view_type=top",
            files={"file": ("top.jpg", photo_bytes(seed=1), "image/jpeg")},
        )
        assert up1.status_code == 201
        s1 = up1.json()
        assert s1["state"] == "draft" and s1["photos_ready"] is False
        assert s1["missing_views"] == ["hairline"]
        assert s1["photos"][0]["quality_passed"] is True
        assert s1["photos"][0]["quality"]["is_ai_result"] is False
        photo_id = s1["photos"][0]["id"]
        file_resp = client.get(f"/api/v1/analyses/{aid}/photos/{photo_id}/file")
        assert file_resp.status_code == 200 and file_resp.headers["content-type"].startswith("image/jpeg")
        assert file_resp.content[:3] == b"\xff\xd8\xff"

        # 第二张照片：照片就绪，问卷成为当前步骤
        up2 = client.post(
            f"/api/v1/analyses/{aid}/photos?view_type=hairline",
            files={"file": ("hairline.jpg", photo_bytes(seed=2), "image/jpeg")},
        )
        assert up2.status_code == 201
        s2 = up2.json()
        assert s2["state"] == "photos_ready" and s2["photos_ready"] is True
        assert s2["missing_views"] == [] and s2["progress"]["percent"] == 20
        assert [st["status"] for st in s2["progress"]["steps"][:2]] == ["done", "current"]

        # 非法问卷 -> 统一错误结构 422
        bad_q = client.put(f"/api/v1/analyses/{aid}/questionnaire", json={"age_range": "18_24"})
        assert bad_q.status_code == 422
        err = bad_q.json()["error"]
        assert err["code"] == "VALIDATION_ERROR" and err["details"]["issues"]

        saved = client.put(f"/api/v1/analyses/{aid}/questionnaire", json=questionnaire_payload)
        assert saved.status_code == 200
        ready = saved.json()
        assert ready["state"] == "ready" and ready["questionnaire_submitted"] is True
        assert ready["progress"]["percent"] == 28 and ready["can_start"] is True
        assert ready["progress"]["steps"][1]["status"] == "done"
        assert ready["progress"]["steps"][2]["status"] == "pending"

        started = client.post(f"/api/v1/analyses/{aid}/start")
        assert started.status_code == 202
        start_snap = started.json()
        assert start_snap["state"] == "queued" and start_snap["progress"]["percent"] == 34
        assert start_snap["progress"]["mode"] == "running"
        assert start_snap["progress"]["steps"][2]["status"] == "current"
        assert start_snap["can_start"] is False

        final, observed = wait_terminal(client, aid)
        active_observed = [(s, p) for s, p in observed if s in ACTIVE]
        assert len(active_observed) >= 3, f"应观察到真实中间态，实际：{observed}"
        for state, percent in observed:
            if state not in TERMINAL:
                assert percent == STATE_PROGRESS[state]  # 前端进度只来自后端状态机
        assert observed[-1] == ("completed", 100)
        assert final["state"] == "completed" and final["progress"]["mode"] == "done"
        assert final["progress"]["percent"] == 100 and final["state_label"] == "分析完成"
        assert final["current_agent"] is None and final["report_id"] and final["report_status"] == "final"
        assert [st["status"] for st in final["progress"]["steps"]] == ["done"] * 8
        assert final["degraded_services"] == [] and final["missing_services"] == []
        assert final["started_at"] and final["completed_at"]

        # 报告
        report_resp = client.get(f"/api/v1/analyses/{aid}/report")
        assert report_resp.status_code == 200
        report = report_resp.json()
        assert report["id"] == final["report_id"] and report["version"] == 1
        assert report["status"] == "final"
        content = report["content"]
        assert content["degraded"] is False and content["degradation_notes"] == []
        assert content["hair_profile"]["hair_type_assessment"] == "fine_straight"
        assert content["hair_profile"]["professional_advice_needed"] is False
        assert len(content["recommendations"]["routine"]) == 5
        assert set(content["recommendations"]["knowledge_used"]) <= {s["id"] for s in content["retrieval"]["sources"]}
        assert content["retrieval"]["mode"] == "embedding" and content["retrieval"]["degraded"] is False
        assert content["retrieval"]["meta"]["vector_store"] == "pgvector"
        assert content["vision"]["overall_usable"] is True
        assert len(content["content"]["seven_day_plan"]) == 7
        assert [a["agent"] for a in content["ai_trace"]["agents"]] == [
            "OrchestratorAgent",
            "VisionAgent",
            "HairProfileAgent",
            "RecommendationAgent",
            "ContentAgent",
        ]
        assert content["cost"]["calls"] == 8 and content["cost"]["cny"] > 0
        assert content["cost"]["all_calls_priced"] is True
        assert content["subject"]["nickname"] == "小禾"
        assert "免责声明" in report["markdown"] and content["content"]["headline"] in report["markdown"]
        assert client.get(f"/api/v1/reports/{report['id']}").json()["id"] == report["id"]

        # 导出
        md = client.get(f"/api/v1/analyses/{aid}/report/export?format=md")
        assert md.status_code == 200
        assert md.headers["content-type"].startswith("text/markdown")
        assert "attachment" in md.headers["content-disposition"]
        assert md.text == report["markdown"]
        js = client.get(f"/api/v1/analyses/{aid}/report/export?format=json")
        assert js.status_code == 200 and js.json()["markdown"] == report["markdown"]

        # 五个智能体运行日志
        runs_resp = client.get(f"/api/v1/analyses/{aid}/runs")
        assert runs_resp.status_code == 200
        runs = runs_resp.json()["runs"]
        assert len(runs) == 5
        assert [r["agent"] for r in runs] == [a["agent"] for a in content["ai_trace"]["agents"]]
        assert all(r["status"] == "success" and r["attempt"] == 1 and r["prompt_version"] == "1.0.0" for r in runs)
        assert len({r["prompt_hash"] for r in runs}) == 5
        assert all(len(r["prompt_hash"]) == 16 and r["latency_ms"] is not None for r in runs)
        assert "data:image" not in str(runs[1]["input"]) and "base64" not in str(runs[1]["input"])

        # 状态机事件链
        events = client.get(f"/api/v1/analyses/{aid}/events").json()["events"]
        transitions = [(e["from_state"], e["to_state"], e["event"]) for e in events]
        assert transitions == [
            ("draft", "draft", "photo_accepted"),
            ("draft", "photos_ready", "photo_accepted"),
            ("photos_ready", "ready", "questionnaire_submitted"),
            ("ready", "queued", "start"),
            ("queued", "planning", "stage_plan"),
            ("planning", "vision_analysis", "stage_vision"),
            ("vision_analysis", "profile_building", "stage_profile"),
            ("profile_building", "recommending", "stage_recommend"),
            ("recommending", "content_generating", "stage_content"),
            ("content_generating", "completed", "stage_complete"),
        ]

        # 模型调用日志与费用统计
        calls_resp = client.get(f"/api/v1/analyses/{aid}/ai-calls")
        assert calls_resp.status_code == 200
        calls = calls_resp.json()["items"]
        assert len(calls) == 8 and all(c["status"] == "success" for c in calls)
        assert {c["modality"] for c in calls} == {"text", "vision", "embedding"}
        assert sum(1 for c in calls if c["modality"] == "embedding") == 3
        assert all(c["total_tokens"] and c["cost_cny"] > 0 for c in calls)
        assert all("test-" not in str(c) and "sk-" not in str(c) for c in calls)  # 不泄露密钥
        assert all(c["prompt_tokens"] is None or "prompt" not in c for c in calls)  # 不返回提示词正文

        stats = client.get(f"/api/v1/ai/stats?analysis_id={aid}").json()
        totals = stats["totals"]
        assert totals["calls"] == 8 and totals["success_calls"] == 8 and totals["error_calls"] == 0
        assert totals["total_tokens"] == sum(c["total_tokens"] for c in calls) == 2916
        assert totals["cost_cny"] == round(sum(c["cost_cny"] for c in calls), 8)
        assert totals["cost_cny"] == report["content"]["cost"]["cny"] > 0
        assert {m["modality"]: m["calls"] for m in stats["by_modality"]} == {"text": 4, "vision": 1, "embedding": 3}
        by_agent = {a["agent"]: a["calls"] for a in stats["by_agent"]}
        assert by_agent == {
            "OrchestratorAgent": 1,
            "VisionAgent": 1,
            "HairProfileAgent": 1,
            "RecommendationAgent": 4,
            "ContentAgent": 1,
        }
        assert stats["recent_errors"] == []
        assert client.get("/api/v1/ai/calls?analysis_id=" + aid).json()["count"] == 8


# --------------------------------------------------------------------------- 2. unconfigured
def test_unconfigured_models_block_and_never_fake_results(settings_factory, stub, questionnaire_payload, photo_bytes):
    with make_client(settings_factory(), stub) as client:
        status = client.get("/api/v1/ai/status").json()
        assert status["ready"] is False and status["fully_configured"] is False
        assert status["missing_services"] == ["text", "vision"]
        assert status["degraded_services"] == ["text", "vision", "embedding"]
        text_provider = next(p for p in status["providers"] if p["modality"] == "text")
        assert text_provider["configured"] is False and text_provider["model"] == "deepseek-v4-flash"

        aid = prepare_ready(client, questionnaire_payload, photo_bytes)
        started = client.post(f"/api/v1/analyses/{aid}/start")
        assert started.status_code == 202
        snap = started.json()
        assert snap["state"] == "blocked_config" and snap["progress"]["percent"] == 28
        assert snap["progress"]["mode"] == "blocked"
        assert snap["missing_services"] == ["text", "vision"]
        assert snap["missing_service_labels"] == ["DeepSeek 文本模型", "独立视觉理解模型"]
        assert snap["error_code"] == "MODEL_NOT_CONFIGURED" and "待接入" in snap["error_message"]
        steps = {s["key"]: s for s in snap["progress"]["steps"]}
        assert steps["upload"]["status"] == "done" and steps["questionnaire"]["status"] == "done"
        assert steps["planning"]["status"] == "blocked" and "未调用任何模型" in steps["planning"]["detail"]
        assert steps["vision"]["status"] == "pending" and steps["report"]["status"] == "pending"
        assert snap["report_id"] is None and snap["can_retry"] is True

        time.sleep(0.15)
        again = client.get(f"/api/v1/analyses/{aid}").json()
        assert again["state"] == "blocked_config" and again["report_id"] is None
        assert client.get(f"/api/v1/analyses/{aid}/runs").json()["runs"] == []
        assert client.get(f"/api/v1/analyses/{aid}/ai-calls").json()["items"] == []
        assert client.get(f"/api/v1/ai/stats?analysis_id={aid}").json()["totals"]["calls"] == 0
        events = client.get(f"/api/v1/analyses/{aid}/events").json()["events"]
        assert events[-1]["from_state"] == "ready" and events[-1]["to_state"] == "blocked_config"
        report = client.get(f"/api/v1/analyses/{aid}/report")
        assert report.status_code == 409 and report.json()["error"]["code"] == "REPORT_NOT_READY"
        assert client.get(f"/api/v1/analyses/{aid}/report/export").status_code == 409

        # 再次检查配置仍缺失：保持 blocked_config，不产生任何虚假内容
        retried = client.post(f"/api/v1/analyses/{aid}/retry")
        assert retried.status_code == 202 and retried.json()["state"] == "blocked_config"
        assert retried.json()["missing_services"] == ["text", "vision"]
        assert stub.requests == []  # 没有对任何模型服务发起请求
        assert client.get(f"/api/v1/analyses/{aid}/runs").json()["runs"] == []


# --------------------------------------------------------------------------- 3. embedding missing
def test_missing_embedding_degrades_to_lexical_retrieval_without_faking(configured_settings, stub, questionnaire_payload, photo_bytes):
    cfg = configured_settings.model_copy(update={"embedding_api_key": ""})
    with make_client(cfg, stub) as client:
        status = client.get("/api/v1/ai/status").json()
        assert status["ready"] is True and status["fully_configured"] is False
        assert status["missing_services"] == [] and status["degraded_services"] == ["embedding"]
        aid = prepare_ready(client, questionnaire_payload, photo_bytes)
        assert client.post(f"/api/v1/analyses/{aid}/start").status_code == 202
        final, _ = wait_terminal(client, aid)
        assert final["state"] == "completed_degraded"
        assert final["progress"]["mode"] == "degraded" and final["progress"]["percent"] == 100
        assert "embedding" in final["degraded_services"]
        steps = {s["key"]: s for s in final["progress"]["steps"]}
        assert steps["content"]["status"] == "done" and steps["report"]["status"] == "degraded"

        report = client.get(f"/api/v1/analyses/{aid}/report").json()
        assert report["status"] == "degraded"
        content = report["content"]
        assert content["degraded"] is True and content["degradation_notes"]
        assert "Embedding" in content["degradation_notes"][0] and "未伪造" in content["degradation_notes"][0]
        assert content["retrieval"]["mode"] == "lexical_fallback" and content["retrieval"]["degraded"] is True
        assert content["retrieval"]["fallback_reason"].startswith("MODEL_NOT_CONFIGURED")
        assert len(content["retrieval"]["sources"]) >= 1
        assert content["content"] is not None and len(content["content"]["seven_day_plan"]) == 7
        assert content["hair_profile"]["summary"]
        assert [a["status"] for a in content["ai_trace"]["agents"]] == ["success"] * 5
        # 4 个文本智能体 + 1 视觉 + 1 次尚未配置的 Embedding 调用（真实记录，不产生费用）
        assert content["cost"]["calls"] == 6
        assert content["cost"]["all_calls_priced"] is True
        calls = client.get(f"/api/v1/analyses/{aid}/ai-calls").json()["items"]
        assert len(calls) == 6
        unc = [c for c in calls if c["status"] == "unconfigured"]
        assert len(unc) == 1 and unc[0]["modality"] == "embedding" and unc[0]["agent"] == "RecommendationAgent"
        assert unc[0]["error_code"] == "MODEL_NOT_CONFIGURED" and unc[0]["cost_cny"] == 0
        stats = client.get(f"/api/v1/ai/stats?analysis_id={aid}").json()["totals"]
        assert stats["calls"] == 6 and stats["success_calls"] == 5 and stats["unconfigured_calls"] == 1
        assert "未能生成 7 日养护内容" not in report["markdown"]


# --------------------------------------------------------------------------- 4. content failure
def test_content_failure_degrades_but_preserves_core_report(configured_settings, stub, questionnaire_payload, photo_bytes):
    stub.always_invalid.add("content")
    with make_client(configured_settings, stub) as client:
        aid = prepare_ready(client, questionnaire_payload, photo_bytes)
        assert client.post(f"/api/v1/analyses/{aid}/start").status_code == 202
        final, _ = wait_terminal(client, aid)
        assert final["state"] == "completed_degraded" and final["progress"]["percent"] == 100
        steps = {s["key"]: s for s in final["progress"]["steps"]}
        assert steps["content"]["status"] == "degraded" and steps["report"]["status"] == "degraded"
        assert all(steps[k]["status"] == "done" for k in ("planning", "vision", "profile", "recommendation"))

        report = client.get(f"/api/v1/analyses/{aid}/report").json()
        assert report["status"] == "degraded" and report["content"]["content"] is None
        notes = report["content"]["degradation_notes"]
        assert notes and "ContentAgent" in notes[0] and "AI_INVALID_OUTPUT" in notes[0]
        assert report["content"]["hair_profile"]["summary"]
        assert len(report["content"]["recommendations"]["routine"]) == 5
        assert report["content"]["retrieval"]["mode"] == "embedding"
        assert report["content"]["ai_trace"]["agents"][-1]["agent"] == "ContentAgent"
        assert report["content"]["ai_trace"]["agents"][-1]["status"] == "degraded"
        assert report["content"]["cost"]["calls"] == 9
        assert "未能生成 7 日养护内容" in report["markdown"]

        runs = client.get(f"/api/v1/analyses/{aid}/runs").json()["runs"]
        content_runs = [r for r in runs if r["agent"] == "ContentAgent"]
        assert len(content_runs) == 1 and content_runs[0]["status"] == "failed"
        assert content_runs[0]["error_code"] == "AI_INVALID_OUTPUT" and content_runs[0]["output"] is None
        stats = client.get(f"/api/v1/ai/stats?analysis_id={aid}").json()["totals"]
        assert stats["calls"] == 9 and stats["success_calls"] == 7 and stats["invalid_output_calls"] == 2
        assert stats["error_calls"] == 2


# --------------------------------------------------------------------------- 5. retry
def test_failed_planning_can_be_retried_and_keeps_audit_history(configured_settings, stub, questionnaire_payload, photo_bytes):
    stub.fail_http["deepseek-v4-flash"] = 10
    stub.fail_status["deepseek-v4-flash"] = 503
    with make_client(configured_settings, stub) as client:
        aid = prepare_ready(client, questionnaire_payload, photo_bytes)
        assert client.post(f"/api/v1/analyses/{aid}/start").status_code == 202
        failed, _ = wait_terminal(client, aid)
        assert failed["state"] == "failed" and failed["progress"]["mode"] == "failed"
        assert failed["progress"]["percent"] == STATE_PROGRESS["planning"] == 42
        assert failed["error_code"] == "AI_UPSTREAM_ERROR" and failed["can_retry"] is True
        steps = {s["key"]: s for s in failed["progress"]["steps"]}
        assert steps["planning"]["status"] == "failed" and "模型服务" in steps["planning"]["detail"]
        assert steps["vision"]["status"] == "pending" and steps["report"]["status"] == "pending"
        assert failed["report_id"] is None
        runs = client.get(f"/api/v1/analyses/{aid}/runs").json()["runs"]
        assert len(runs) == 1 and runs[0]["agent"] == "OrchestratorAgent" and runs[0]["status"] == "failed"
        assert runs[0]["attempt"] == 1
        calls_before = client.get(f"/api/v1/analyses/{aid}/ai-calls").json()["items"]
        assert len(calls_before) == 3 and all(c["status"] == "error" for c in calls_before)

        stub.fail_http.clear()
        retried = client.post(f"/api/v1/analyses/{aid}/retry")
        assert retried.status_code == 202
        assert retried.json()["state"] == "queued" and retried.json()["error_code"] is None
        final, _ = wait_terminal(client, aid)
        assert final["state"] == "completed" and final["progress"]["percent"] == 100

        runs = client.get(f"/api/v1/analyses/{aid}/runs").json()["runs"]
        orch_runs = [r for r in runs if r["agent"] == "OrchestratorAgent"]
        assert [(r["attempt"], r["status"]) for r in orch_runs] == [(1, "failed"), (2, "success")]
        assert len(runs) == 6 and sum(1 for r in runs if r["status"] == "success") == 5
        events = client.get(f"/api/v1/analyses/{aid}/events").json()["events"]
        assert ("planning", "failed", "fail") in [(e["from_state"], e["to_state"], e["event"]) for e in events]
        assert ("failed", "queued", "retry") in [(e["from_state"], e["to_state"], e["event"]) for e in events]
        # 历史失败尝试的调用费用仍计入总账
        calls = client.get(f"/api/v1/analyses/{aid}/ai-calls").json()["items"]
        assert len(calls) == 11
        report = client.get(f"/api/v1/analyses/{aid}/report").json()
        assert report["content"]["cost"]["calls"] == 11
        assert sum(1 for c in calls if c["status"] == "error") == 3
        stats = client.get(f"/api/v1/ai/stats?analysis_id={aid}").json()["totals"]
        assert stats["calls"] == 11 and stats["error_calls"] == 3 and stats["success_calls"] == 8


# --------------------------------------------------------------------------- 6. uploads & validation
def test_photo_quality_rejections_delete_and_conflicts(configured_settings, stub, questionnaire_payload, photo_bytes):
    with make_client(configured_settings, stub) as client:
        aid = client.post("/api/v1/analyses", json={"nickname": "质检"}).json()["id"]

        # 模糊照片：保留记录与质检报告，但不能推进状态
        blur = client.post(
            f"/api/v1/analyses/{aid}/photos?view_type=top",
            files={"file": ("blur.jpg", photo_bytes(blur=6.0), "image/jpeg")},
        )
        assert blur.status_code == 201
        bs = blur.json()
        assert bs["state"] == "draft" and bs["photos_ready"] is False
        assert bs["photos"][0]["quality_passed"] is False and bs["photos"][0]["quality_status"] == "fail"
        assert bs["photos"][0]["quality"]["issues"]
        blur_id = bs["photos"][0]["id"]

        # 即使再传一张 top，只要发际线缺失仍不可就绪
        ok_top = client.post(
            f"/api/v1/analyses/{aid}/photos?view_type=top",
            files={"file": ("top.jpg", photo_bytes(seed=3), "image/jpeg")},
        )
        assert ok_top.status_code == 201 and ok_top.json()["state"] == "draft"
        assert ok_top.json()["missing_views"] == ["hairline"]
        assert ok_top.json()["photos_ready"] is False

        ok_hair = client.post(
            f"/api/v1/analyses/{aid}/photos?view_type=hairline",
            files={"file": ("hair.jpg", photo_bytes(seed=4), "image/jpeg")},
        )
        assert ok_hair.status_code == 201
        hs = ok_hair.json()
        assert hs["state"] == "photos_ready" and hs["photos_ready"] is True and hs["missing_views"] == []
        # 删除模糊照片不影响就绪状态
        after_blur_delete = client.delete(f"/api/v1/analyses/{aid}/photos/{blur_id}")
        assert after_blur_delete.status_code == 200
        assert after_blur_delete.json()["state"] == "photos_ready"
        assert len(after_blur_delete.json()["photos"]) == 2

        # 提交问卷 -> ready；删掉 top 照片 -> 退回 photos_ready，问卷保留
        assert client.put(f"/api/v1/analyses/{aid}/questionnaire", json=questionnaire_payload).json()["state"] == "ready"
        photos = client.get(f"/api/v1/analyses/{aid}").json()["photos"]
        top_id = next(p["id"] for p in photos if p["view_type"] == "top")
        removed = client.delete(f"/api/v1/analyses/{aid}/photos/{top_id}").json()
        assert removed["state"] == "photos_ready" and removed["questionnaire_submitted"] is True
        assert removed["missing_views"] == ["top"] and removed["can_start"] is False
        assert client.post(f"/api/v1/analyses/{aid}/start").status_code == 409

        # 重新补齐 top -> 自动回到 ready（无需重填问卷）
        re_up = client.post(
            f"/api/v1/analyses/{aid}/photos?view_type=top",
            files={"file": ("top2.jpg", photo_bytes(seed=5), "image/jpeg")},
        )
        assert re_up.status_code == 201 and re_up.json()["state"] == "ready"

        # 文件 / 类型 / 参数错误
        bad_type = client.post(
            f"/api/v1/analyses/{aid}/photos?view_type=side",
            files={"file": ("x.gif", b"GIF89a" + b"0" * 50, "image/gif")},
        )
        assert bad_type.status_code == 415 and bad_type.json()["error"]["code"] == "PHOTO_TYPE_UNSUPPORTED"
        bad_bytes = client.post(
            f"/api/v1/analyses/{aid}/photos?view_type=side",
            files={"file": ("x.jpg", b"not an image", "image/jpeg")},
        )
        assert bad_bytes.status_code == 422 and bad_bytes.json()["error"]["code"] == "PHOTO_DECODE_FAILED"
        bad_view = client.post(
            f"/api/v1/analyses/{aid}/photos?view_type=front",
            files={"file": ("x.jpg", photo_bytes(), "image/jpeg")},
        )
        assert bad_view.status_code == 422 and bad_view.json()["error"]["code"] == "PHOTO_VIEW_INVALID"
        missing_view = client.post(
            f"/api/v1/analyses/{aid}/photos",
            files={"file": ("x.jpg", photo_bytes(), "image/jpeg")},
        )
        assert missing_view.status_code == 422 and missing_view.json()["error"]["code"] == "VALIDATION_ERROR"
        assert client.delete(f"/api/v1/analyses/{aid}/photos/not-exist").status_code == 404
        assert client.get("/api/v1/analyses/not-exist").status_code == 404

        # 问卷业务校验
        dup_goals = dict(questionnaire_payload, care_goals=["volume", "volume"])
        none_mix = dict(questionnaire_payload, warning_signs=["none", "severe_itching"])
        bad_duration = dict(questionnaire_payload, hair_loss="none", hair_loss_duration="under_3_months")
        for payload in (dup_goals, none_mix, bad_duration):
            resp = client.put(f"/api/v1/analyses/{aid}/questionnaire", json=payload)
            assert resp.status_code == 422 and resp.json()["error"]["code"] == "VALIDATION_ERROR"

        # 分析启动后所有写操作均被拒绝
        assert client.post(f"/api/v1/analyses/{aid}/start").status_code == 202
        late = client.delete(f"/api/v1/analyses/{aid}/photos/{top_id}")
        # top_id 已被删除，应 404；换一张现存照片验证不可编辑
        snap_now = client.get(f"/api/v1/analyses/{aid}").json()
        if snap_now["photos"]:
            late2 = client.delete(f"/api/v1/analyses/{aid}/photos/{snap_now['photos'][0]['id']}")
            assert late2.status_code == 409 and late2.json()["error"]["code"] == "ANALYSIS_NOT_EDITABLE"
            late_q = client.put(f"/api/v1/analyses/{aid}/questionnaire", json=questionnaire_payload)
            assert late_q.status_code == 409 and late_q.json()["error"]["code"] == "ANALYSIS_NOT_EDITABLE"
            late3 = client.post(
                f"/api/v1/analyses/{aid}/photos?view_type=side",
                files={"file": ("x.jpg", photo_bytes(seed=9), "image/jpeg")},
            )
            assert late3.status_code == 409 and late3.json()["error"]["code"] == "ANALYSIS_NOT_EDITABLE"
        wait_terminal(client, aid)


def test_upload_limits_and_too_many_photos(settings_factory, stub, photo_bytes):
    cfg = settings_factory(max_photo_bytes=200_000, max_photos=2)
    with make_client(cfg, stub) as client:
        aid = client.post("/api/v1/analyses", json={}).json()["id"]
        too_big = client.post(
            f"/api/v1/analyses/{aid}/photos?view_type=top",
            files={"file": ("big.jpg", photo_bytes(seed=1), "image/jpeg")},
        )
        assert too_big.status_code == 413 and too_big.json()["error"]["code"] == "PHOTO_TOO_LARGE"

    cfg2 = settings_factory(max_photos=2)
    with make_client(cfg2, stub) as client:
        aid = client.post("/api/v1/analyses", json={}).json()["id"]
        for view, seed in (("top", 1), ("hairline", 2)):
            r = client.post(
                f"/api/v1/analyses/{aid}/photos?view_type={view}",
                files={"file": (f"{view}.jpg", photo_bytes(seed=seed), "image/jpeg")},
            )
            assert r.status_code == 201
        third = client.post(
            f"/api/v1/analyses/{aid}/photos?view_type=side",
            files={"file": ("side.jpg", photo_bytes(seed=3), "image/jpeg")},
        )
        assert third.status_code == 409 and third.json()["error"]["code"] == "PHOTO_LIMIT_REACHED"


# --------------------------------------------------------------------------- 7. restart recovery
def test_startup_marks_interrupted_active_tasks_failed_instead_of_faking_progress(settings_factory, stub):
    cfg = settings_factory()
    db = Database(cfg)
    db.init_schema()
    with db.session() as session:
        analysis = Analysis(nickname="中断任务", state="planning", state_version=3)
        session.add(analysis)
        session.flush()
        aid = analysis.id
    db.dispose()
    with make_client(cfg, stub) as client:
        snap = client.get(f"/api/v1/analyses/{aid}").json()
        assert snap["state"] == "failed" and snap["progress"]["mode"] == "failed"
        assert snap["error_code"] == "WORKER_RESTARTED" and snap["progress"]["percent"] == 42
        assert snap["can_retry"] is True
        assert [s["status"] for s in snap["progress"]["steps"]][2] == "failed"
        events = client.get(f"/api/v1/analyses/{aid}/events").json()["events"]
        assert events[-1]["from_state"] == "planning" and events[-1]["to_state"] == "failed"
        # 无模型配置时重试 -> 转入 blocked_config（不伪造）
        retry = client.post(f"/api/v1/analyses/{aid}/retry")
        assert retry.status_code == 202 and retry.json()["state"] == "blocked_config"
        assert stub.requests == []
