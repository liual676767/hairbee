// Client H5 产物截图（Agent A 自用）：320/390/430 三档宽度，首页整页 + 首屏 + 第二屏 + 底部
// 用法：
//   node docs/ui-upgrade/screenshots/capture-home.mjs                  # 默认，直连产物（演示数据可能因 CORS 失败）
//   QA_PROXY_API=1 node docs/ui-upgrade/screenshots/capture-home.mjs   # 经 Playwright 转发 /api/v1 到 8010，演示数据可加载
// 说明：产物页是 http://127.0.0.1:5301，后端 CORS 白名单不含 5301（见 services/api/app/core/config.py），
//       所以默认模式下 /meta/config、/auth/demo 会被浏览器拦下 —— 这正好覆盖「演示数据不可用」降级态。
import { chromium } from "file:///D:/hairbee-ui-wt/home/apps/web/node_modules/playwright-core/index.mjs";
import fs from "node:fs";
import path from "node:path";

const BASE = process.env.QA_BASE || "http://127.0.0.1:5301";
const API_TARGET = process.env.QA_API_TARGET || "http://127.0.0.1:8010";
const PROXY_API = process.env.QA_PROXY_API === "1";
const EDGE = "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe";
const OUT = "D:/hairbee-ui-wt/home/docs/ui-upgrade/screenshots/home";
const widths = (process.env.QA_WIDTHS || "320,390,430").split(",").map(Number);
/** 文件名后缀：演示数据加载态用 -demo，避免覆盖降级态那套基准图 */
const SUFFIX = process.env.QA_SUFFIX || "";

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

  // 可选：把跨域 /api/v1 请求转成同源（仅用于验证演示数据加载态，不改前端代码）
  if (PROXY_API) {
    await page.route("**/api/v1/**", async (route) => {
      const u = new URL(route.request().url());
      const resp = await route.fetch({ url: API_TARGET + u.pathname + u.search, headers: { ...route.request().headers(), origin: API_TARGET } });
      await route.fulfill({ response: resp });
    });
  }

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
    const graze = [];
    const belowFold = [];
    let tabbarInfo = null;
    let geo = null;
    if (tabbar) {
      const tb = tabbar.getBoundingClientRect();
      tabbarInfo = `scrollY=${Math.round(window.scrollY)} tabbarTop=${Math.round(tb.top)}`;
      // 关键几何：Hero 底边、四宫格上下沿，用于判定「四宫格是否在折线之上」
      const box = (sel) => {
        const el = document.querySelector(sel);
        if (!el) return null;
        const b = el.getBoundingClientRect();
        return { top: +b.top.toFixed(1), bottom: +b.bottom.toFixed(1), h: +b.height.toFixed(1) };
      };
      geo = {
        nav: box(".hb-nav__inner"),
        banner: box(".hb-mode-banner"),
        hero: box(".hero"),
        greeting: box(".hero__greeting"),
        title: box(".hero__title"),
        bee: box(".hero__bee"),
        actions: box(".hero__actions"),
        quick: box(".quick-grid"),
        tabbar: box(".hb-tabbar"),
        heroMinHeight: getComputedStyle(document.querySelector(".hero")).minHeight
      };
      // 首屏关键区 = Hero + 四宫格。判定原则：
      // 1) 关键区内的文本被 tabbar 压到 → overlap（真实缺陷，可修）；
      // 2) 关键区之外（折线以下、固定栏后面自然流动的下一节内容）→ belowFold（不算缺陷，
      //    用户滚动即可见；固定底栏本来就会盖住首屏下方的滚动内容）；
      // 3) 关键区内只被吃掉不到 1/3 高度 → graze（行盒下沿跨折线，肉眼无感）。
      const heroEl = document.querySelector(".hero");
      const quickEl = document.querySelector(".quick-grid");
      const keyBottom = Math.max(
        heroEl ? heroEl.getBoundingClientRect().bottom : 0,
        quickEl ? quickEl.getBoundingClientRect().bottom : 0
      );
      // 注意：不要在本块内重新声明 belowFold —— 块级 const 会遮蔽外层同名数组，
      // 回归到 return 处取到的仍是外层的空数组，导致 belowFold 恒为 []。
      document.querySelectorAll("text, h1, h2, h3, p, span").forEach((el) => {
        if (el.children.length > 0) return;
        if (tabbar.contains(el)) return;
        const txt = (el.textContent || "").trim();
        if (!txt) return;
        const r = el.getBoundingClientRect();
        if (r.width === 0 || r.height === 0) return;
        const inViewport = r.bottom > 0 && r.top < window.innerHeight;
        if (!inViewport) return;
        if (r.top >= tb.top) return; // 完全在 tabbar 之下
        const hidden = r.bottom - tb.top;
        if (hidden <= 0) return;
        const covered = hidden / r.height;
        const label = `${el.tagName.toLowerCase()}.${String(el.className || "").slice(0, 30)} "${txt.slice(0, 16)}" covered=${(covered * 100).toFixed(0)}%`;
        if (r.top >= keyBottom) {
          belowFold.push(label);
          return;
        }
        if (covered >= 1 / 3) overlap.push(label);
        else graze.push(label);
      });
    }
    return {
      sw,
      vw,
      sh,
      bad: [...new Set(bad)].slice(0, 10),
      overlap: [...new Set(overlap)].slice(0, 12),
      graze: [...new Set(graze)].slice(0, 6),
      belowFold: [...new Set(belowFold)].slice(0, 6),
      tabbarInfo,
      geo
    };
  });

  const prefix = `client-home-${width}${SUFFIX}`;
  await page.screenshot({ path: path.join(OUT, `${prefix}-viewport.png`) });
  await page.screenshot({ path: path.join(OUT, `${prefix}-full.png`), fullPage: true });

  // 第二屏：滚到四宫格顶部，验证快捷入口完整可见
  await page.evaluate(() => {
    const el = document.querySelector(".quick-grid");
    window.scrollTo(0, el.getBoundingClientRect().top + window.scrollY - 16);
  });
  await page.waitForTimeout(400);
  await page.screenshot({ path: path.join(OUT, `${prefix}-screen2.png`) });

  // 第三屏：滚到养护计划
  await page.evaluate(() => {
    const el = document.querySelector(".quick-grid");
    const r = el.getBoundingClientRect();
    window.scrollTo(0, r.top + window.scrollY + 260);
  });
  await page.waitForTimeout(400);
  await page.screenshot({ path: path.join(OUT, `${prefix}-screen3.png`) });

  // 底部：滚动到底，验证末行不被 tabbar 遮挡
  await page.evaluate(() => window.scrollTo(0, document.documentElement.scrollHeight));
  await page.waitForTimeout(400);
  const bottomCheck = await page.evaluate(() => {
    const tb = document.querySelector(".hb-tabbar").getBoundingClientRect();
    const last = document.querySelector(".home-disclaimer");
    const lb = last.getBoundingClientRect();
    return {
      tabbarTop: +tb.top.toFixed(1),
      lastLineBottom: +lb.bottom.toFixed(1),
      clear: lb.bottom <= tb.top,
      gap: +(tb.top - lb.bottom).toFixed(1),
      reachedBottom: Math.abs(window.scrollY - (document.documentElement.scrollHeight - window.innerHeight)) < 2
    };
  });
  await page.screenshot({ path: path.join(OUT, `${prefix}-bottom.png`) });
  await page.evaluate(() => window.scrollTo(0, 0));
  await page.waitForTimeout(300);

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

  rows.push({ width, ...metrics, bottomCheck, texts, errors });
  await ctx.close();
}

await browser.close();
fs.writeFileSync(path.join(OUT, `capture-report${SUFFIX}.json`), JSON.stringify(rows, null, 2));
for (const r of rows) {
  console.log(`${r.width}: vw=${r.vw} sw=${r.sw} sh=${r.sh} bad=${r.bad.length} overlap=${r.overlap.length} err=${r.errors.length} errorBlock=${r.texts.hasErrorBlock}`);
  console.log(`  tabbar: ${r.tabbarInfo}`);
  const g = r.geo;
  if (g) {
    console.log(`  hero: ${g.hero.top}..${g.hero.bottom} (min-height=${g.heroMinHeight})`);
    console.log(`  quick-grid: ${g.quick.top}..${g.quick.bottom}  tabbar: ${g.tabbar.top}..${g.tabbar.bottom}`);
    console.log(`  quick-grid clear of tabbar: ${g.quick.bottom <= g.tabbar.top}`);
    console.log(`  hero internal gaps: title-bee=${(g.bee.top - g.title.bottom).toFixed(1)} bee-actions=${(g.actions.top - g.bee.bottom).toFixed(1)}`);
    if (r.bottomCheck) {
      console.log(`  bottom: lastLine=${r.bottomCheck.lastLineBottom} tabbarTop=${r.bottomCheck.tabbarTop} clear=${r.bottomCheck.clear} gap=${r.bottomCheck.gap}px reachedBottom=${r.bottomCheck.reachedBottom}`);
    }
  }
  console.log(`  title: ${r.texts.title.join(" | ")}`);
  console.log(`  greeting: ${r.texts.heading.join(" | ")}`);
  console.log(`  buttons: ${r.texts.buttons.join(" | ")}`);
  r.bad.forEach((b) => console.log("  BAD", b));
  r.overlap.forEach((b) => console.log("  OVERLAP", b));
  (r.graze || []).forEach((b) => console.log("  GRAZE(非缺陷)", b));
  (r.belowFold || []).forEach((b) => console.log("  BELOW-FOLD(固定栏下的滚动内容)", b));
  r.errors.forEach((e) => console.log("  ERR", e));
}
