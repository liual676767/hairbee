"""第六阶段集成：统一入口静态资源与路由优先级自检。

不连接数据库、不触发 lifespan（不进入 `with TestClient(app)`），只验证：
1. `/user-center` 子路径 SPA 挂载（第五阶段统一模式产物 dist-unified）及其 history fallback；
2. 根路径 SPA（第二阶段产物）仍可访问；
3. 未知 `api/*` 路径走统一错误信封（双形态），不会回落到 index.html。

用法：
    services/api/.venv/Scripts/python.exe scripts/integration_static_check.py
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

API_DIR = Path(__file__).resolve().parents[1]
if str(API_DIR) not in sys.path:
    sys.path.insert(0, str(API_DIR))

from fastapi.testclient import TestClient  # noqa: E402

from app.main import create_app  # noqa: E402


def main() -> int:
    app = create_app()
    client = TestClient(app)  # 注意：不使用 with，避免触发 startup 钩子

    results: list[tuple[str, bool, str]] = []

    r = client.get("/user-center/")
    results.append(("GET /user-center/", r.status_code == 200 and "html" in r.headers.get("content-type", ""), f"{r.status_code} {r.headers.get('content-type')}"))

    r = client.get("/user-center")
    results.append(("GET /user-center", r.status_code == 200, f"{r.status_code}"))

    html = client.get("/user-center/").text
    match = re.search(r'(/user-center/assets/[^"\'\s>]+)', html)
    asset = match.group(1) if match else ""
    if asset:
        r = client.get(asset)
        results.append((f"GET {asset}", r.status_code == 200, f"{r.status_code} {r.headers.get('content-type')}"))
    else:
        results.append(("dist-unified index.html 引用 /user-center/assets/*", False, "未找到资源引用（是否已执行 npm run build:unified？）"))

    r = client.get("/user-center/reports")
    results.append(("GET /user-center/reports (history fallback)", r.status_code == 200 and "html" in r.headers.get("content-type", ""), f"{r.status_code} {r.headers.get('content-type')}"))

    r = client.get("/")
    results.append(("GET / (第二阶段 SPA)", r.status_code == 200 and "html" in r.headers.get("content-type", ""), f"{r.status_code} {r.headers.get('content-type')}"))

    r = client.get("/api/v1/__not_exist__")
    body = r.json() if r.headers.get("content-type", "").startswith("application/json") else {}
    dual = isinstance(body, dict) and "code" in body and isinstance(body.get("error"), dict) and "code" in body["error"]
    results.append(("GET /api/v1/__not_exist__ → 404 双形态错误信封", r.status_code == 404 and dual, f"{r.status_code} dual={dual}"))

    ok = True
    for name, passed, detail in results:
        print(f"[{'PASS' if passed else 'FAIL'}] {name}: {detail}")
        ok = ok and passed
    print("RESULT:", "passed" if ok else "failed")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
