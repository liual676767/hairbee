import fs from "node:fs";
import path from "node:path";

const EDGE = "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe";
const BASE = "http://127.0.0.1:5303";

let pw;
try {
  pw = await import("playwright-core");
} catch (e) {
  pw = await import("../../../apps/web/node_modules/playwright-core/index.mjs");
}

const browser = await pw.chromium.launch({ executablePath: EDGE, headless: true });
const ctx = await browser.newContext({ viewport: { width: 390, height: 844 }, deviceScaleFactor: 2, isMobile: true, hasTouch: true });
const page = await ctx.newPage();
page.on("console", (m) => { if (m.type() === "error") console.log("CONSOLE-ERR", m.text().slice(0, 200)); });
page.on("pageerror", (e) => console.log("PAGEERR", e.message.slice(0, 200)));

await page.goto(`${BASE}/#/pages/recommend/index`, { waitUntil: "domcontentloaded", timeout: 30000 });
await page.waitForTimeout(4500);

const info = await page.evaluate(() => {
  const scrollers = [];
  document.querySelectorAll("body, body *").forEach((el) => {
    const s = getComputedStyle(el);
    if (["auto", "scroll"].includes(s.overflowY) && el.scrollHeight > el.clientHeight + 20) {
      scrollers.push({ tag: el.tagName.toLowerCase(), cls: String(el.className || "").slice(0, 40), sh: el.scrollHeight, ch: el.clientHeight });
    }
  });
  const fixedBottom = [];
  document.querySelectorAll("body *").forEach((el) => {
    const s = getComputedStyle(el);
    if ((s.position === "fixed" || s.position === "sticky") && el.getBoundingClientRect().height > 4) {
      const r = el.getBoundingClientRect();
      fixedBottom.push({ tag: el.tagName.toLowerCase(), cls: String(el.className || "").slice(0, 40), pos: s.position, top: Math.round(r.top), bottom: Math.round(r.bottom), h: Math.round(r.height) });
    }
  });
  return {
    docSH: document.documentElement.scrollHeight,
    docCH: document.documentElement.clientHeight,
    bodySH: document.body.scrollHeight,
    scrollers: scrollers.slice(0, 8),
    fixed: fixedBottom.slice(0, 12),
    text: (document.body.innerText || "").replace(/\s+/g, " ").slice(0, 400)
  };
});
console.log(JSON.stringify(info, null, 2));
await page.screenshot({ path: path.resolve("docs/ui-upgrade/screenshots/_probe-top.png") });
await page.screenshot({ path: path.resolve("docs/ui-upgrade/screenshots/_probe-full.png"), fullPage: true });
await browser.close();
