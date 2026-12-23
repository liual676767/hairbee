"""发小蜜第一阶段浏览器端到端冒烟脚本（Python Playwright）。

前置条件：
  1. 后端已启动：http://127.0.0.1:8010
  2. 用户端 H5 已启动：http://127.0.0.1:5173
  3. 管理后台已启动：http://127.0.0.1:5174
运行：
  services/api/.venv/Scripts/python.exe tests/e2e/browser_smoke.py
"""
from __future__ import annotations

import time
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]
SHOT_DIR = ROOT / "docs" / "screenshots"
SHOT_DIR.mkdir(parents=True, exist_ok=True)

H5 = "http://127.0.0.1:5173"
ADMIN = "http://127.0.0.1:5174"
ADMIN_USER = "admin"
ADMIN_PASSWORD = "HairBee@Admin2026"


def main() -> None:
    results: list[str] = []
    with sync_playwright() as p:
        browser = p.chromium.launch()
        errors: list[str] = []

        # 1. 新访客完整链路：启动 -> 引导 -> 隐私同意 -> 登录 -> 一键演示 -> 首页
        ctx = browser.new_context(viewport={"width": 375, "height": 812}, device_scale_factor=1)
        page = ctx.new_page()
        page.on("pageerror", lambda e: errors.append(str(e)[:200]))
        page.goto(H5 + "/", wait_until="networkidle", timeout=60000)
        page.wait_for_url("**/pages/onboarding/index**", timeout=20000)
        assert "/pages/onboarding/index" in page.url, f"未进入引导页: {page.url}"
        for _ in range(2):
            page.locator(".hb-btn", has_text="下一步").click()
            time.sleep(0.4)
        page.locator(".hb-btn", has_text="开始体验").click()
        page.wait_for_url("**/pages/legal/privacy-consent**", timeout=15000)
        page.locator(".privacy-check__box").click()
        page.locator(".hb-btn", has_text="同意并继续").click()
        page.wait_for_url("**/pages/auth/login**", timeout=15000)
        page.locator(".hb-btn", has_text="一键进入演示账号").click()
        page.wait_for_url("**/pages/home/index**", timeout=20000)
        time.sleep(1.5)
        assert "/pages/home/index" in page.url, f"演示登录未进入首页: {page.url}"
        assert "演示数据" in page.locator("body").inner_text()
        page.screenshot(path=str(SHOT_DIR / "e2e-home.png"))
        results.append("PASS onboarding -> privacy -> demo login -> home（显著展示“演示数据”）")

        # 2. 五栏 Tab 切换
        for label, route_part in [("推荐", "recommend"), ("检测", "detect"), ("报告", "report"), ("我的", "mine"), ("首页", "home")]:
            page.locator(".hb-tabbar__item", has_text=label).first.click()
            page.wait_for_url(f"**/pages/{route_part}/**", timeout=15000)
            time.sleep(1.0)
            assert f"/pages/{route_part}/" in page.url, f"切换 {label} 失败: {page.url}"
        results.append("PASS 五栏底部导航切换（首页/推荐/检测/报告/我的）")

        # 3. 真实接口：个人资料保存与授权列表
        page.goto(H5 + "/#/pages/mine/profile", wait_until="networkidle")
        time.sleep(2.0)
        page.locator(".hb-btn", has_text="保存个人资料").click()
        time.sleep(1.0)
        assert "个人资料已保存" in page.locator("body").inner_text()
        results.append("PASS 个人资料调用后端 PUT /users/me 保存成功")

        page.goto(H5 + "/#/pages/mine/privacy", wait_until="networkidle")
        time.sleep(2.0)
        assert "条记录" in page.locator("body").inner_text()
        results.append("PASS 隐私授权页读取后端 GET /users/me/consents 记录")
        ctx.close()

        # 4. 响应式宽度溢出检查
        checked = 0
        overflow_failures = []
        routes = ["home/index", "recommend/index", "detect/index", "report/index", "mine/index"]
        for w in [320, 360, 375, 390, 414, 430, 768]:
            c2 = browser.new_context(viewport={"width": w, "height": 812})
            pg = c2.new_page()
            for r in routes:
                pg.goto(f"{H5}/#/pages/{r}", wait_until="networkidle")
                time.sleep(0.4)
                m = pg.evaluate("({sw: document.documentElement.scrollWidth, cw: document.documentElement.clientWidth})")
                checked += 1
                if m["sw"] > m["cw"] + 1:
                    overflow_failures.append((w, r, m["sw"], m["cw"]))
            c2.close()
        assert not overflow_failures, f"存在横向溢出: {overflow_failures}"
        results.append(f"PASS 7 种宽度 x 5 个主 Tab 共 {checked} 次检查，横向溢出 0 次")

        # 5. 管理后台登录、看板、用户、系统
        actx = browser.new_context(viewport={"width": 1440, "height": 900})
        ap = actx.new_page()
        ap.on("pageerror", lambda e: errors.append(str(e)[:200]))
        ap.goto(ADMIN + "/#/login", wait_until="networkidle")
        time.sleep(1.0)
        ap.locator("input").nth(0).fill(ADMIN_USER)
        ap.locator("input").nth(1).fill(ADMIN_PASSWORD)
        ap.locator("button", has_text="登录运营管理中心").click()
        time.sleep(3.0)
        ap.wait_for_function("location.hash.includes('/dashboard') || location.hash === '#/'", timeout=15000)
        time.sleep(1.0)
        assert "今日" in ap.locator("body").inner_text() or "用户" in ap.locator("body").inner_text()
        ap.screenshot(path=str(SHOT_DIR / "e2e-admin-dashboard.png"))
        ap.locator(".el-menu-item", has_text="用户管理").click()
        time.sleep(1.5)
        ap.locator(".el-menu-item", has_text="系统信息").click()
        time.sleep(1.5)
        assert "pgvector" in ap.locator("body").inner_text().lower() or "Redis" in ap.locator("body").inner_text()
        results.append("PASS 管理后台登录 -> 真实看板 -> 用户管理 -> 系统信息")
        actx.close()
        browser.close()

    assert not errors, f"浏览器运行时错误: {errors}"
    print("\n".join(results))
    print(f"全部浏览器冒烟通过（{len(results)} 项断言组），pageerror = 0")


if __name__ == "__main__":
    main()
