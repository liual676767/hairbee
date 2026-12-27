import { chromium } from "playwright-core";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
const BASE = process.env.QA_BASE || "http://127.0.0.1:49362";
const OUT = process.env.QA_OUT || "artifacts/phase2";
fs.mkdirSync(OUT, { recursive: true });
const b = await chromium.launch({
  channel: process.env.BROWSER_CHANNEL || "msedge",
});
const cases = process.env.QA_MOBILE ? [[360,800],[375,812],[390,844],[393,852],[414,896],[430,932]] : [
  [390, 844],
  [768, 1024],
  [1440, 900],
];
let failed = false;
try {
  for (const [width, height] of cases) {
    if (process.argv[2] && width !== +process.argv[2]) continue;
    const ctx = await b.newContext({
      viewport: { width, height },
      isMobile: width < 1000,
      hasTouch: width < 1000,
      reducedMotion: width === 768 ? "reduce" : "no-preference",
      locale: "zh-CN",
    });
    const p = await ctx.newPage(),
      errors = [],
      steps = [];
    const log = (...x) => console.log(width, ...x);
    p.setDefaultTimeout(18000);
    p.on("response", r => { if (r.status() >= 400) errors.push(r.status()+" "+r.url()) });
    p.on("pageerror", (e) => errors.push(e.message));
    p.on("console", (m) => {
      if (m.type() === "error") errors.push(m.text().slice(0, 150));
    });
    p.on("request", (r) => {
      if (
        /^https?:/.test(r.url()) &&
        (!r.url().startsWith(BASE + "/") || r.method() !== "GET")
      )
        errors.push("unexpected " + r.method() + " " + r.url().slice(0, 120));
    });
    await p.addInitScript(() => {
      window.metrics = { cls: 0, long: [], lcp: 0 };
      for (const type of [
        "layout-shift",
        "longtask",
        "largest-contentful-paint",
      ])
        new PerformanceObserver((list) => {
          for (const e of list.getEntries()) {
            if (type === "layout-shift" && !e.hadRecentInput)
              metrics.cls += e.value;
            if (type === "longtask") metrics.long.push(Math.round(e.duration));
            if (type === "largest-contentful-paint") metrics.lcp = e.startTime;
          }
        }).observe({ type, buffered: true });
    });
    const loc = (s) => p.locator(s).first(),
      see = (s) => loc(s).waitFor(),
      txt = (t) => p.getByText(t, { exact: true }).first(),
      click = (t) => txt(t).click(),
      wait = (ms) => p.waitForTimeout(ms);
    const nav = (t) => loc('.bee-nav [data-item="' + t + '"]').click();
    const saved = () =>
      p.evaluate(() => JSON.parse(localStorage.getItem("fxm:frontend:v2")));
    const snap = async (name, sel, delay = 480, full = true) => {
      await see(sel);
      await wait(delay);
      if (name === "12-advisor") {
        await p.evaluate(() => window.scrollTo(0, 0));
        await wait(400);
      }
      if (name === "11-favorite")
        await p.locator(".toast").first().waitFor({ state: "hidden" });
      const data = await p.evaluate(() => ({
        hash: location.hash,
        w: document.documentElement.scrollWidth,
        h: document.documentElement.scrollHeight,
      }));
      assert(data.w <= width + 1, name + JSON.stringify(data));
      if (name === "01-home" || name === "12-advisor") {
        await p.screenshot({
          path: path.join(OUT, width + "-" + name + "-full.jpg"),
          quality: 84,
          fullPage: true,
        });
        if (name === "12-advisor") {
          await loc(".msg--assistant .msg__text").evaluate((el) =>
            el.scrollIntoView({ block: "center" }),
          );
          await wait(350);
          full = false;
        }
      }
      await p.screenshot({
        path: path.join(OUT, width + "-" + name + ".jpg"),
        quality: 83,
        fullPage: full,
      });
      steps.push({ name, ...data });
      log(name, data.hash);
    };
    const quiz = async (second) => {
      if ((width === 390) !== second) {
        await loc("input[type=file]").setInputFiles(
          "src/views/detection/guide.webp",
        );
        await p.getByRole("checkbox").check();
        await snap("03-upload", ".hair-lab input[type=checkbox]");
        await click("确认并进入问卷");
      } else await click("跳过照片，仅做问卷");
      for (let i = 1; i <= 8; i++) {
        await p
          .locator(".topic")
          .filter({ hasText: "0" + i })
          .waitFor();
        if (i === 1 && !second) await snap("04-quiz", ".topic");
        await p
          .locator(".options button")
          .nth(second ? 1 : 0)
          .click();
      }
      if (!second) await snap("05-review", ".review");
      await click("确认并开始分析");
      await p.waitForURL(/analyzing/);
      if (!second)
        await snap(
          "06-analysis",
          ".lab-grid ol",
          width === 768 ? 220 : 990,
          false,
        );
      await p.waitForURL(/report\?fresh=1/, { timeout: 16000 });
      await see(".signal");
      assert.equal(await p.locator(".signal").count(), 5);
      assert.match(await loc(".cover").innerText(), /问卷规则推导/);
      const s = await saved();
      assert.equal(s.reports.length, second ? 2 : 1);
      assert.equal(s.reports[0].aiMetadata.isAiGenerated, false);
      assert.equal(s.reports[0].aiMetadata.generationMethod, "rule_engine");
      assert(!JSON.stringify(s).includes("data:image"));
      assert.deepEqual(s.quizDraft, {});
    };
    try {
      await p.goto(BASE + "/#/home");
      if (process.env.QA_ENTRY) assert.ok((await p.content()).includes(process.env.QA_ENTRY));
      await snap("01-home", ".bee-home", 1500, false);
      assert.equal(await p.locator(".returning").count(), 0);
      const perf = await p.evaluate(async () => {
        const a = [];
        let last;
        await new Promise((resolve) =>
          requestAnimationFrame(function tick(t) {
            if (last) a.push(t - last);
            last = t;
            if (a.length < 90) requestAnimationFrame(tick);
            else resolve();
          }),
        );
        a.sort((a, b) => a - b);
        return {
          ...metrics,
          frames: a.length,
          p50ms: +a[45].toFixed(2),
          p95ms: +a[85].toFixed(2),
          over50: a.filter((x) => x > 50).length,
          fcp: performance.getEntriesByName("first-contentful-paint")[0]
            ?.startTime,
          bytes: performance
            .getEntriesByType("resource")
            .reduce((n, r) => n + r.transferSize, 0),
          motion: document.documentElement.dataset.motion,
        };
      });
      fs.writeFileSync(
        path.join(OUT, width + "-performance.json"),
        JSON.stringify(perf, null, 2),
      );
      await p.getByRole("link", { name: "开始发质检测" }).first().click();
      await snap("02-photo", ".hair-lab");
      await quiz(false);
      await snap("07-report", ".cover", 850);
      const s = await saved();
      assert.equal(s.checkins.length, 0);
      assert.equal(s.favorites.length, 0);
      await loc('.journal a[href="#/products"]').click();
      await snap("08-products", ".shelf article img");
      await loc("article a").click();
      await snap("09-detail", ".angles");
      await click("加入对比");
      await loc(".folio nav a").click();
      await see("article a");
      await click("加入对比");
      await loc(".shelf .compare").click();
      await snap("10-compare", "dialog table", 550, false);
      assert.equal(await p.locator("thead th").count(), 3);
      await loc("dialog header button").click();
      await click("收藏");
      await txt("已收藏").waitFor();
      assert.equal((await saved()).favorites.length, 1);
      await snap(
        "11-favorite",
        "article .actions button[aria-pressed=true]",
        480,
        false,
      );
      await loc("article a").click();
      await click("咨询小蜜");
      await p.getByLabel("给小蜜发消息").fill("头皮出油快怎么办");
      await p.getByRole("button", { name: "发送", exact: true }).click();
      await snap("12-advisor", ".msg--assistant .msg__text", 1550);
      assert.match(await loc(".msg--assistant .msg__text").innerText(), /出油/);
      await loc(".ctx").click();
      await see(".cover");
      await nav("我的");
      await see(".personal");
      await loc(".personal .consent input").check();
      await snap("13-profile", ".personal");
      await click("21 天养护日历 →");
      const product = p.getByPlaceholder("自行填写产品名称");
      await loc(".task").click();
      await product.fill("样品 A");
      await click("完成并记录今天");
      await txt("更新今天的记录").waitFor();
      const beans = (await saved()).beans;
      await product.fill("样品 B");
      await click("更新今天的记录");
      assert.equal((await saved()).beans, beans);
      assert.equal((await saved()).checkins.length, 1);
      await p.reload();
      assert.equal(await product.inputValue(), "样品 B");
      await snap("14-checkin", ".personal");
      await loc(".checkin-links button").click();
      await snap("15-history", ".record");
      assert.equal(await p.locator(".record").count(), 1);
      await loc(".record").click();
      await see(".cover");
      await nav("首页");
      await see(".returning");
      await p.reload();
      await snap("16-return", ".returning", 1400, false);
      await loc(".returning").click();
      await see(".record");
      await loc('.archive header a[href="#/detect/photo"]').click();
      await snap("17-retest", ".hair-lab");
      await quiz(true);
      await loc('.cover a[href="#/history"]').click();
      await snap("18-trend", ".chart", 700);
      assert.equal(await p.locator(".record").count(), 2);
      await loc('.archive a[href="#/report"]').click();
      await see(".cover");
      await nav("我的");
      await see(".personal");
      await click("收藏");
      await snap("19-saved", ".fav", 550, false);
      await p.keyboard.press("Escape");
      await click("成分查询 →");
      await snap("20-ingredients", ".ing-search");
      await p.getByLabel("搜索成分").fill("泛醇");
      await see(".ing-searchhint");
      await p.getByRole("button", { name: "返回", exact: true }).click();
      await see(".personal");
      assert.deepEqual(errors, []);
      log("PASS");
    } catch (e) {
      failed = true;
      log("FAIL", String(e), p.url(), errors);
      await p
        .screenshot({ path: path.join(OUT, width + "-failure.jpg") })
        .catch(() => {});
    } finally {
      fs.writeFileSync(
        path.join(OUT, width + "-steps.json"),
        JSON.stringify({ steps, errors }, null, 2),
      );
      await ctx.close();
    }
  }
} finally {
  await b.close();
}
if (failed) process.exitCode = 1;
