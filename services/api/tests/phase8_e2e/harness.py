"""第八阶段全链路 E2E 测试基础设施。

设计原则（与真实用户操作一致）：
- 独立 PostgreSQL 库（默认 hairbee_phase8_e2e），每次运行前重建，绝不写开发库；
- 独立 Redis DB（/9），启动前 flushdb；
- 真实子进程：uvicorn app.main:app（统一入口） + tests.ai.stub_provider_server（OpenAI 兼容桩，
  明确是测试桩，不代表真实模型）；
- 测试进程只做三件事：发 HTTP、断言、直连测试库核对落库结果。
"""
from __future__ import annotations

import io
import json
import os
import random
import re
import secrets
import socket
import subprocess
import sys
import time
import traceback
from datetime import datetime
from urllib.parse import urlsplit
from pathlib import Path
from typing import Any

import httpx
import psycopg
from psycopg.rows import dict_row

API_DIR = Path(__file__).resolve().parents[2]
ROOT = API_DIR.parents[1]
DOCS_DIR = ROOT / "docs" / "phase8"
TMP_DIR = API_DIR / ".phase8_tmp"
TEST_DB_NAME = os.environ.get("PHASE8_DB_NAME", "hairbee_phase8_e2e")
TEST_REDIS_URL = os.environ.get("PHASE8_REDIS_URL", "redis://127.0.0.1:56379/9")
DATA_DIR = ROOT / "data" / "phase8_e2e"


# --------------------------------------------------------------------------- env
def load_env_file() -> dict[str, str]:
    env: dict[str, str] = {}
    path = ROOT / ".env"
    if not path.exists():
        return env
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        env[k.strip()] = v.strip()
    return env


ENV = load_env_file()


def _sync(url: str) -> str:
    for prefix in ("postgresql+asyncpg://", "postgresql+psycopg://", "postgres://"):
        if url.startswith(prefix):
            return "postgresql+psycopg://" + url[len(prefix):]
    return url


def _plain(url: str) -> str:
    return url.replace("postgresql+psycopg://", "postgresql://").replace("postgresql+asyncpg://", "postgresql://")


def _with_db(url: str, db: str) -> str:
    base, _, _tail = url.rpartition("/")
    return f"{base}/{db}"


DEV_SYNC_URL = _sync(ENV.get("HAIRBEE_DATABASE_URL") or ENV.get("DATABASE_URL") or "")
if not DEV_SYNC_URL:
    raise SystemExit("未找到 .env 中的 DATABASE_URL / HAIRBEE_DATABASE_URL")
TEST_SYNC_URL = _with_db(DEV_SYNC_URL, TEST_DB_NAME)
ADMIN_DSN = _with_db(_plain(DEV_SYNC_URL), "postgres")
RECO_ADMIN_TOKEN = ENV.get("RECO_ADMIN_TOKEN") or secrets.token_hex(16)
ADMIN_USERNAME = ENV.get("ADMIN_BOOTSTRAP_USERNAME") or "admin"
ADMIN_PASSWORD = ENV.get("ADMIN_BOOTSTRAP_PASSWORD") or ("HairBee@Test-" + secrets.token_hex(8))
# 本地测试桩密钥：每次运行随机生成，仅用于回环地址上的 OpenAI 兼容桩，不含真实凭据
STUB_TEXT_KEY = secrets.token_hex(12)
STUB_VISION_KEY = secrets.token_hex(12)
STUB_EMBEDDING_KEY = secrets.token_hex(12)
STUB_JWT_SECRET = secrets.token_hex(24)
STUB_FOUNDATION_SECRET = secrets.token_hex(24)


# --------------------------------------------------------------------------- utils
def free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def wait_http(url: str, timeout: float = 60.0, proc: subprocess.Popen | None = None) -> bool:
    """等待本地测试服务就绪；仅允许 http 回环地址。"""
    parts = urlsplit(url)
    if parts.scheme != "http" or parts.hostname not in ("127.0.0.1", "localhost"):
        raise ValueError(f"wait_http only allows loopback, got: {url}")
    deadline = time.time() + timeout
    while time.time() < deadline:
        if proc is not None and proc.poll() is not None:
            return False
        try:
            r = httpx.get(url, timeout=2.0, follow_redirects=False)
            if r.status_code < 500:
                return True
        except Exception:
            pass
        time.sleep(0.4)
    return False


def make_photo(seed: int = 1, size: tuple[int, int] = (900, 1200), fmt: str = "JPEG", dark: bool = False) -> bytes:
    """合成“发丝纹理”测试照片（非真实用户照片），用于本地质量检查。"""
    from PIL import Image, ImageDraw

    rng = random.Random(seed)
    w, h = size
    bg = (18, 14, 12) if dark else (212, 182, 158)
    img = Image.new("RGB", size, bg)
    draw = ImageDraw.Draw(img)
    if not dark:
        draw.ellipse((w * 0.14, h * 0.18, w * 0.86, h * 0.82), fill=(236, 210, 190))
        draw.ellipse((w * 0.30, h * 0.40, w * 0.70, h * 0.60), fill=(224, 193, 172))
    line_color = (30, 22, 18) if not dark else (8, 7, 7)
    for _ in range(520):
        x0 = rng.uniform(-0.1 * w, 1.1 * w)
        y0 = rng.uniform(-0.05 * h, 1.05 * h)
        length = rng.uniform(0.08 * h, 0.45 * h)
        angle = rng.uniform(-0.7, 0.7) + (0.0 if rng.random() < 0.5 else 1.57)
        x1 = x0 + length * __import__("math").cos(angle)
        y1 = y0 + length * __import__("math").sin(angle)
        draw.line((x0, y0, x1, y1), fill=line_color, width=rng.choice([2, 2, 3, 4]))
    for _ in range(180):
        cx = rng.uniform(0, w)
        cy = rng.uniform(0, h)
        r = rng.uniform(1.5, 4.5)
        c = rng.choice([(245, 232, 220), (80, 55, 40), (190, 150, 120)]) if not dark else (30, 26, 24)
        draw.ellipse((cx - r, cy - r, cx + r, cy + r), fill=c)
    out = io.BytesIO()
    img.save(out, format=fmt)
    return out.getvalue()


def default_questionnaire(**overrides: Any) -> dict[str, Any]:
    data: dict[str, Any] = {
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
        "notes": "phase8 E2E：最近熬夜较多，希望改善发根扁塌。",
    }
    data.update(overrides)
    return data


# --------------------------------------------------------------------------- database
class TestDB:
    def __init__(self) -> None:
        self.sync_url = TEST_SYNC_URL
        self.plain = _plain(TEST_SYNC_URL)

    def admin_exec(self, sql: str) -> None:
        with psycopg.connect(ADMIN_DSN, autocommit=True) as conn:
            conn.execute(sql)

    def recreate(self) -> None:
        ident = '"' + TEST_DB_NAME.replace('"', '""') + '"'
        self.admin_exec(
            f"SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE datname = '{TEST_DB_NAME}' AND pid <> pg_backend_pid()"
        )
        self.admin_exec(f"DROP DATABASE IF EXISTS {ident}")
        self.admin_exec(f"CREATE DATABASE {ident}")

    def init_schema(self, env: dict[str, str]) -> str:
        proc = subprocess.run(
            [sys.executable, "scripts/integration_init_db.py", "--create-db"],
            cwd=str(API_DIR),
            env=env,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=300,
        )
        (TMP_DIR / "init_db.log").write_text(proc.stdout + "\n" + proc.stderr, encoding="utf-8")
        if proc.returncode != 0:
            raise RuntimeError(f"integration_init_db 失败 rc={proc.returncode}: {proc.stderr[-800:]}")
        return proc.stdout

    def query(self, sql: str, params: tuple | list | dict | None = None) -> list[dict[str, Any]]:
        with psycopg.connect(self.plain, row_factory=dict_row) as conn:
            cur = conn.execute(sql, params or ())
            if cur.description is None:
                conn.commit()
                return []
            return [dict(r) for r in cur.fetchall()]

    def one(self, sql: str, params: tuple | list | dict | None = None) -> dict[str, Any] | None:
        rows = self.query(sql, params)
        return rows[0] if rows else None

    def scalar(self, sql: str, params: tuple | list | dict | None = None) -> Any:
        row = self.one(sql, params)
        return next(iter(row.values())) if row else None

    def execute(self, sql: str, params: tuple | list | dict | None = None) -> None:
        with psycopg.connect(self.plain) as conn:
            conn.execute(sql, params or ())
            conn.commit()


# --------------------------------------------------------------------------- HTTP
class Api:
    def __init__(self, base_url: str) -> None:
        self.base_url = base_url.rstrip("/")
        self.client = httpx.Client(base_url=self.base_url, timeout=120.0, follow_redirects=False)

    def close(self) -> None:
        self.client.close()

    def request(
        self,
        method: str,
        path: str,
        *,
        token: str | None = None,
        json_body: Any = None,
        headers: dict[str, str] | None = None,
        files: Any = None,
        data: Any = None,
        params: Any = None,
    ) -> httpx.Response:
        h = dict(headers or {})
        if token:
            h["Authorization"] = f"Bearer {token}"
        return self.client.request(method, path, json=json_body, headers=h, files=files, data=data, params=params)

    def call(self, method: str, path: str, **kw: Any) -> tuple[int, Any, httpx.Response]:
        try:
            r = self.request(method, path, **kw)
        except Exception as exc:  # noqa: BLE001
            return 0, {"_transport_error": repr(exc)}, None  # type: ignore[return-value]
        try:
            payload = r.json()
        except Exception:
            payload = r.text
        return r.status_code, payload, r


def unwrap(payload: Any) -> Any:
    """统一信封 {code,message,data,...} -> data；兼容裸 JSON。"""
    if isinstance(payload, dict):
        if "data" in payload and ("code" in payload or "request_id" in payload or "success" in payload):
            return payload.get("data")
        if payload.get("success") is True and "data" in payload:
            return payload.get("data")
    return payload


def dig(obj: Any, *keys: str, default: Any = None) -> Any:
    cur = obj
    for k in keys:
        if isinstance(cur, dict) and k in cur:
            cur = cur[k]
        elif isinstance(cur, list) and k.isdigit() and int(k) < len(cur):
            cur = cur[int(k)]
        else:
            return default
    return cur


# --------------------------------------------------------------------------- recorder
class Recorder:
    """记录每一步的通过/失败与证据，并随写随存（崩溃也保留已完成结果）。"""

    def __init__(self, out_file: Path) -> None:
        self.out_file = out_file
        self.data: dict[str, Any] = {
            "started_at": datetime.now().astimezone().isoformat(timespec="seconds"),
            "environment": {},
            "chains": [],
        }
        self._chain: dict[str, Any] | None = None
        out_file.parent.mkdir(parents=True, exist_ok=True)

    # -- chain lifecycle
    def begin(self, chain_id: str, title: str, goal: str) -> dict[str, Any]:
        chain = {"id": chain_id, "title": title, "goal": goal, "steps": [], "status": "running"}
        self.data["chains"].append(chain)
        self._chain = chain
        return chain

    def step(self, name: str, ok: bool, expected: str = "", actual: str = "", evidence: Any = None) -> bool:
        assert self._chain is not None, "call begin() first"
        item: dict[str, Any] = {
            "name": name,
            "status": "pass" if ok else "fail",
            "expected": _short(expected),
            "actual": _short(actual),
        }
        if evidence is not None:
            item["evidence"] = json.loads(json.dumps(evidence, ensure_ascii=False, default=str))
        self._chain["steps"].append(item)
        self.save()
        return bool(ok)

    def skip(self, name: str, reason: str) -> bool:
        return self.step(name, False, expected="", actual=f"未执行（上游前置步骤失败）：{reason}")

    def check(self, name: str, cond: Any, expected: str = "", actual: Any = "", evidence: Any = None) -> bool:
        return self.step(name, bool(cond), expected=expected, actual=actual, evidence=evidence)

    def end(self, note: str = "") -> None:
        assert self._chain is not None
        steps = self._chain["steps"]
        failed = [s for s in steps if s["status"] != "pass"]
        self._chain["status"] = "passed" if steps and not failed else ("failed" if steps else "empty")
        self._chain["failed_count"] = len(failed)
        if note:
            self._chain["note"] = note
        self._chain = None
        self.save()

    # -- info
    def info(self, **kw: Any) -> None:
        self.data["environment"].update({k: _short(v) for k, v in kw.items()})

    def save(self) -> None:
        self.out_file.write_text(json.dumps(self.data, ensure_ascii=False, indent=2, default=str), encoding="utf-8")

    def summary(self) -> dict[str, Any]:
        chains = self.data["chains"]
        steps = [s for c in chains for s in c["steps"]]
        return {
            "chains_total": len(chains),
            "chains_passed": sum(1 for c in chains if c["status"] == "passed"),
            "steps_total": len(steps),
            "steps_passed": sum(1 for s in steps if s["status"] == "pass"),
            "steps_failed": sum(1 for s in steps if s["status"] != "pass"),
            "failed_steps": [
                {"chain": c["id"], "chain_title": c["title"], "step": s["name"], "actual": s["actual"]}
                for c in chains
                for s in c["steps"]
                if s["status"] != "pass"
            ],
        }


def _short(v: Any, limit: int = 1500) -> Any:
    if isinstance(v, str):
        return v if len(v) <= limit else v[:limit] + "…"
    return v


# --------------------------------------------------------------------------- processes
class Env:
    """启动 stub 与统一后端（真实子进程）。"""

    def __init__(self) -> None:
        self.db = TestDB()
        self.tmp = TMP_DIR
        self.tmp.mkdir(parents=True, exist_ok=True)
        self.stub_port = 0
        self.embed_port = 0
        self.embed_proc: subprocess.Popen | None = None
        self.api_port = 0
        self.api_proc: subprocess.Popen | None = None
        self.stub_proc: subprocess.Popen | None = None
        self.api: Api | None = None
        self.reusing = False

    # -- logs
    def _log(self, name: str):
        return open(self.tmp / name, "ab")

    def child_env(self) -> dict[str, str]:
        env = dict(os.environ)
        env.update(ENV)  # 先套用 .env（非敏感项为主）
        env.update(
            {
                "PYTHONIOENCODING": "utf-8",
                "PYTHONUTF8": "1",
                "HAIRBEE_DATABASE_URL": TEST_SYNC_URL,
                "DATABASE_URL": TEST_SYNC_URL,
                "RECO_DATABASE_URL": TEST_SYNC_URL,
                "UC_DATABASE_URL": TEST_SYNC_URL,
                "REDIS_URL": TEST_REDIS_URL,
                "RECO_REDIS_URL": TEST_REDIS_URL,
                "RECO_REDIS_KEY_PREFIX": "hairbee_p8",
                "REDIS_KEY_PREFIX": "hairbee_p8",
                "DATA_DIR": str(DATA_DIR),
                "UPLOAD_DIR": str(DATA_DIR / "uploads"),
                "RECO_ADMIN_TOKEN": RECO_ADMIN_TOKEN,
                "ADMIN_BOOTSTRAP_PASSWORD": ADMIN_PASSWORD,
                "ADMIN_BOOTSTRAP_USERNAME": ADMIN_USERNAME,
                "UC_SEED_DEMO": "0",
                "UC_JWT_SECRET": STUB_JWT_SECRET,
                "SECRET_KEY": STUB_FOUNDATION_SECRET,
                "DEEPSEEK_API_KEY": STUB_TEXT_KEY,
                "DEEPSEEK_BASE_URL": f"http://127.0.0.1:{self.stub_port}/v1",
                "DEEPSEEK_MODEL": "deepseek-v4-flash",
                "DEEPSEEK_TIMEOUT_SECONDS": "60",
                "DEEPSEEK_MAX_RETRIES": "1",
                "DEEPSEEK_FALLBACK_API_KEY": "",
                "DEEPSEEK_FALLBACK_BASE_URL": "",
                "DEEPSEEK_FALLBACK_MODEL": "",
                "VISION_API_KEY": STUB_VISION_KEY,
                "VISION_BASE_URL": f"http://127.0.0.1:{self.stub_port}/v1",
                "VISION_MODEL": "qwen-vl-max",
                "VISION_TIMEOUT_SECONDS": "60",
                "VISION_MAX_RETRIES": "1",
                "VISION_FALLBACK_API_KEY": "",
                "VISION_FALLBACK_BASE_URL": "",
                "VISION_FALLBACK_MODEL": "",
                "EMBEDDING_API_KEY": STUB_EMBEDDING_KEY,
                "EMBEDDING_BASE_URL": f"http://127.0.0.1:{self.stub_port}/v1",
                "EMBEDDING_MODEL": "text-embedding-v3",
                "EMBEDDING_MAX_RETRIES": "1",
                "RECO_EMBEDDING_PROVIDER": "local_hash",
                "RECO_EMBEDDING_API_KEY": STUB_EMBEDDING_KEY,
                "RECO_EMBEDDING_BASE_URL": f"http://127.0.0.1:{self.embed_port}/v1",
                "RECO_EMBEDDING_MODEL": "text-embedding-v3",
                "RECO_EMBEDDING_DIM": "1024",
                "RECO_CACHE_ENABLED": "true",
                "HAIRBEE_MODULES": "all",
                "HAIRBEE_WEB_DIST": str(ROOT / "apps" / "web" / "dist"),
            }
        )
        return env

    def start(self) -> None:
        # 可选：把测试指向已在运行的服务器（不重置库、不重启进程）
        external = os.environ.get("PHASE8_BASE_URL", "").strip()
        self.db.recreate()
        env = self.child_env()
        # 清空测试 Redis DB
        try:
            import redis as _redis

            _redis.Redis.from_url(TEST_REDIS_URL).flushdb()
        except Exception as exc:  # noqa: BLE001
            print(f"[phase8] redis flush 失败（不阻塞）: {exc!r}", file=sys.stderr)
        self.db.init_schema(env)

        self.stub_port = free_port()
        self.embed_port = free_port()
        self.api_port = free_port()
        env["DEEPSEEK_BASE_URL"] = f"http://127.0.0.1:{self.stub_port}/v1"
        env["VISION_BASE_URL"] = f"http://127.0.0.1:{self.stub_port}/v1"
        env["EMBEDDING_BASE_URL"] = f"http://127.0.0.1:{self.stub_port}/v1"
        env["RECO_EMBEDDING_BASE_URL"] = f"http://127.0.0.1:{self.embed_port}/v1"
        env["RECO_EMBEDDING_PROVIDER"] = "openai_compatible"

        stub_env = dict(env)
        stub_env["PYTHONPATH"] = str(API_DIR)
        stub_env["STUB_DELAY_SECONDS"] = os.environ.get("PHASE8_STUB_DELAY", "0.02")
        self.stub_proc = subprocess.Popen(
            [sys.executable, "-m", "uvicorn", "tests.ai.stub_provider_server:app", "--host", "127.0.0.1", "--port", str(self.stub_port), "--log-level", "warning"],
            cwd=str(API_DIR),
            env=stub_env,
            stdout=self._log("stub.log"),
            stderr=subprocess.STDOUT,
        )
        if not wait_http(f"http://127.0.0.1:{self.stub_port}/docs", timeout=45, proc=self.stub_proc):
            raise RuntimeError("stub provider 启动失败：" + (self.tmp / "stub.log").read_text(encoding="utf-8", errors="replace")[-1200:])

        embed_env = dict(env)
        embed_env["PYTHONPATH"] = str(API_DIR)
        self.embed_proc = subprocess.Popen(
            [sys.executable, "-m", "uvicorn", "tests.phase8_e2e.embed_stub:app", "--host", "127.0.0.1", "--port", str(self.embed_port), "--log-level", "warning"],
            cwd=str(API_DIR),
            env=embed_env,
            stdout=self._log("embed_stub.log"),
            stderr=subprocess.STDOUT,
        )
        if not wait_http(f"http://127.0.0.1:{self.embed_port}/health", timeout=45, proc=self.embed_proc):
            raise RuntimeError("embedding stub 启动失败：" + (self.tmp / "embed_stub.log").read_text(encoding="utf-8", errors="replace")[-1200:])

        self.api_proc = subprocess.Popen(
            [sys.executable, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", str(self.api_port), "--log-level", "info"],
            cwd=str(API_DIR),
            env=env,
            stdout=self._log("api.log"),
            stderr=subprocess.STDOUT,
        )
        ok = wait_http(f"http://127.0.0.1:{self.api_port}/openapi.json", timeout=90, proc=self.api_proc)
        if not ok:
            log = (self.tmp / "api.log").read_text(encoding="utf-8", errors="replace")[-2500:]
            raise RuntimeError(f"统一后端启动失败：\n{log}")
        self.api = Api(f"http://127.0.0.1:{self.api_port}")
        if external:
            self.reusing = True

    def stop(self) -> None:
        if self.api is not None:
            self.api.close()
        for proc in (self.api_proc, self.stub_proc, self.embed_proc):
            if proc is not None and proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(timeout=10)
                except Exception:
                    proc.kill()
