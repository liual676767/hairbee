/**
 * 检测/报告页截图核验（client H5 构建产物）
 *
 * 用法：node capture-detection.mjs [width] [height] [pages] [offline]
 *   pages    逗号分隔；用 - 表示全部
 *   offline  传 offline 时拦截全部 /api/v1/*，模拟后端不可达
 *
 * 本地后端只允许 5173–5175 来源（services/api/app/core/config.py CORS_ORIGINS），
 * 5302 预览端口会被浏览器 CORS 拦截，因此默认把 /api/v1/* 经 Node 转发，
 * 让页面拿到与真实浏览器一致的数据。这是截图环境适配，不改后端也不改前端。
 * 设 QA_NO_PROXY=1 可关闭转发。
 *
 * 输出：docs/ui-upgrade/screenshots/detection/client-<width>[-offline]/<page>-{top,full,bottom}.png
 */
import { chromium } from "playwright-core";
import fs from "node:fs";
import path from "node:path";

const BASE = process.env.QA_BASE || "http://127.0.0.1:5302";
const EDGE = "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe";
const OUT_ROOT = path.resolve("docs/ui-upgrade/screenshots/detection");
const API_ORIGIN = process.env.QA_API || "http://127.0.0.1:8010";
const USE_PROXY = process.env.QA_NO_PROXY !== "1";

const width = Number(process.argv[2] || 390);
const height = Number(process.argv[3] || 844);
const only = process.argv[4] && process.argv[4] !== "-" ? process.argv[4].split(",") : null;
const offline = process.argv[5] === "offline";

const pages = [
  { name: "detect", url: "/#/pages/detect/index", wait: 1500 },
  { name: "detect-upload-quality", url: "/#/pages/detect/upload-quality", wait: 1200 },
  { name: "questionnaire", url: "/#/pages/detect/questionnaire", wait: 1400 },
  { name: "progress", url: "/#/pages/detect/progress", wait: 1200 },
  { name: "report", url: "/#/pages/report/index", wait: 2200 },
  { name: "report-history", url: "/#/pages/report/history", wait: 1800 },
  { name: "report-trend", url: "/#/pages/report/trend", wait: 2000 },
  { name: "report-compare", url: "/#/pages/report/compare", wait: 1500 },
  { name: "report-deep-care", url: "/#/pages/report/deep-care", wait: 1500 },
  { name: "report-poster", url: "/#/pages/report/poster", wait: 1500 },
].filter((p) => !only || only.includes(p.name));

const sub = offline ? `client-${width}-offline` : `client-${width}`;
const OUT = path.join(OUT_ROOT, sub);
fs.mkdirSync(OUT, { recursive: true });

const browser = await chromium.launch({ executablePath: EDGE, headless: true });
const rows = [];

for (const p of pages) {
  const ctx = await browser.newContext({
    viewport: { width, height },
    deviceScaleFactor: 2,
    isMobile: true,
    hasTouch: true,
  });
  const page = await ctx.newPage();
  const errors = [];

  if (offline) {
    await page.route("**/api/v1/**", (route) => route.abort("failed"));
  } else if (USE_PROXY) {
    // 页面直连 http://127.0.0.1:8010/api/v1/*（构建期 API_BASE_URL），
    // 浏览器会因 CORS 白名单（仅 5173–5175）拦截，因此用 Node fetch 取真实数据后回填。
    await page.route("**/api/v1/**", async (route) => {
      const req = route.request();
      try {
        const resp = await fetch(req.url(), {
          method: req.method(),
          headers: { ...req.headers(), origin: API_ORIGIN },
          body: ["GET", "HEAD"].includes(req.method()) ? undefined : req.postData() ?? undefined,
          signal: AbortSignal.timeout(20000),
        });
        const body = Buffer.from(await resp.arrayBuffer());
        await route.fulfill({
          status: resp.status,
          headers: { ...Object.fromEntries(resp.headers.entries()), "access-control-allow-origin": "*" },
          body,
        });
      } catch {
        await route.abort("failed");
      }
    });
  }

  page.on("console", (m) => {
    if (m.type() === "error") errors.push(`[console] ${m.text().slice(0, 240)}`);
  });
  page.on("pageerror", (e) => errors.push(`[pageerror] ${e.message.slice(0, 240)}`));

  await page.goto(`${BASE}${p.url}`, { waitUntil: "domcontentloaded", timeout: 45000 });
  await page.waitForTimeout(p.wait || 1400);
  await page.evaluate(() => window.scrollTo(0, 0));
  await page.waitForTimeout(250);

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
    const textClip = [];
    document.querySelectorAll("h1,h2,h3,h4,p,span,b,em,strong,small,a,button,text").forEach((el) => {
      if (el.children.length > 0) return;
      const s = getComputedStyle(el);
      if (s.whiteSpace === "nowrap" || s.textOverflow === "ellipsis") {
        if (el.scrollWidth > el.clientWidth + 1 && el.clientWidth > 0) {
          const inScroller = (() => {
            let pr = el.parentElement;
            while (pr && pr !== document.body) {
              if (["auto", "scroll"].includes(getComputedStyle(pr).overflowX)) return true;
              pr = pr.parentElement;
            }
            return false;
          })();
          if (!inScroller) {
            textClip.push(`${el.tagName.toLowerCase()}.${String(el.className || "").slice(0, 26)} "${(el.textContent || "").trim().slice(0, 16)}" ${el.scrollWidth}>${el.clientWidth}`);
          }
        }
      }
    });
    // 关键文案检测
    const text = document.body.innerText || "";
    const checks = {
      loadingDeadlock: text.includes("正在加载演示报告"),
      demoLabel: text.includes("演示") || text.includes("规则推导"),
      emptyState: text.includes("暂时无法加载") || text.includes("重新加载"),
      noData: text.includes("暂无数据"),
    };
    return { sw, vw, sh, bad: [...new Set(bad)].slice(0, 8), textClip: [...new Set(textClip)].slice(0, 8), checks };
  });

  await page.screenshot({ path: path.join(OUT, `${p.name}-top.png`) });
  await page.screenshot({ path: path.join(OUT, `${p.name}-full.png`), fullPage: true });
  await page.evaluate(() => window.scrollTo(0, document.documentElement.scrollHeight));
  await page.waitForTimeout(320);
  await page.screenshot({ path: path.join(OUT, `${p.name}-bottom.png`) });

  rows.push({ page: p.name, width, offline, ...metrics, errors: [...errors] });
  await ctx.close();
}

fs.writeFileSync(path.join(OUT, `report-${width}${offline ? "-offline" : ""}.json`), JSON.stringify(rows, null, 2));
for (const r of rows) {
  console.log(
    `${r.page.padEnd(22)} vw=${r.vw} sw=${r.sw} sh=${r.sh} bad=${r.bad.length} clip=${r.textClip.length} err=${r.errors.length}` +
      ` deadlock=${r.checks.loadingDeadlock} demo=${r.checks.demoLabel} empty=${r.checks.emptyState}`,
  );
  r.bad.forEach((b) => console.log("  BAD", b));
  r.textClip.forEach((b) => console.log("  CLIP", b));
  r.errors.forEach((e) => console.log("  ERR", e));
}
await browser.close();
console.log(`\n输出目录：${OUT}`);
