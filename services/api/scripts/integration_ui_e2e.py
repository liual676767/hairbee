"""第六阶段集成：统一模式浏览器 E2E 编排器。

链路（真实浏览器 + 真实 HTTP，无 mock）
--------------------------------------
第一阶段权威认证（/api/v1/auth/register|login）
  → 身份桥接开通个人中心档案（uc_users / 积分账户 / 新客券 / 欢迎通知）
  → 第五阶段前端（22 页，VITE_AUTH_MODE=foundation，base=/user-center/）
  → /api/v1/user-center/overview 等真实接口

与 ``scripts/integration_smoke.py`` 的区别：这里跑的是**浏览器级**验证（Playwright + msedge），
并且只挂载 ``foundation,user_center`` 两个模块（不依赖第三/四阶段，也不触发第七阶段在途的 ops 启动钩子）。

安全边界
--------
- 使用独立库（默认 ``hairbee_v1_ui_e2e``）与独立 Redis DB（默认 8），**不触碰开发/演示库**；
- 数据库初始化复用 ``scripts/integration_init_db.py``（幂等、只增不删，禁止 DROP/TRUNCATE/ALTER）；
- 结束后关闭本脚本启动的进程，不残留服务。

用法（在 services/api 目录）::

    .venv/Scripts/python.exe scripts/integration_ui_e2e.py
    .venv/Scripts/python.exe scripts/integration_ui_e2e.py --port 8139 --db-name hairbee_v1_ui_e2e2
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

import httpx

# Windows 控制台默认 GBK，Playwright 输出含 `›` 等字符会抛 UnicodeEncodeError；
# 统一改为 UTF-8 + replace，避免把「打印失败」误判成「测试失败」。
for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[union-attr]
    except Exception:  # pragma: no cover - 非 TextIO 时忽略
        pass

SERVICES_API = Path(__file__).resolve().parents[1]
PROJECT_ROOT = SERVICES_API.parents[1]
WEB_DIR = PROJECT_ROOT / "apps" / "web-user-center"
OUT_PATH = PROJECT_ROOT / "docs" / "verification" / "integration-ui-e2e.json"
LOG_DIR = PROJECT_ROOT / "docs" / "verification" / "logs"

BASE_DSN = os.environ.get(
    "HAIRBEE_DATABASE_URL",
    "postgresql+psycopg://hairbee:hairbee_dev@127.0.0.1:55432/hairbee_v1",
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="统一模式浏览器 E2E 编排器")
    parser.add_argument("--db-name", default="hairbee_v1_ui_e2e")
    parser.add_argument("--port", type=int, default=8138)
    parser.add_argument("--redis-db", type=int, default=8)
    parser.add_argument("--startup-timeout", type=float, default=120.0)
    parser.add_argument("--skip-init", action="store_true", help="跳过数据库初始化（库已就绪时使用）")
    parser.add_argument("--skip-build", action="store_true", help="跳过 dist-unified 构建（产物已存在时使用）")
    return parser.parse_args()


def start_process(name: str, cmd: list[str], env: dict[str, str], log_name: str, cwd: Path) -> subprocess.Popen:
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    log_file = open(LOG_DIR / log_name, "w", encoding="utf-8")
    proc = subprocess.Popen(cmd, cwd=str(cwd), env=env, stdout=log_file, stderr=subprocess.STDOUT)
    proc._log_path = LOG_DIR / log_name  # type: ignore[attr-defined]
    print(f"[start] {name}: pid={proc.pid} log={LOG_DIR / log_name}")
    return proc


def wait_up(url: str, timeout: float, proc: subprocess.Popen | None = None) -> None:
    deadline = time.monotonic() + timeout
    last_error = ""
    while time.monotonic() < deadline:
        if proc is not None and proc.poll() is not None:
            raise RuntimeError(f"服务进程提前退出（exit={proc.returncode}），日志：{getattr(proc, '_log_path', '')}")
        try:
            resp = httpx.get(url, timeout=3.0)
            if resp.status_code == 200:
                print(f"[ready] {url}")
                return
            last_error = f"status={resp.status_code}"
        except Exception as exc:  # noqa: BLE001
            last_error = f"{exc.__class__.__name__}: {exc}"
        time.sleep(0.5)
    raise RuntimeError(f"等待 {url} 超时（{timeout}s），最后错误：{last_error}")


def tail(path: Path, lines: int = 40) -> str:
    try:
        content = path.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return ""
    return "\n".join(content[-lines:])


def main() -> int:
    args = parse_args()
    dsn = BASE_DSN.rsplit("/", 1)[0] + f"/{args.db_name}"
    app_base = f"http://127.0.0.1:{args.port}"
    uc_dist = WEB_DIR / "dist-unified"
    stage2_dist = PROJECT_ROOT / "apps" / "web" / "dist"

    results: dict[str, Any] = {
        "executed_at": datetime.now(timezone.utc).isoformat(),
        "mode": "unified_entrypoint_browser_e2e",
        "note": "真实浏览器（msedge）+ 真实 HTTP；模块仅 foundation,user_center；无 mock、无 stub 模型。",
        "database": args.db_name,
        "redis_db": args.redis_db,
        "app_base": app_base,
        "app_path": "/user-center/",
    }

    env = os.environ.copy()
    env.update(
        {
            "HAIRBEE_DATABASE_URL": dsn,
            "HAIRBEE_MODULES": "foundation,user_center",
            "REDIS_URL": f"redis://127.0.0.1:56379/{args.redis_db}",
            "REDIS_KEY_PREFIX": "hairbee-ui-e2e",
            "DATA_DIR": str(PROJECT_ROOT / "data" / "integration_ui_e2e"),
            "UC_SEED_DEMO": "0",
            "HAIRBEE_UC_WEB_DIST": str(uc_dist),
            "HAIRBEE_WEB_DIST": str(stage2_dist),
        }
    )

    procs: list[subprocess.Popen] = []
    try:
        if not args.skip_build:
            print("[build] apps/web-user-center → dist-unified")
            build = subprocess.run(
                ["npm", "run", "build:unified"],
                cwd=str(WEB_DIR),
                env=env,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                shell=False,
            )
            results["build"] = {"returncode": build.returncode, "tail": (build.stdout + build.stderr)[-1500:]}
            if build.returncode != 0:
                raise RuntimeError("dist-unified 构建失败：\n" + results["build"]["tail"])

        if not uc_dist.is_dir():
            raise RuntimeError(f"缺少统一模式前端产物：{uc_dist}（请先执行 npm run build:unified）")

        if not args.skip_init:
            print(f"[init] 数据库 {args.db_name}（幂等，只增不删）")
            init = subprocess.run(
                [sys.executable, "scripts/integration_init_db.py", "--create-db"],
                cwd=str(SERVICES_API),
                env=env,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
            )
            results["init_database"] = {"returncode": init.returncode, "tail": (init.stdout + init.stderr)[-1500:]}
            if init.returncode != 0:
                raise RuntimeError("初始化 E2E 库失败：\n" + results["init_database"]["tail"])

        api = start_process(
            "unified-api",
            [
                sys.executable,
                "-m",
                "uvicorn",
                "app.main:app",
                "--host",
                "127.0.0.1",
                "--port",
                str(args.port),
                "--log-level",
                "warning",
            ],
            env,
            "integration-ui-e2e-api.log",
            SERVICES_API,
        )
        procs.append(api)
        wait_up(f"{app_base}/health/live", args.startup_timeout, api)

        npx = shutil.which("npx") or "npx"
        pw_env = env.copy()
        pw_env["HAIRBEE_UNIFIED_BASE_URL"] = app_base
        print("[e2e] npx playwright test --config playwright.unified.config.ts")
        started = time.monotonic()
        pw = subprocess.run(
            [npx, "playwright", "test", "--config", "playwright.unified.config.ts"],
            cwd=str(WEB_DIR),
            env=pw_env,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            shell=False,
        )
        results["playwright"] = {
            "returncode": pw.returncode,
            "duration_s": round(time.monotonic() - started, 1),
            "stdout_tail": pw.stdout[-4000:],
            "stderr_tail": pw.stderr[-1500:],
        }
        LOG_DIR.mkdir(parents=True, exist_ok=True)
        (LOG_DIR / "integration-ui-e2e-playwright.log").write_text(
            pw.stdout + ("\n--- stderr ---\n" + pw.stderr if pw.stderr else ""),
            encoding="utf-8",
        )
        results["passed"] = pw.returncode == 0
        print(pw.stdout[-3000:])
        if pw.returncode != 0:
            print(pw.stderr[-1500:], file=sys.stderr)
        return 0 if pw.returncode == 0 else 1
    except Exception as exc:  # noqa: BLE001
        results["passed"] = False
        results["error"] = f"{exc.__class__.__name__}: {exc}"
        print(f"[error] {results['error']}", file=sys.stderr)
        for proc in procs:
            log_path = getattr(proc, "_log_path", None)
            if log_path:
                print(f"--- {log_path} (tail) ---\n{tail(Path(log_path))}", file=sys.stderr)
        return 1
    finally:
        for proc in procs:
            if proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(timeout=10)
                except subprocess.TimeoutExpired:  # pragma: no cover
                    proc.kill()
        OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
        OUT_PATH.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"[result] {OUT_PATH}")


if __name__ == "__main__":
    raise SystemExit(main())
