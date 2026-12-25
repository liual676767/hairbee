/**
 * 第四阶段（商品商城 / AI顾问 / 个人中心）交接截图脚本。
 *
 * 目标：
 *  - client H5（uni-app 产物）：390 / 320 两档宽度，每页「首屏 + 整页 + 底部」
 *  - 同时输出溢出 / 文本折行 / 控制台错误的机器可读报告
 *
 * 用法（仓库根目录）：
 *   npm --prefix apps/client run build:h5:demo
 *   cd apps/client/dist/build/h5 && python -I -m http.server 5303 --bind 127.0.0.1 &
 *   node docs/ui-upgrade/screenshots/capture-commerce.mjs
 *
 * 说明：
 *  - 复用 apps/web 里已安装的 playwright-core（仓库根没有 playwright 依赖），
 *    所以这里按相对路径动态 import，避免为截图额外引入依赖。
 *  - 截图 PNG 被 .gitignore 忽略（docs/ui-upgrade/screenshots/** /*.png），
 *    本脚本与 capture-report.json 才是入库内容。
 */
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";

const HERE = path.dirname(fileURLToPath(import.meta.url));
const REPO = path.resolve(HERE, "../../..");
// 允许用 CAPTURE_OUT 覆盖输出目录，避免和其他并发截图任务互相覆盖同名文件
const OUT = process.env.CAPTURE_OUT ? path.resolve(process.env.CAPTURE_OUT) : path.join(HERE, "commerce");

const EDGE = "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe";
const BASE = process.env.CAPTURE_BASE || "http://127.0.0.1:5303";

async function loadPlaywright() {
  const candidates = [
    "playwright-core",
    path.join(REPO, "apps/web/node_modules/playwright-core/index.mjs"),
    path.join(REPO, "node_modules/playwright-core/index.mjs"),
  ];
  for (const spec of candidates) {
    try {
      if (spec.includes("/") || spec.includes("\\")) {
        return await import(pathToFileURL(spec).href);
      }
      return await import(spec);
    } catch {
      /* 继续尝试下一个 */
    }
  }
  throw new Error("playwright-core 未找到：请先在 apps/web 下 npm install");
}

const pages = [
  { name: "recommend", hash: "/pages/recommend/index", wait: 4000 },
  { name: "product-detail", hash: "/pages/products/detail?id=demo-1", wait: 3500 },
  { name: "ingredients", hash: "/pages/ingredients/index", wait: 2500 },
  { name: "advisor", hash: "/pages/advisor/index", wait: 2500 },
  { name: "mine", hash: "/pages/mine/index", wait: 4000 },
  { name: "care-plan", hash: "/pages/care/plan", wait: 3500 },
];

const widths = [390, 320];
const HEIGHT = 844;

/** 页面内测量：横向溢出、文本折行、固定底栏覆盖内容 */
function measure() {
  const vw = document.documentElement.clientWidth;
  const sw = document.documentElement.scrollWidth;

  const bad = [];
  document.querySelectorAll("body *").forEach((el) => {
    const r = el.getBoundingClientRect();
    if (r.width === 0 || r.height === 0) return;
    if (r.right <= vw + 0.5 && r.left >= -0.5) return;
    let parent = el.parentElement;
    while (parent && parent !== document.body) {
      const s = getComputedStyle(parent);
      if (["auto", "scroll", "hidden", "clip"].includes(s.overflowX)) return;
      parent = parent.parentElement;
    }
    bad.push(
      `${el.tagName.toLowerCase()}.${String(el.className || "").slice(0, 36)} [${Math.round(r.left)}..${Math.round(r.right)}]`
    );
  });

  const textClip = [];
  document
    .querySelectorAll("h1,h2,h3,h4,p,span,b,em,strong,small,a,button,text,uni-text,uni-view")
    .forEach((el) => {
      if (el.children.length > 0) return;
      const s = getComputedStyle(el);
      const nowrap = s.whiteSpace === "nowrap" || s.textOverflow === "ellipsis";
      if (!nowrap) return;
      if (!(el.scrollWidth > el.clientWidth + 1 && el.clientWidth > 0)) return;
      let pr = el.parentElement;
      while (pr && pr !== document.body) {
        if (["auto", "scroll"].includes(getComputedStyle(pr).overflowX)) return;
        pr = pr.parentElement;
      }
      textClip.push(
        `${el.tagName.toLowerCase()}.${String(el.className || "").slice(0, 26)} "${(el.textContent || "").trim().slice(0, 16)}" ${el.scrollWidth}>${el.clientWidth}`
      );
    });

  // 固定/粘性底栏：找出覆盖视口底部的浮层，检查正文最后一行是否被压住
  const bars = [];
  const barEls = [];
  document.querySelectorAll("body *").forEach((el) => {
    const s = getComputedStyle(el);
    if (s.position !== "fixed" && s.position !== "sticky") return;
    const r = el.getBoundingClientRect();
    if (r.height < 4 || r.width < 4) return;
    if (r.bottom < window.innerHeight - 4) return;
    // 只认「贴住视口底边」的整宽浮层，排除居中悬浮按钮等局部元素
    if (r.width < vw * 0.9) return;
    barEls.push(el);
    bars.push({
      sel: `${el.tagName.toLowerCase()}.${String(el.className || "").slice(0, 40)}`,
      top: Math.round(r.top),
      h: Math.round(r.height),
    });
  });

  // 滚到底后：正文最后一个可见元素是否被底栏压住。
  // 关键：跳过底栏内部自身的文本（它们本来就在底栏里），否则会误报。
  const occluded = [];
  if (barEls.length) {
    const maxBarTop = Math.min(...bars.map((b) => b.top));
    const inBar = (el) => barEls.some((bar) => bar === el || bar.contains(el));
    const candidates = [...document.querySelectorAll("text,uni-text,span,p,button,uni-button")].filter((el) => {
      if (el.children.length) return false;
      if (!(el.textContent || "").trim()) return false;
      if (inBar(el)) return false;
      const r = el.getBoundingClientRect();
      if (r.height <= 0 || r.width <= 0) return false;
      return r.bottom > 0 && r.top < window.innerHeight;
    });
    if (candidates.length) {
      const lowest = candidates.sort((a, b) => b.getBoundingClientRect().bottom - a.getBoundingClientRect().bottom)[0];
      const r = lowest.getBoundingClientRect();
      if (r.bottom > maxBarTop + 1) {
        occluded.push(
          `"${(lowest.textContent || "").trim().slice(0, 22)}" bottom=${Math.round(r.bottom)} 压在 barTop=${maxBarTop} 之下`
        );
      }
    }
  }

  return {
    vw,
    sw,
    overflowX: sw - vw,
    bad: [...new Set(bad)].slice(0, 8),
    textClip: [...new Set(textClip)].slice(0, 8),
    bottomBars: bars.slice(0, 6),
    occluded,
  };
}

const pw = await loadPlaywright();
const browser = await pw.chromium.launch({ executablePath: EDGE, headless: true });
fs.mkdirSync(OUT, { recursive: true });
const report = [];

for (const width of widths) {
  const dir = path.join(OUT, String(width));
  // 同一宽度只开一个 context：演示登录限流是 10 次/分钟，
  // 复用 context 让 hb_auth_v1 留在 localStorage 里，避免每页都触发 /auth/demo 被 429。
  const ctx = await browser.newContext({
    viewport: { width, height: HEIGHT },
    deviceScaleFactor: 2,
    isMobile: true,
    hasTouch: true,
  });
  const page = await ctx.newPage();

  for (const p of pages) {
    const errors = [];
    const failed = [];
    const onConsole = (m) => {
      if (m.type() === "error") errors.push(`[console] ${m.text().slice(0, 180)}`);
    };
    const onPageError = (e) => errors.push(`[pageerror] ${e.message.slice(0, 180)}`);
    const onResponse = (r) => {
      if (r.status() >= 400) failed.push(`${r.status()} ${r.url().slice(0, 120)}`);
    };
    page.on("console", onConsole);
    page.on("pageerror", onPageError);
    page.on("response", onResponse);

    // 先离开当前文档，保证改 hash 也会真正重新加载页面
    await page.goto("about:blank");
    await page.goto(`${BASE}/#${p.hash}`, { waitUntil: "domcontentloaded", timeout: 30000 });
    // 演示页需要先自动登录演示账号并拉取快照，等待内容稳定
    await page.waitForTimeout(p.wait);
    await page.evaluate(() => window.scrollTo(0, 0));
    await page.waitForTimeout(300);

    const topMetrics = await page.evaluate(measure);
    await page.screenshot({ path: path.join(dir, `${p.name}-top.png`) });
    await page.screenshot({ path: path.join(dir, `${p.name}-full.png`), fullPage: true });

    // 滚到底：验证固定底栏是否遮挡正文
    await page.evaluate(() => window.scrollTo(0, document.documentElement.scrollHeight));
    await page.waitForTimeout(400);
    const bottomMetrics = await page.evaluate(measure);
    await page.screenshot({ path: path.join(dir, `${p.name}-bottom.png`) });

    const bodyText = await page.evaluate(() => (document.body.innerText || "").replace(/\s+/g, " "));

    report.push({
      width,
      page: p.name,
      overflowX: Math.max(topMetrics.overflowX, bottomMetrics.overflowX),
      bad: [...new Set([...topMetrics.bad, ...bottomMetrics.bad])],
      textClip: [...new Set([...topMetrics.textClip, ...bottomMetrics.textClip])],
      bottomBars: bottomMetrics.bottomBars,
      occluded: bottomMetrics.occluded,
      errors: [...new Set(errors)],
      failedRequests: [...new Set(failed)],
      excerpt: bodyText.slice(0, 260),
    });

    page.off("console", onConsole);
    page.off("pageerror", onPageError);
    page.off("response", onResponse);
  }
  await ctx.close();
}

await browser.close();
fs.writeFileSync(path.join(OUT, "capture-report.json"), JSON.stringify(report, null, 2), "utf-8");

console.log("width page            overflowX bad clip occluded err failed");
for (const r of report) {
  console.log(
    `${String(r.width).padEnd(5)} ${r.page.padEnd(15)} ${String(r.overflowX).padEnd(9)} ${String(r.bad.length).padEnd(3)} ${String(r.textClip.length).padEnd(4)} ${String(r.occluded.length).padEnd(8)} ${String(r.errors.length).padEnd(3)} ${r.failedRequests.length}`
  );
  r.bad.forEach((b) => console.log(`   BAD ${b}`));
  r.textClip.forEach((b) => console.log(`   CLIP ${b}`));
  r.occluded.forEach((b) => console.log(`   OCCLUDED ${b}`));
  r.failedRequests.forEach((b) => console.log(`   HTTP ${b}`));
  r.errors.forEach((b) => console.log(`   ERR ${b}`));
}
console.log(`\n输出目录：${OUT}`);
