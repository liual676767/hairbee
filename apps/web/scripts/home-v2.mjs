import { chromium } from "playwright-core";
import fs from "node:fs";
import assert from "node:assert/strict";
const out = process.env.QA_OUT || "docs/qa/home";
fs.mkdirSync(out, { recursive: true });
const browser = await chromium.launch({
  executablePath:
    process.env.QA_BROWSER ||
    "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe",
  headless: true,
});
const results = [];
const url = (process.env.QA_BASE || "http://127.0.0.1:5196") + "/#/home";
try {
  for (const [width, height] of [
    [375, 812],
    [390, 844],
    [430, 932],
    [768, 1024],
    [1024, 768],
    [1440, 900],
    [1920, 1080],
  ]) {
    const mobile = width <= 430;
    const page = await browser.newPage({
      viewport: { width, height },
      isMobile: mobile,
      hasTouch: mobile,
      deviceScaleFactor: 1,
    });
    const errors = [];
    page.on("pageerror", (e) => errors.push(e.message));
    page.on("console", (m) => {
      if (m.type() === "error") errors.push(m.text());
    });
    page.setDefaultTimeout(5500);
    if (process.env.VITALS)
      await page.addInitScript({
        content:
          fs.readFileSync(process.env.VITALS, "utf8") +
          '\n;window.lab={};for(const k of ["CLS","INP","LCP"]) webVitals["on"+k](m=>lab[k]=+m.value.toFixed(4),{reportAllChanges:true});',
      });
    await page.goto(url);
    await page.locator("h1").waitFor();
    await page.waitForTimeout(1600);
    const layout = await page.evaluate(() => ({
      overflow: document.documentElement.scrollWidth - innerWidth,
      gpu: document.querySelector("canvas").width > 300,
      titleLines: Math.round(
        document.querySelector("h1").offsetHeight /
          parseFloat(getComputedStyle(document.querySelector("h1")).lineHeight),
      ),
      controls: [...document.querySelectorAll(".actions > *")].every((e) => {
        let r = e.getBoundingClientRect();
        return r.left >= 0 && r.right <= innerWidth && r.bottom < innerHeight;
      }),
      stale: /连续打卡|综合状态|上次检测|最近问卷/.test(
        document.querySelector("main").innerText,
      ),
    }));
    assert.equal(layout.overflow, 0);
    assert.equal(layout.stale, false);
    assert.equal(layout.titleLines, 1);
    assert(layout.controls);
    const fps = await page.evaluate(
      () =>
        new Promise((resolve) => {
          const start = performance.now();
          let count = 0;
          requestAnimationFrame(function tick(now) {
            count++;
            if (now - start > 1500)
              resolve(Math.round((count * 10000) / (now - start)) / 10);
            else requestAnimationFrame(tick);
          });
        }),
    );
    await page.screenshot({ path: out + "/" + width + ".png" });
    const storage = () => page.evaluate(() => JSON.stringify(localStorage));
    const before = await storage();
    await page.locator(".actions button").click();
    await page.locator("dialog[open]").waitFor();
    await page.keyboard.press("Escape");
    assert.equal(await storage(), before);
    await page.locator(".utilities button").click();
    await page.getByText("全部已读").click();
    for (const id of ["method", "selection", "tools", "privacy"]) {
      await page
        .locator("#" + id)
        .evaluate((e) => e.scrollIntoView({ block: "center" }));
      await page.waitForTimeout(350);
    }
    await page.evaluate(() =>
      Promise.all([...document.images].map((img) => img.decode())),
    );
    await page.waitForTimeout(850);
    await page.evaluate(() => window.scrollTo(0, 0));
    await page.waitForTimeout(220);
    await page.screenshot({
      path: out + "/" + width + "-full.png",
      fullPage: true,
    });
    await page.locator(".micro").click();
    assert.equal(await page.locator(".micro span").innerText(), "02");
    await page.locator(".steps button").filter({ hasText: "商品匹配" }).click();
    assert.equal(await page.locator(".micro span").innerText(), "04");
    const item = await page.locator(".choice h3").innerText();
    await page.getByLabel("下一款").click();
    assert.notEqual(item, await page.locator(".choice h3").innerText());
    await page.getByLabel("上一款").click();
    const heart = page.getByLabel("切换收藏");
    const prev = await heart.getAttribute("aria-pressed");
    await heart.click();
    await page.waitForTimeout(650);
    assert.notEqual(prev, await heart.getAttribute("aria-pressed"));
    await page.waitForTimeout(1100);
    const metrics = await page.evaluate(() => window.lab);
    await page.emulateMedia({ reducedMotion: "reduce" });
    await page.waitForTimeout(300);
    assert.equal(
      await page
        .locator(".guide-bee")
        .evaluate((e) => getComputedStyle(e).animationName),
      "none",
    );
    await page.locator(".guide-bee").click();
    await page.waitForURL("**/advisor");
    await page.waitForTimeout(550);
    assert(page.url().endsWith("/advisor"));
    await page.goto(url);
    await page.locator("h1").waitFor();
    assert.deepEqual(errors, []);
    results.push({ width, height, ...layout, fps, ...metrics, errors });
    console.log(results.at(-1));
    fs.writeFileSync(
      out + "/metrics.json",
      JSON.stringify({ browser: browser.version(), results }, null, 2),
    );
    await page.close();
  }
} finally {
  await browser.close();
}
