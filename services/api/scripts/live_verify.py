"""真实 HTTP 接口联调验证（本地回环 + 本地 OpenAI 兼容测试桩）。

用途：启动三个真实 uvicorn 进程（测试桩模型服务、模型已配置的 HairBee API、模型未配置的 HairBee API），
使用 httpx 走真实 TCP/HTTP 请求验证完整业务链路与未配置阻断；结果写入 docs/verification/live-api-results.json。

重要：模型服务为本地测试桩（tests/stub_provider_server.py），不是真实 DeepSeek / 视觉 / Embedding 厂商 API。
未配置真实外部模型密钥的情况会在结果中明确列出；脚本不会伪造任何真实模型调用结果。

前置条件：PostgreSQL（pgvector，可建库）与 Redis 已启动；环境变量：
  LIVE_ADMIN_DSN 默认 postgresql://postgres@127.0.0.1:55433/postgres
  LIVE_REDIS_URL 默认 redis://127.0.0.1:6380/3
  LIVE_DB_NAME  默认 hairbee_live_verify
运行（在 services/api 目录）：../../.venv/Scripts/python.exe scripts/live_verify.py
"""
from __future__ import annotations

import io
import json
import os
import re
import secrets
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit, urlunsplit

import httpx
import psycopg
from PIL import Image, ImageDraw, ImageFilter

SERVICES_API = Path(__file__).resolve().parents[1]
PROJECT_ROOT = SERVICES_API.parents[1]
OUT_PATH = PROJECT_ROOT / "docs" / "verification" / "live-api-results.json"
LOG_DIR = PROJECT_ROOT / "docs" / "verification" / "logs"

STUB_PORT = 18281
CONFIGURED_PORT = 18282
LOCKED_PORT = 18283
STUB_BASE = f"http://127.0.0.1:{STUB_PORT}"
CONFIGURED_BASE = f"http://127.0.0.1:{CONFIGURED_PORT}"
LOCKED_BASE = f"http://127.0.0.1:{LOCKED_PORT}"

# 本地测试桩密钥：运行时随机生成，仅用于回环测试桩，非真实厂商凭据
STUB_TEXT_KEY = secrets.token_hex(12)
STUB_VISION_KEY = secrets.token_hex(12)
STUB_EMBEDDING_KEY = secrets.token_hex(12)

QUESTIONNAIRE: dict[str, Any] = {
    "age_range": "18_24",
    "gender": "female",
    "hair_type": "straight_fine",
    "scalp_oiliness": "oily",
    "wash_frequency": "every_other_day",
    "dandruff": "mild",
    "scalp_itching": "occasional",
    "scalp_sensitivity": "mild",
    "hair_loss": "under_50",
    "hair_loss_duration": "none",
    "thinning_areas": ["none"],
    "chemical_treatment": ["dye"],
    "warning_signs": ["none"],
    "sleep_hours": "6_to_7",
    "stress_level": "moderate",
    "diet_pattern": "irregular",
    "care_goals": ["oil_control", "volume"],
    "routine_preference": "moderate",
    "fragrance_preference": "fragrance_free",
    "special_conditions": ["none"],
    "notes": "live verify",
}


def make_photo(seed: int) -> bytes:
    """与自动化测试相同的合成纹理照片（只用于质检 / 接口验证，不是真实用户照片）。"""
    import random

    rng = random.Random(seed)
    w, h = 900, 1200
    img = Image.new("RGB", (w, h), (212, 182, 158))
    draw = ImageDraw.Draw(img)
    draw.ellipse((w * 0.14, h * 0.18, w * 0.86, h * 0.82), fill=(236, 210, 190))
    draw.ellipse((w * 0.30, h * 0.40, w * 0.70, h * 0.60), fill=(224, 193, 172))
    for _ in range(520):
        x0 = rng.uniform(-0.1 * w, 1.1 * w)
        y0 = rng.uniform(-0.05 * h, 1.05 * h)
        length = rng.uniform(0.08 * h, 0.45 * h)
        angle = rng.uniform(-0.7, 0.7) + (0.0 if rng.random() < 0.5 else 1.57)
        x1 = x0 + length * __import__("math").cos(angle)
        y1 = y0 + length * __import__("math").sin(angle)
        draw.line((x0, y0, x1, y1), fill=(30, 22, 18), width=rng.choice([2, 2, 3, 4]))
    out = io.BytesIO()
    img.save(out, format="JPEG")
    return out.getvalue()


def ensure_database(admin_dsn: str, db_name: str) -> str:
    # CREATE DATABASE 的目标是 SQL 标识符，无法参数绑定；先用白名单校验再经 psycopg sql.Identifier 安全组合
    if not re.fullmatch(r"[A-Za-z0-9_]+", db_name):
        raise ValueError(f"非法数据库名: {db_name!r}")
    with psycopg.connect(admin_dsn, autocommit=True) as conn:
        cur = conn.execute("SELECT 1 FROM pg_database WHERE datname = %s", (db_name,))
        if not cur.fetchone():
            from psycopg import sql as pg_sql

            conn.execute(
                pg_sql.SQL("CREATE DATABASE {} OWNER {}").format(
                    pg_sql.Identifier(db_name), pg_sql.Identifier("hairbee")
                )
            )
    parts = urlsplit(admin_dsn)
    db_url = urlunsplit((parts.scheme, parts.netloc, f"/{db_name}", parts.query, parts.fragment))
    if db_url.startswith("postgresql://"):
        db_url = "postgresql+psycopg://" + db_url[len("postgresql://") :]
    return db_url


def wait_up(url: str, timeout: float = 35.0) -> None:
    """等待本地测试服务就绪；仅允许 http 回环地址，禁止重定向跟随。"""
    parts = urlsplit(url)
    if parts.scheme != "http" or parts.hostname not in ("127.0.0.1", "localhost"):
        raise ValueError(f"wait_up only allows loopback, got: {url}")
    deadline = time.monotonic() + timeout
    last = ""
    while time.monotonic() < deadline:
        try:
            r = httpx.get(url, timeout=2.0, follow_redirects=False)
            if r.status_code < 500:
                return
            last = f"HTTP {r.status_code}"
        except Exception as exc:  # noqa: BLE001
            last = f"{type(exc).__name__}: {exc}"
        time.sleep(0.25)
    raise RuntimeError(f"服务未在 {timeout}s 内就绪：{url} ({last})")


def start_process(name: str, args: list[str], env: dict[str, str], log_name: str) -> subprocess.Popen:
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    # log_name is a script-internal constant; assert to prevent path escape
    assert "/" not in log_name and chr(92) not in log_name and ".." not in log_name
    safe_log_path = (LOG_DIR / log_name).resolve()
    assert safe_log_path.parent == LOG_DIR.resolve()
    log_file = safe_log_path.open("w", encoding="utf-8")
    proc = subprocess.Popen(
        args,
        cwd=str(SERVICES_API),
        env=env,
        stdout=log_file,
        stderr=subprocess.STDOUT,
        text=True,
        shell=False,
    )
    proc._log_file = log_file  # type: ignore[attr-defined]
    return proc


def stop_processes(procs: list[subprocess.Popen]) -> None:
    for proc in procs:
        if proc.poll() is None:
            proc.terminate()
    for proc in procs:
        try:
            proc.wait(timeout=8)
        except subprocess.TimeoutExpired:
            proc.kill()
        log_file = getattr(proc, "_log_file", None)
        if log_file is not None:
            log_file.close()


def assert_eq(actual: Any, expected: Any, label: str) -> None:
    if actual != expected:
        raise AssertionError(f"{label}: expected={expected!r}, actual={actual!r}")


def upload_pair(client: httpx.Client, aid: str) -> None:
    for idx, view in ((41, "top"), (42, "hairline")):
        resp = client.post(
            f"/api/v1/analyses/{aid}/photos",
            params={"view_type": view},
            files={"file": (f"{view}.jpg", make_photo(idx), "image/jpeg")},
        )
        assert_eq(resp.status_code, 201, f"upload {view} status")
        assert resp.json()["photos"][-1]["quality_passed"] is True, f"{view} 应通过本地质检"


def poll_terminal(client: httpx.Client, aid: str, timeout: float = 40.0) -> tuple[dict, list[tuple[str, int]]]:
    observed: list[tuple[str, int]] = []
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        snap = client.get(f"/api/v1/analyses/{aid}").json()
        pair = (snap["state"], snap["progress"]["percent"])
        if not observed or observed[-1] != pair:
            observed.append(pair)
        if snap["state"] in ("completed", "completed_degraded", "failed"):
            return snap, observed
        time.sleep(0.08)
    raise AssertionError(f"任务未在 {timeout}s 内结束，已观察：{observed}")


def scenario_configured(configured_db: str, redis_url: str) -> dict[str, Any]:
    configured_env = os.environ.copy()
    configured_env.update(
        {
            "DATABASE_URL": configured_db,
            "REDIS_URL": redis_url,
            "REDIS_KEY_PREFIX": "hairbee-liveverify",
            "DATA_DIR": str(PROJECT_ROOT / "data" / "live_verify"),
            "DEEPSEEK_API_KEY": STUB_TEXT_KEY,
            "DEEPSEEK_MODEL": "deepseek-v4-flash",
            "DEEPSEEK_BASE_URL": f"{STUB_BASE}/v1",
            "VISION_API_KEY": STUB_VISION_KEY,
            "VISION_MODEL": "qwen-vl-max",
            "VISION_BASE_URL": f"{STUB_BASE}/v1",
            "EMBEDDING_API_KEY": STUB_EMBEDDING_KEY,
            "EMBEDDING_MODEL": "text-embedding-v3",
            "EMBEDDING_BASE_URL": f"{STUB_BASE}/v1",
        }
    )
    procs: list[subprocess.Popen] = []
    result: dict[str, Any] = {"scenario": "configured_full_chain_with_local_stub_models"}
    try:
        procs.append(
            start_process(
                "stub",
                [sys.executable, "-m", "uvicorn", "tests.ai.stub_provider_server:app", "--host", "127.0.0.1", "--port", str(STUB_PORT), "--log-level", "warning"],
                configured_env | {"STUB_DELAY_SECONDS": "0.22"},
                "stub-provider.log",
            )
        )
        procs.append(
            start_process(
                "configured-api",
                [sys.executable, "-m", "uvicorn", "app.main_ai:app", "--host", "127.0.0.1", "--port", str(CONFIGURED_PORT), "--log-level", "warning"],
                configured_env,
                "configured-api.log",
            )
        )
        wait_up(f"{STUB_BASE}/__stub__/requests")
        wait_up(f"{CONFIGURED_BASE}/api/v1/health")
        # 等 stub 延迟配置生效（/__stub__/config 显式设置，避免依赖环境变量）
        httpx.post(f"{STUB_BASE}/__stub__/config", json={"delay_seconds": 0.22}, timeout=5)

        with httpx.Client(base_url=CONFIGURED_BASE, timeout=30.0) as client:
            health = client.get("/api/v1/health").json()
            assert_eq(health["status"], "ok", "health.status")
            assert_eq(health["database"], "ok", "health.database")
            assert_eq(health["cache"], "ok", "health.cache")
            assert_eq(health["ai"]["ready"], True, "health.ai.ready")
            ai_status = client.get("/api/v1/ai/status").json()
            assert_eq(ai_status["fully_configured"], True, "ai fully_configured")

            created = client.post("/api/v1/analyses", json={"nickname": "真实接口验证"}).json()
            aid = created["id"]
            assert_eq((created["state"], created["progress"]["percent"]), ("draft", 8), "initial state/percent")
            upload_pair(client, aid)
            snap = client.get(f"/api/v1/analyses/{aid}").json()
            assert_eq(snap["state"], "photos_ready", "after upload state")
            saved = client.put(f"/api/v1/analyses/{aid}/questionnaire", json=QUESTIONNAIRE)
            assert_eq(saved.status_code, 200, "questionnaire status")
            assert_eq(saved.json()["state"], "ready", "after questionnaire state")
            started = client.post(f"/api/v1/analyses/{aid}/start")
            assert_eq(started.status_code, 202, "start status")
            assert_eq(started.json()["state"], "queued", "start state")

            final, observed = poll_terminal(client, aid)
            assert_eq(final["state"], "completed", "final state")
            assert_eq(final["progress"]["percent"], 100, "final percent")
            assert any(s in ("planning", "vision_analysis", "profile_building", "recommending", "content_generating") for s, _ in observed), f"未观察到中间态: {observed}"

            report_resp = client.get(f"/api/v1/analyses/{aid}/report")
            assert_eq(report_resp.status_code, 200, "report status")
            report = report_resp.json()
            content = report["content"]
            assert_eq(report["status"], "final", "report.status")
            assert_eq(content["retrieval"]["mode"], "embedding", "retrieval.mode")
            assert_eq(len(content["content"]["seven_day_plan"]), 7, "7 day plan")
            runs = client.get(f"/api/v1/analyses/{aid}/runs").json()["runs"]
            assert_eq([r["agent"] for r in runs], ["OrchestratorAgent", "VisionAgent", "HairProfileAgent", "RecommendationAgent", "ContentAgent"], "run order")
            calls = client.get(f"/api/v1/analyses/{aid}/ai-calls").json()["items"]
            assert_eq(len(calls), 8, "ai-call count")
            stats = client.get(f"/api/v1/ai/stats", params={"analysis_id": aid}).json()
            assert_eq(stats["totals"]["calls"], 8, "stats calls")
            assert_eq(stats["totals"]["success_calls"], 8, "stats success")
            assert_eq(stats["totals"]["cost_cny"], content["cost"]["cny"], "cost match")
            events = client.get(f"/api/v1/analyses/{aid}/events").json()["events"]
            md = client.get(f"/api/v1/analyses/{aid}/report/export", params={"format": "md"})
            assert_eq(md.status_code, 200, "md export")
            assert_eq(md.text, report["markdown"], "md export equals saved markdown")
            js = client.get(f"/api/v1/analyses/{aid}/report/export", params={"format": "json"})
            assert_eq(js.status_code, 200, "json export")
            assert_eq(client.get("/api/v1/analyses/not-exist").status_code, 404, "unknown analysis 404")
            bad_q = client.put(f"/api/v1/analyses/{aid}/questionnaire", json={"age_range": "18_24"})
            assert_eq(bad_q.status_code, 422, "invalid questionnaire 422")
            assert_eq(bad_q.json()["error"]["code"], "VALIDATION_ERROR", "error code")

            stub_requests = httpx.get(f"{STUB_BASE}/__stub__/requests", timeout=5).json()
            stub_models = sorted({r["model"] for r in stub_requests["requests"]})
            assert_eq(stub_models, ["deepseek-v4-flash", "qwen-vl-max", "text-embedding-v3"], "stub models hit")

            result.update(
                {
                    "passed": True,
                    "base_url": CONFIGURED_BASE,
                    "analysis_id": aid,
                    "observed_progress": [{"state": s, "percent": p} for s, p in observed],
                    "final_state": final["state"],
                    "final_percent": final["progress"]["percent"],
                    "report_id": report["id"],
                    "report_status": report["status"],
                    "report_version": report["version"],
                    "markdown_chars": len(report["markdown"]),
                    "seven_day_plan_days": len(content["content"]["seven_day_plan"]),
                    "agents": [{"agent": r["agent"], "status": r["status"], "latency_ms": r["latency_ms"], "model": r["model"]} for r in runs],
                    "retrieval": {"mode": content["retrieval"]["mode"], "sources": [s["id"] for s in content["retrieval"]["sources"]]},
                    "ai_calls": {"count": len(calls), "success": sum(1 for c in calls if c["status"] == "success"), "total_tokens": stats["totals"]["total_tokens"], "cost_cny": stats["totals"]["cost_cny"]},
                    "state_events": [f"{e['from_state']}->{e['to_state']}" for e in events],
                    "stub_provider_requests": stub_requests["count"],
                    "stub_provider_models": stub_models,
                }
            )
    finally:
        stop_processes(procs)
    return result


def scenario_unconfigured(configured_db: str, redis_url: str) -> dict[str, Any]:
    locked_env = os.environ.copy()
    # 显式清空密钥，防止宿主机环境泄漏；该进程不调用任何模型
    for key in (
        "DEEPSEEK_API_KEY", "DEEPSEEK_FALLBACK_API_KEY", "VISION_API_KEY", "VISION_FALLBACK_API_KEY",
        "EMBEDDING_API_KEY", "EMBEDDING_FALLBACK_API_KEY",
    ):
        locked_env[key] = ""
    locked_env.update(
        {
            "DATABASE_URL": configured_db,
            "REDIS_URL": redis_url,
            "REDIS_KEY_PREFIX": "hairbee-liveverify",
            "DATA_DIR": str(PROJECT_ROOT / "data" / "live_verify"),
        }
    )
    procs: list[subprocess.Popen] = []
    result: dict[str, Any] = {"scenario": "unconfigured_external_models_must_block"}
    try:
        procs.append(
            start_process(
                "locked-api",
                [sys.executable, "-m", "uvicorn", "app.main_ai:app", "--host", "127.0.0.1", "--port", str(LOCKED_PORT), "--log-level", "warning"],
                locked_env,
                "locked-api.log",
            )
        )
        wait_up(f"{LOCKED_BASE}/api/v1/health")
        with httpx.Client(base_url=LOCKED_BASE, timeout=20.0) as client:
            ai_status = client.get("/api/v1/ai/status").json()
            assert_eq(ai_status["ready"], False, "locked ai ready")
            assert_eq(ai_status["missing_services"], ["text", "vision"], "locked missing services")
            created = client.post("/api/v1/analyses", json={"nickname": "未配置验证"}).json()
            aid = created["id"]
            upload_pair(client, aid)
            assert_eq(client.put(f"/api/v1/analyses/{aid}/questionnaire", json=QUESTIONNAIRE).status_code, 200, "locked questionnaire")
            started = client.post(f"/api/v1/analyses/{aid}/start")
            assert_eq(started.status_code, 202, "locked start status")
            snap = started.json()
            assert_eq(snap["state"], "blocked_config", "locked state")
            assert_eq(snap["progress"]["mode"], "blocked", "locked progress mode")
            assert_eq(snap["missing_services"], ["text", "vision"], "locked missing fields")
            assert_eq(snap["report_id"], None, "locked report id must be null")
            assert_eq(snap["error_code"], "MODEL_NOT_CONFIGURED", "locked error code")
            time.sleep(0.3)
            runs = client.get(f"/api/v1/analyses/{aid}/runs").json()["runs"]
            calls = client.get(f"/api/v1/analyses/{aid}/ai-calls").json()["items"]
            stats = client.get("/api/v1/ai/stats", params={"analysis_id": aid}).json()["totals"]
            rep = client.get(f"/api/v1/analyses/{aid}/report")
            assert_eq(runs, [], "locked runs must be empty")
            assert_eq(calls, [], "locked calls must be empty")
            assert_eq(stats["calls"], 0, "locked stats calls")
            assert_eq(rep.status_code, 409, "locked report must be 409")
            assert_eq(rep.json()["error"]["code"], "REPORT_NOT_READY", "locked report error code")
            result.update(
                {
                    "passed": True,
                    "base_url": LOCKED_BASE,
                    "analysis_id": aid,
                    "final_state": snap["state"],
                    "missing_services": snap["missing_services"],
                    "missing_service_labels": snap["missing_service_labels"],
                    "progress_steps": [{"key": s["key"], "status": s["status"]} for s in snap["progress"]["steps"]],
                    "runs_count": len(runs),
                    "ai_calls_count": len(calls),
                    "report_http_status": rep.status_code,
                }
            )
    finally:
        stop_processes(procs)
    return result


def main() -> int:
    results: dict[str, Any] = {
        "executed_at": datetime.now(timezone.utc).isoformat(),
        "mode": "live_http_loopback_with_local_stub_models",
        "note": (
            "模型已配置进程使用本地 OpenAI 兼容测试桩（tests/stub_provider_server.py）验证真实 HTTP 链路；"
            "未配置进程显式清空密钥，验证 blocked_config 不伪造结果。两者都不是真实厂商模型 API。"
        ),
    }
    admin_dsn = os.environ.get("LIVE_ADMIN_DSN", "postgresql://postgres@127.0.0.1:55433/postgres")
    redis_url = os.environ.get("LIVE_REDIS_URL", "redis://127.0.0.1:6380/3")
    db_name = os.environ.get("LIVE_DB_NAME", "hairbee_live_verify")
    try:
        db_url = ensure_database(admin_dsn, db_name)
        results["database"] = {"name": db_name, "server": "PostgreSQL + pgvector (embedded local instance)"}
        results["redis_url"] = redis_url
        results["scenarios"] = {}
        results["scenarios"]["configured_full_chain"] = scenario_configured(db_url, redis_url)
        results["scenarios"]["unconfigured_blocks"] = scenario_unconfigured(db_url, redis_url)
        results["external_providers"] = {
            "deepseek_v4_flash": {"env": "DEEPSEEK_API_KEY", "configured_in_environment": bool(os.environ.get("DEEPSEEK_API_KEY")), "status": "待接入（本环境未配置真实密钥）"},
            "qwen_vl_max": {"env": "VISION_API_KEY", "configured_in_environment": bool(os.environ.get("VISION_API_KEY")), "status": "待接入（本环境未配置真实密钥）"},
            "text_embedding_v3": {"env": "EMBEDDING_API_KEY", "configured_in_environment": bool(os.environ.get("EMBEDDING_API_KEY")), "status": "待接入（本环境未配置真实密钥）"},
        }
        results["passed"] = all(s["passed"] for s in results["scenarios"].values())
    except Exception as exc:  # noqa: BLE001
        results["passed"] = False
        results["error"] = f"{type(exc).__name__}: {exc}"
        results.setdefault("scenarios", {})
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUT_PATH.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"passed": results.get("passed"), "error": results.get("error"), "output": str(OUT_PATH)}, ensure_ascii=False))
    for name, item in results.get("scenarios", {}).items():
        print(f"[{name}] passed={item.get('passed')} state={item.get('final_state')} observed={item.get('observed_progress')}")
    return 0 if results.get("passed") else 1


if __name__ == "__main__":
    sys.exit(main())
