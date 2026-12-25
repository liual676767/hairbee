// 合并后统一截图：小程序 H5 产物 + H5 公开站，多宽度、整页 + 首屏。
// 输出到 docs/ui-upgrade/screenshots/{client,web}/<width>/<page>.png
// 用法：
//   node scripts/ui-capture.mjs client 320,375,390,430 [page1,page2]
//   node scripts/ui-capture.mjs web 320,375,390,430 [page1,page2]
// 前提：先起好静态服务
//   client: python -I -m http.server 5301 --bind 127.0.0.1   （在 apps/client/dist/build/h5）
//   web:    npm run preview                                   （在 apps/web，端口 5188）
import { chromium } from "file:///D:/hairbee-ui-wt/home/apps/web/node_modules/playwright-core/index.mjs";
import fs from "node:fs";
import path from "node:path";

const TARGET = process.argv[2] || "client";
const WIDTHS = (process.argv[3] || "320,375,390,430").split(",").map(Number);
const ONLY = process.argv[4] ? process.argv[4].split(",") : null;

const EDGE = "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe";
const ROOT = "D:/转身本/质谱/hairbee";
const OUT_ROOT = path.join(ROOT, "docs/ui-upgrade/screenshots", TARGET);

const clientPages = [
  { name: "home", url: "/#/pages/home/index" },
  { name: "detect", url: "/#/pages/detect/index" },
  { name: "questionnaire", url: "/#/pages/detect/questionnaire" },
  { name: "report", url: "/#/pages/report/index", wait: 2200 },
  { name: "recommend", url: "/#/pages/recommend/index", wait: 1800 },
  { name: "product-detail", url: "/#/pages/products/detail?id=DEMO-P-001" },
  { name: "ingredients", url: "/#/pages/ingredients/index" },
  { name: "advisor", url: "/#/pages/advisor/index" },
  { name: "mine", url: "/#/pages/mine/index", wait: 1800 },
  { name: "care-plan", url: "/#/pages/care/plan" },
  { name: "checkin", url: "/#/pages/care/checkin" },
];

const webPages = [
  { name: "home", url: "/#/home", wait: 1600 },
  { name: "products", url: "/#/products", wait: 1400 },
  { name: "product-detail", url: "/#/product/prod-001", wait: 1400 },
  { name: "ingredients", url: "/#/ingredients", wait: 1400 },
  { name: "photo", url: "/#/detect/photo" },
  { name: "quiz", url: "/#/detect/quiz" },
  { name: "analyzing", url: "/#/detect/analyzing", wait: 1800 },
  { name: "report", url: "/#/report", wait: 1800 },
  { name: "advisor", url: "/#/advisor" },
  { name: "profile", url: "/#/profile", wait: 1600 },
  { name: "checkin", url: "/#/checkin" },
  { name: "history", url: "/#/history" },
];

const BASE = TARGET === "client" ? process.env.QA_BASE || "http://127.0.0.1:5301" : process.env.QA_BASE || "http://127.0.0.1:5188";
const allPages = TARGET === "client" ? clientPages : webPages;
const pages = allPages.filter((p) => !ONLY || ONLY.includes(p.name));

const browser = await chromium.launch({ executablePath: EDGE, headless: true });
const rows = [];

for (const width of WIDTHS) {
  const outDir = path.join(OUT_ROOT, String(width));
  fs.mkdirSync(outDir, { recursive: true });

  for (const spec of pages) {
    const ctx = await browser.newContext({
      viewport: { width, height: 844 },
      deviceScaleFactor: 2,
      isMobile: true,
      hasTouch: true,
    });
    const page = await ctx.newPage();
    const errors = [];
    page.on("pageerror", (e) => errors.push(`PAGEERROR ${e.message.slice(0, 200)}`));
    page.on("console", (m) => {
      // H5 mock 站无后端，忽略资源请求失败噪音；保留脚本错误
      if (m.type() === "error" && !/ERR_CONNECTION_REFUSED|Failed to load resource/.test(m.text())) {
        errors.push(`CONSOLE ${m.text().slice(0, 200)}`);
      }
    });

    try {
      await page.goto(`${BASE}${spec.url}`, { waitUntil: "domcontentloaded", timeout: 30000 });
      await page.waitForTimeout(spec.wait || 1400);

      const metrics = await page.evaluate(() => {
        const vw = document.documentElement.clientWidth;
        const sw = document.documentElement.scrollWidth;
        const vh = document.documentElement.clientHeight;
        // 检查固定底栏是否覆盖了主要内容（纵向遮挡）
        const fixedEls = [...document.querySelectorAll("body *")].filter((el) => {
          const cs = getComputedStyle(el);
          return (cs.position === "fixed" || cs.position === "sticky") && el.getBoundingClientRect().bottom > vh - 4 && el.getBoundingClientRect().height > 40 && el.getBoundingClientRect().height < 160;
        });
        const barTop = fixedEls.length ? Math.min(...fixedEls.map((el) => el.getBoundingClientRect().top)) : null;
        // 落在底栏区间内的可交互元素（排除底栏自身后代）
        let covered = 0;
        if (barTop !== null) {
          const interactive = [...document.querySelectorAll("button, a, [role=button], uni-view[class*='item'], .quick-item, .hb-chip, .chip")];
          for (const el of interactive) {
            if (fixedEls.some((f) => f.contains(el))) continue;
            const r = el.getBoundingClientRect();
            if (r.height === 0) continue;
            if (r.top >= barTop - 2 && r.top < vh - 2) covered += 1;
          }
        }
        return { vw, sw, sh: document.documentElement.scrollHeight, barTop, covered };
      });

      await page.screenshot({ path: path.join(outDir, `${spec.name}-full.png`), fullPage: true });
      await page.screenshot({ path: path.join(outDir, `${spec.name}-viewport.png`) });
      rows.push({ width, name: spec.name, ...metrics, errors });
    } catch (err) {
      rows.push({ width, name: spec.name, error: String(err).slice(0, 200), errors });
    }
    await ctx.close();
  }
}

await browser.close();

const overflowRows = rows.filter((r) => r.sw !== undefined && r.sw - r.vw > 1);
const coveredRows = rows.filter((r) => r.covered > 0);

console.log(`=== ${TARGET}: ${rows.length} 次渲染 / ${pages.length} 页 × ${WIDTHS.length} 宽度`);
for (const r of rows) {
  const flag = r.error ? `ERROR ${r.error}` : `overflow=${r.sw - r.vw} coveredByBar=${r.covered ?? 0} err=${r.errors.length}`;
  console.log(`${String(r.width).padEnd(4)} ${r.name.padEnd(16)} ${flag}`);
  for (const e of r.errors.slice(0, 2)) console.log(`     ${e}`);
}
console.log(`\n横向溢出页数: ${overflowRows.length}`);
console.log(`底栏覆盖交互元素页数: ${coveredRows.length}`);
if (coveredRows.length) {
  console.log("被覆盖清单:");
  for (const r of coveredRows) console.log(`  ${r.width} ${r.name} covered=${r.covered}`);
}
fs.writeFileSync(path.join(OUT_ROOT, "capture-report.json"), JSON.stringify(rows, null, 2), "utf8");
