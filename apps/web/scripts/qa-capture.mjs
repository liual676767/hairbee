import { chromium } from "playwright-core";
import fs from "node:fs";
import path from "node:path";

const BASE = process.env.QA_BASE || "http://127.0.0.1:5188";
const EDGE = "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe";
const OUT = path.resolve("docs/qa");
const width = Number(process.argv[2] || 390);
const height = Number(process.argv[3] || 844);
const only = process.argv[4] ? process.argv[4].split(",") : null;

const pages = [
  { name: "home", url: "/#/home" },
  { name: "products", url: "/#/products" },
  { name: "product-detail", url: "/#/product/prod-001" },
  { name: "ingredients", url: "/#/ingredients" },
  { name: "photo", url: "/#/detect/photo" },
  { name: "quiz", url: "/#/detect/quiz" },
  { name: "report", url: "/#/report", wait: 1500 },
  { name: "advisor", url: "/#/advisor" },
  { name: "profile", url: "/#/profile" },
  { name: "checkin", url: "/#/checkin" },
  { name: "history", url: "/#/history" },
  { name: "analyzing", url: "/#/detect/analyzing", wait: 1500 },
].filter((p) => !only || only.includes(p.name));

fs.mkdirSync(path.join(OUT, String(width)), { recursive: true });

const browser = await chromium.launch({ executablePath: EDGE, headless: true });
const report = [];

for (const p of pages) {
  const ctx = await browser.newContext({
    viewport: { width, height },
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

  await page.goto(`${BASE}${p.url}`, { waitUntil: "domcontentloaded", timeout: 30000 });
  await page.waitForTimeout(p.wait || 1300);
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
    document.querySelectorAll("h1,h2,h3,h4,p,span,b,em,strong,small,a,button").forEach((el) => {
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
            textClip.push(`${el.tagName.toLowerCase()}.${String(el.className || "").slice(0, 30)} "${(el.textContent || "").trim().slice(0, 18)}" ${el.scrollWidth}>${el.clientWidth}`);
          }
        }
      }
    });
    return { sw, vw, sh, bad: [...new Set(bad)].slice(0, 10), textClip: [...new Set(textClip)].slice(0, 10) };
  });

  await page.screenshot({ path: path.join(OUT, String(width), `${p.name}-top.png`) });
  await page.screenshot({ path: path.join(OUT, String(width), `${p.name}-full.png`), fullPage: true });
  // 底部视口：检查固定栏是否遮挡内容
  await page.evaluate(() => window.scrollTo(0, document.documentElement.scrollHeight));
  await page.waitForTimeout(350);
  await page.screenshot({ path: path.join(OUT, String(width), `${p.name}-bottom.png`) });

  report.push({ page: p.name, ...metrics, errors: [...errors] });
  await ctx.close();
}

fs.writeFileSync(path.join(OUT, `${width}-report.json`), JSON.stringify(report, null, 2));
for (const r of report) {
  console.log(`${r.page.padEnd(15)} vw=${r.vw} sw=${r.sw} sh=${r.sh} bad=${r.bad.length} clip=${r.textClip.length} err=${r.errors.length}`);
  if (r.sw > r.vw) console.log("  OVERFLOW-X", r.sw - r.vw);
  r.bad.forEach((b) => console.log("  BAD", b));
  r.textClip.forEach((b) => console.log("  CLIP", b));
  r.errors.forEach((e) => console.log("  ERR", e));
}
await browser.close();
