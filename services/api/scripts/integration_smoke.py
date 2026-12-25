"""第六阶段集成：统一入口核心链路实跑验证（真实 HTTP + 本地模型测试桩）。

链路
----
第一阶段注册/登录（权威 JWT）
  → 创建分析任务（归属当前账号）
  → 上传 2 张照片（第三阶段本地质检）
  → 提交问卷
  → 启动多智能体分析（本地 OpenAI 兼容测试桩，非真实厂商模型）
  → 轮询到终态
  → 取报告并投影同步到第五阶段 uc_reports
  → 个人中心报告列表 / 概览可读到该报告
  → 越权与未登录访问被拒绝

重要声明
--------
模型服务是 ``tests/ai/stub_provider_server.py``（本地测试桩），**不是**真实 DeepSeek /
视觉 / Embedding 厂商 API；本脚本不伪造任何真实模型调用结果。

用法（在 services/api 目录）：
    .venv/Scripts/python.exe scripts/integration_smoke.py
"""

from __future__ import annotations

import io
import json
import math
import os
import random
import secrets
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

import httpx
from PIL import Image, ImageDraw

SERVICES_API = Path(__file__).resolve().parents[1]
PROJECT_ROOT = SERVICES_API.parents[1]
OUT_PATH = PROJECT_ROOT / "docs" / "verification" / "integration-smoke.json"
LOG_DIR = PROJECT_ROOT / "docs" / "verification" / "logs"

SMOKE_DB = "hairbee_v1_smoke"
BASE_DSN = os.environ.get(
    "HAIRBEE_DATABASE_URL", "postgresql+psycopg://hairbee:hairbee_dev@127.0.0.1:55432/hairbee_v1"
)
SMOKE_DSN = BASE_DSN.rsplit("/", 1)[0] + f"/{SMOKE_DB}"

STUB_PORT = 18291
APP_PORT = 18292
STUB_BASE = f"http://127.0.0.1:{STUB_PORT}"
APP_BASE = f"http://127.0.0.1:{APP_PORT}"

# 本地测试桩配置：密钥每次运行随机生成，地址固定回环，非真实厂商凭据
STUB_TEXT_KEY = secrets.token_hex(12)
STUB_VISION_KEY = secrets.token_hex(12)
STUB_EMBEDDING_KEY = secrets.token_hex(12)
STUB_RECO_ADMIN_TOKEN = secrets.token_hex(12)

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
    "notes": "integration smoke",
}


def make_photo(seed: int) -> bytes:
    """合成纹理照片（仅用于本地质检与接口验证，不是真实用户照片）。"""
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
        x1 = x0 + length * math.cos(angle)
        y1 = y0 + length * math.sin(angle)
        draw.line((x0, y0, x1, y1), fill=(30, 22, 18), width=rng.choice([2, 2, 3, 4]))
    out = io.BytesIO()
    img.save(out, format="JPEG")
    return out.getvalue()


def wait_up(url: str, timeout: float = 60.0) -> None:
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
        time.sleep(0.3)
    raise RuntimeError(f"服务未在 {timeout}s 内就绪：{url} ({last})")


def start_process(name: str, args: list[str], env: dict[str, str], log_name: str) -> subprocess.Popen:
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    # anti path traversal: log_name is a script-internal constant; assert no separators/.. before opening
    assert "/" not in log_name and chr(92) not in log_name and ".." not in log_name
    safe_log_path = (LOG_DIR / log_name).resolve()
    assert safe_log_path.parent == LOG_DIR.resolve()
    log_file = safe_log_path.open("w", encoding="utf-8")
    # anti command injection: fixed argument list, explicit shell=False
    proc = subprocess.Popen(args, cwd=str(SERVICES_API), env=env, stdout=log_file, stderr=subprocess.STDOUT, text=True, shell=False)
    proc._log_file = log_file  # type: ignore[attr-defined]
    proc._name = name  # type: ignore[attr-defined]
    return proc


def stop_processes(procs: list[subprocess.Popen]) -> None:
    for proc in procs:
        if proc.poll() is None:
            proc.terminate()
    for proc in procs:
        try:
            proc.wait(timeout=10)
        except subprocess.TimeoutExpired:
            proc.kill()
        log_file = getattr(proc, "_log_file", None)
        if log_file is not None:
            log_file.close()


def check(condition: bool, label: str, detail: Any = "") -> None:
    if not condition:
        raise AssertionError(f"{label} 失败 {detail}")


def init_database(env: dict[str, str]) -> dict[str, Any]:
    result = subprocess.run(
        [sys.executable, "scripts/integration_init_db.py", "--create-db"],
        cwd=str(SERVICES_API),
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if result.returncode != 0:
        raise RuntimeError(f"初始化冒烟库失败:\n{result.stdout}\n{result.stderr}")
    try:
        return json.loads(result.stdout)
    except json.JSONDecodeError:
        return {"raw": result.stdout[-2000:]}


def register(client: httpx.Client, account: str, nickname: str) -> str:
    # 冒烟测试账号密码：运行时随机生成，仅存在于本次进程内存中
    smoke_password = "Hb-" + secrets.token_urlsafe(12)
    resp = client.post(
        "/api/v1/auth/register",
        json={"account": account, "password": smoke_password, "nickname": nickname, "consent_privacy": True},
    )
    check(resp.status_code == 200, "注册", resp.text[:400])
    data = resp.json()["data"]
    return data["token"]["access_token"]


def poll_terminal(client: httpx.Client, aid: str, headers: dict[str, str], timeout: float = 90.0):
    observed: list[tuple[str, int]] = []
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        snap = client.get(f"/api/v1/user-center/analyses/{aid}", headers=headers).json()
        pair = (snap["state"], snap["progress"]["percent"])
        if not observed or observed[-1] != pair:
            observed.append(pair)
        if snap["state"] in ("completed", "completed_degraded", "failed"):
            return snap, observed
        time.sleep(0.15)
    raise AssertionError(f"任务未在 {timeout}s 内结束，已观察：{observed}")


def main() -> int:
    results: dict[str, Any] = {
        "executed_at": datetime.now(timezone.utc).isoformat(),
        "mode": "unified_entrypoint_http_loopback_with_local_stub_models",
        "note": "模型服务为本地 OpenAI 兼容测试桩（tests/ai/stub_provider_server.py），不是真实厂商 API。",
        "database": SMOKE_DB,
    }
    env = os.environ.copy()
    env.update(
        {
            "HAIRBEE_DATABASE_URL": SMOKE_DSN,
            "HAIRBEE_MODULES": "all",
            "REDIS_URL": "redis://127.0.0.1:56379/5",
            "RECO_REDIS_URL": "redis://127.0.0.1:56379/6",
            "REDIS_KEY_PREFIX": "hairbee-smoke",
            "DATA_DIR": str(PROJECT_ROOT / "data" / "integration_smoke"),
            "UC_SEED_DEMO": "0",
            "RECO_ADMIN_TOKEN": STUB_RECO_ADMIN_TOKEN,
            "RECO_EMBEDDING_PROVIDER": "local_hash",
            "DEEPSEEK_API_KEY": STUB_TEXT_KEY,
            "DEEPSEEK_MODEL": "deepseek-v4-flash",
            "DEEPSEEK_BASE_URL": f"{STUB_BASE}/v1",
            "VISION_API_KEY": STUB_VISION_KEY,
            "VISION_MODEL": "qwen-vl-max",
            "VISION_BASE_URL": f"{STUB_BASE}/v1",
            "EMBEDDING_API_KEY": STUB_EMBEDDING_KEY,
            "EMBEDDING_MODEL": "text-embedding-v3",
            "EMBEDDING_BASE_URL": f"{STUB_BASE}/v1",
            "STUB_DELAY_SECONDS": "0.2",
        }
    )

    procs: list[subprocess.Popen] = []
    try:
        results["init_database"] = init_database(env)

        procs.append(
            start_process(
                "stub",
                [sys.executable, "-m", "uvicorn", "tests.ai.stub_provider_server:app", "--host", "127.0.0.1", "--port", str(STUB_PORT), "--log-level", "warning"],
                env,
                "integration-smoke-stub.log",
            )
        )
        procs.append(
            start_process(
                "unified-api",
                [sys.executable, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", str(APP_PORT), "--log-level", "warning"],
                env,
                "integration-smoke-api.log",
            )
        )
        wait_up(f"{STUB_BASE}/__stub__/requests")
        wait_up(f"{APP_BASE}/health/live")
        httpx.post(f"{STUB_BASE}/__stub__/config", json={"delay_seconds": 0.2}, timeout=5)

        steps: dict[str, Any] = {}
        with httpx.Client(base_url=APP_BASE, timeout=60.0) as client:
            # 1) 权威认证（第一阶段）
            token_a = register(client, f"smoke-a-{int(time.time())}@hairbee.local", "冒烟用户A")
            token_b = register(client, f"smoke-b-{int(time.time())}@hairbee.local", "冒烟用户B")
            headers_a = {"Authorization": f"Bearer {token_a}"}
            headers_b = {"Authorization": f"Bearer {token_b}"}
            me = client.get("/api/v1/auth/me", headers=headers_a)
            check(me.status_code == 200, "统一 /api/v1/auth/me", me.text[:300])
            steps["auth_me"] = me.json()

            # 2) 未登录必须被拒
            unauth = client.get("/api/v1/user-center/analyses")
            check(unauth.status_code == 401, "未登录访问被拒", unauth.status_code)

            # 3) 创建分析任务（绑定账号）
            created = client.post("/api/v1/user-center/analyses", json={"nickname": "集成冒烟"}, headers=headers_a)
            check(created.status_code == 201, "创建分析任务", created.text[:400])
            aid = created.json()["id"]
            steps["created"] = {"id": aid, "state": created.json()["state"]}

            # 4) 上传照片
            for idx, view in ((41, "top"), (42, "hairline")):
                up = client.post(
                    f"/api/v1/user-center/analyses/{aid}/photos",
                    params={"view_type": view},
                    files={"file": (f"{view}.jpg", make_photo(idx), "image/jpeg")},
                    headers=headers_a,
                )
                check(up.status_code == 201, f"上传照片 {view}", up.text[:300])
                check(up.json()["photos"][-1]["quality_passed"] is True, f"{view} 质检通过")

            # 5) 问卷
            q = client.put(f"/api/v1/user-center/analyses/{aid}/questionnaire", json=QUESTIONNAIRE, headers=headers_a)
            check(q.status_code == 200, "提交问卷", q.text[:300])
            check(q.json()["state"] == "ready", "问卷后状态 ready", q.json()["state"])

            # 6) 启动 + 轮询
            started = client.post(f"/api/v1/user-center/analyses/{aid}/start", headers=headers_a)
            check(started.status_code == 202, "启动分析", started.text[:300])
            final, observed = poll_terminal(client, aid, headers_a)
            check(final["state"] == "completed", "终态 completed", final["state"])
            steps["observed_progress"] = [{"state": s, "percent": p} for s, p in observed]

            # 7) 报告 + 投影同步
            rep = client.get(f"/api/v1/user-center/analyses/{aid}/report", headers=headers_a)
            check(rep.status_code == 200, "取报告", rep.text[:400])
            body = rep.json()
            pc = body["personal_center"]
            check(pc is not None, "报告已同步到个人中心")
            check(set(pc["metrics"].keys()) == {"moisture", "elasticity", "density", "scalp_health", "shine", "frizz_control"}, "六项指标齐全", pc["metrics"])
            steps["personal_center_report"] = {
                "id": pc["id"],
                "title": pc["title"],
                "overall_score": pc["overall_score"],
                "metrics": pc["metrics"],
                "recommendations": len(pc["recommendations"]),
                "projection": body["projection"],
            }

            # 8) 个人中心列表可读
            listed = client.get("/api/v1/user-center/reports", headers=headers_a)
            check(listed.status_code == 200, "个人中心报告列表", listed.text[:300])
            ids = {item["id"] for item in listed.json()["items"]}
            check(pc["id"] in ids, "同步报告出现在个人中心列表")

            # 9) 幂等：再次取报告不新增行
            rep2 = client.get(f"/api/v1/user-center/analyses/{aid}/report", headers=headers_a)
            check(rep2.json()["personal_center"]["id"] == pc["id"], "重复同步幂等")

            # 10) 越权：另一个账号不可读
            other = client.get(f"/api/v1/user-center/analyses/{aid}", headers=headers_b)
            check(other.status_code == 404, "越权访问被拒", other.status_code)
            other_report = client.get(f"/api/v1/user-center/analyses/{aid}/report", headers=headers_b)
            check(other_report.status_code == 404, "越权读报告被拒", other_report.status_code)

            # 11) 我的列表
            mine = client.get("/api/v1/user-center/analyses", headers=headers_a)
            check(mine.status_code == 200, "我的分析列表", mine.text[:300])
            check(any(item["id"] == aid for item in mine.json()["items"]), "列表包含新任务")
            steps["my_analyses_total"] = mine.json()["total"]

            # 12) 第四阶段推荐引擎与第五阶段个人中心概览可用
            health = client.get("/health/ready")
            steps["health_ready_status"] = health.status_code
            reco_status = client.get("/api/v1/recommendation/meta/status")
            check(reco_status.status_code == 200, "推荐引擎状态接口", reco_status.text[:300])
            steps["recommendation_status"] = reco_status.json().get("data", reco_status.json())
            overview = client.get("/api/v1/user-center/overview", headers=headers_a)
            check(overview.status_code == 200, "个人中心概览", overview.text[:300])
            steps["overview"] = overview.json()

        results["steps"] = steps
        results["passed"] = True
    except Exception as exc:  # noqa: BLE001
        results["passed"] = False
        results["error"] = f"{type(exc).__name__}: {exc}"
        for proc in procs:
            log_file = getattr(proc, "_log_file", None)
            if log_file is not None:
                log_file.flush()
        tail = ""
        api_log = LOG_DIR / "integration-smoke-api.log"
        if api_log.exists():
            tail = api_log.read_text(encoding="utf-8", errors="replace")[-4000:]
        results["api_log_tail"] = tail
    finally:
        stop_processes(procs)

    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUT_PATH.write_text(json.dumps(results, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    print(json.dumps({"passed": results.get("passed"), "error": results.get("error"), "output": str(OUT_PATH)}, ensure_ascii=False))
    return 0 if results.get("passed") else 1


if __name__ == "__main__":
    sys.exit(main())
