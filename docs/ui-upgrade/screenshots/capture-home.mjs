// Client H5 产物截图（Agent A 自用）：320/390/430 三档宽度，首页整页 + 首屏
// 用法：node docs/ui-upgrade/screenshots/capture-home.mjs
import { chromium } from "file:///D:/hairbee-ui-wt/home/apps/web/node_modules/playwright-core/index.mjs";
import fs from "node:fs";
import path from "node:path";

const BASE = process.env.QA_BASE || "http://127.0.0.1:5301";
const EDGE = "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe";
const OUT = "D:/hairbee-ui-wt/home/docs/ui-upgrade/screenshots/home";
const widths = (process.env.QA_WIDTHS || "320,390,430").split(",").map(Number);

fs.mkdirSync(OUT, { recursive: true });

const browser = await chromium.launch({ executablePath: EDGE, headless: true });
const rows = [];

for (const width of widths) {
  const ctx = await browser.newContext({
    viewport: { width, height: 844 },
    deviceScaleFactor: 2,
    isMobile: true,
    hasTouch: true,
  });
  const page = await ctx.newPage();
  const errors = [];
  page.on("console", (m) => {
    if (m.type() === "error") errors.push(`[console] ${m.text().slice(0, 300)}`);
  });
  page.on("pageerror", (e) => errors.push(`[pageerror] ${e.message.slice(0, 300)}`));

  // 首页是第一个页面；client H5 为 hash 路由，index.html#/pages/home/index
  await page.goto(`${BASE}/index.html#/pages/home/index`, { waitUntil: "domcontentloaded", timeout: 30000 });
  await page.waitForTimeout(2600);
  await page.evaluate(() => window.scrollTo(0, 0));
  await page.waitForTimeout(300);

  const metrics = await page.evaluate(() => {
    const vw = document.documentElement.clientWidth;
    const sw = document.documentElement.scrollWidth;
    const sh = document.documentElement.scrollHeight;
    const bad = [];
    document.querySelectorAll("body *").forEach((el) => {
      const r = el.getBoundingClientRect();
      if (r.width === 0 || r.height === 0) return;
      if (r.right <= vw + 0.5 && r.left >= -0.5) return;
      let parent = el.parentElement;
      let safe = false;
      while (parent && parent !== document.body) {
        const s = getComputedStyle(parent);
        if (["auto", "scroll", "hidden", "clip"].includes(s.overflowX)) {
          safe = true;
          break;
        }
        parent = parent.parentElement;
      }
      if (!safe) bad.push(`${el.tagName.toLowerCase()}.${String(el.className || "").slice(0, 40)} [${Math.round(r.left)}..${Math.round(r.right)}]`);
    });

    // 遮挡检测：元素文本被 tabbar / 固定底栏覆盖（排除 tabbar 自身后代）
    const tabbar = document.querySelector(".hb-tabbar");
    const overlap = [];
    if (tabbar) {
      const tb = tabbar.getBoundingClientRect();
      const scroller = window.scrollY;
      document.querySelectorAll("text, h1, h2, h3, p, span").forEach((el) => {
        if (el.children.length > 0) return;
        if (tabbar.contains(el)) return;
        const txt = (el.textContent || "").trim();
        if (!txt) return;
        const r = el.getBoundingClientRect();
        if (r.width === 0 || r.height === 0) return;
        const inViewport = r.bottom > 0 && r.top < window.innerHeight;
        if (!inViewport) return;
        // 与 tabbar 垂直重叠且水平重叠，且元素「部分」露出（top 在 tabbar 之上）→ 真实裁切
        // 完全落在 tabbar 矩形内 = 被遮在固定栏下但属于「折叠线以下」，不算视觉缺陷
        if (r.bottom > tb.top + 1 && r.top < tb.bottom && r.right > tb.left && r.left < tb.right && r.top < tb.top) {
          overlap.push(`${el.tagName.toLowerCase()}.${String(el.className || "").slice(0, 30)} "${txt.slice(0, 16)}"`);
        }
      });
      overlap.push(`scrollY=${Math.round(scroller)} tabbarTop=${Math.round(tb.top)}`);
    }
    return { sw, vw, sh, bad: [...new Set(bad)].slice(0, 10), overlap: [...new Set(overlap)].slice(0, 12) };
  });

  const prefix = `client-home-${width}`;
  await page.screenshot({ path: path.join(OUT, `${prefix}-viewport.png`) });
  await page.screenshot({ path: path.join(OUT, `${prefix}-full.png`), fullPage: true });

  // 首屏文本快照（用于逐字核对主标题与按钮文案）
  const texts = await page.evaluate(() => {
    const grab = (sel) => Array.from(document.querySelectorAll(sel)).map((e) => (e.textContent || "").trim()).filter(Boolean);
    return {
      buttons: grab("button"),
      title: grab(".hero__title"),
      heading: grab(".hero__greeting"),
      hasErrorBlock: document.body.innerText.includes("无法加载") || document.body.innerText.includes("请确认后端服务已启动"),
    };
  });

  rows.push({ width, ...metrics, texts, errors });
  await ctx.close();
}

await browser.close();
fs.writeFileSync(path.join(OUT, "capture-report.json"), JSON.stringify(rows, null, 2));
for (const r of rows) {
  console.log(`${r.width}: vw=${r.vw} sw=${r.sw} sh=${r.sh} bad=${r.bad.length} overlap=${r.overlap.length} err=${r.errors.length} errorBlock=${r.texts.hasErrorBlock}`);
  console.log(`  title: ${r.texts.title.join(" | ")}`);
  console.log(`  greeting: ${r.texts.heading.join(" | ")}`);
  console.log(`  buttons: ${r.texts.buttons.join(" | ")}`);
  r.bad.forEach((b) => console.log("  BAD", b));
  r.overlap.forEach((b) => console.log("  OVERLAP", b));
  r.errors.forEach((e) => console.log("  ERR", e));
}
