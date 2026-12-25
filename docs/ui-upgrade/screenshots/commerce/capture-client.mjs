/**
 * 第四阶段（商城 / 成分 / 顾问 / 个人中心 / 养护）client H5 截图核验脚本。
 *
 * 前置：
 *   npm --prefix apps/client run build:h5:demo
 *   用静态服务器托管 apps/client/dist/build/h5 到 127.0.0.1:5303
 *   后端 /api/v1 需可访问（演示快照来自 /demo/overview），并在 CORS_ORIGINS 中允许 127.0.0.1:5303
 *
 * 运行（在 apps/web 目录下，复用其 playwright-core）：
 *   node ../../docs/ui-upgrade/screenshots/commerce/capture-client.mjs
 *
 * 输出：320/390/430 三档 × 12 页 PNG + capture-report.json（含横向溢出与 console 错误）
 */
import { chromium } from "playwright-core";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const HERE = path.dirname(fileURLToPath(import.meta.url));
const OUT = HERE;
const BASE = process.env.CAPTURE_BASE || "http://127.0.0.1:5303";
const EDGE = process.env.CAPTURE_EDGE || "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe";

const pages = [
  { name: "recommend", hash: "/pages/recommend/index", wait: 2400 },
  { name: "product-detail", hash: "/pages/products/detail?id=demo-1", wait: 2200 },
  { name: "recommend-all", hash: "/pages/recommend/index", wait: 2400, action: "all" },
  { name: "ingredients", hash: "/pages/ingredients/index", wait: 2000 },
  { name: "ingredient-detail", hash: "/pages/ingredients/detail?id=panthenol", wait: 2000 },
  { name: "advisor", hash: "/pages/advisor/index", wait: 1800 },
  { name: "mine", hash: "/pages/mine/index", wait: 2600 },
  { name: "care-plan", hash: "/pages/care/plan", wait: 2000 },
  { name: "care-checkin", hash: "/pages/care/checkin", wait: 1800 },
  { name: "care-calendar", hash: "/pages/care/calendar", wait: 1800 },
  { name: "favorites", hash: "/pages/mine/favorites", wait: 2000 },
  { name: "settings", hash: "/pages/mine/settings", wait: 1800 }
];

const widths = [320, 390, 430];
const browser = await chromium.launch({ executablePath: EDGE, headless: true });
const report = [];

for (const width of widths) {
  const dir = path.join(OUT, String(width));
  fs.mkdirSync(dir, { recursive: true });
  // 同宽度复用一个 context：共享演示登录令牌，避免重复 /auth/demo 触发限流
  const ctx = await browser.newContext({ viewport: { width, height: 844 }, deviceScaleFactor: 2, isMobile: true, hasTouch: true });
  for (const p of pages) {
    const page = await ctx.newPage();
    const errors = [];
    page.on("console", (m) => {
      if (m.type() === "error") errors.push(m.text().slice(0, 180));
    });
    page.on("pageerror", (e) => errors.push(`pageerror ${e.message.slice(0, 180)}`));
    await page.goto(`${BASE}/#${p.hash}`, { waitUntil: "domcontentloaded", timeout: 30000 });
    await page.waitForTimeout(p.wait);
    if (p.action === "all") {
      const seg = await page.$$(".rec-seg__item");
      if (seg[1]) {
        await seg[1].click();
        await page.waitForTimeout(700);
      }
    }
    await page.evaluate(() => window.scrollTo(0, 0));
    await page.waitForTimeout(200);
    const m = await page.evaluate(() => ({
      overflow: document.documentElement.scrollWidth - document.documentElement.clientWidth,
      text: (document.body.innerText || "").replace(/\s+/g, " ").slice(0, 160)
    }));
    await page.screenshot({ path: path.join(dir, `${p.name}.png`) });
    report.push({ width, name: p.name, overflow: m.overflow, errors, text: m.text });
    await page.close();
    await new Promise((r) => setTimeout(r, 250));
  }
  await ctx.close();
}

await browser.close();
fs.writeFileSync(path.join(OUT, "capture-report.json"), JSON.stringify(report, null, 2), "utf-8");
const bad = report.filter((r) => r.overflow > 0 || r.errors.length);
console.log("captured", report.length, "bad:", bad.map((b) => `${b.width}/${b.name} o=${b.overflow} e=${b.errors.length}`));
