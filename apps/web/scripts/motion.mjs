import { chromium } from "playwright-core";
import assert from "node:assert/strict";
import fs from "node:fs";
const out = "design-v2/motion";
fs.mkdirSync(out, { recursive: true });
const browser = await chromium.launch({
  executablePath:
    process.env.QA_BROWSER ||
    "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe",
});
const base = process.env.QA_BASE || "http://127.0.0.1:5257";
const rows = [];
try {
  for (const [width, height] of [
    [390, 844],
    [1440, 900],
    [375, 812],
    [430, 932],
    [768, 1024],
    [1024, 768],
    [1920, 1080],
    [844, 390],
  ]) {
    const touch = width <= 960;
    const page = await browser.newPage({
      viewport: { width, height },
      hasTouch: touch,
      isMobile: touch,
    });
    page.setDefaultTimeout(4000);
    const errors = [];
    page.on("pageerror", (e) => errors.push(e.message));
    page.on("console", (m) => {
      if (m.type() === "error") errors.push(m.text());
    });
    if (width === 375)
      await page.addInitScript(() =>
        Object.defineProperty(navigator, "hardwareConcurrency", { value: 2 }),
      );
    if (width === 430) await page.emulateMedia({ reducedMotion: "reduce" });
    await page.goto(base + "/#/home");
    await page.waitForSelector(".mast");
    await page.waitForTimeout(1150);
    const nav = page.locator(".bee-nav");
    assert.equal(await nav.isVisible(), touch);
    if ([375, 430].includes(width))
      assert.equal(
        await page.evaluate(() =>
          performance
            .getEntriesByType("resource")
            .some((r) => r.name.includes("fibres-")),
        ),
        false,
      );
    const capture = async (name) => {
      await page.screenshot({
        path: out + "/" + width + "-" + name + ".jpg",
        quality: 86,
      });
    };
    await capture("home");
    if (height === 390)
      assert.ok(
        await page
          .locator(".actions")
          .evaluate(
            (el) =>
              el.getBoundingClientRect().bottom <
              document.querySelector(".bee-nav").getBoundingClientRect().top,
          ),
      );
    const click = async (loc) => (touch ? loc.tap() : loc.click());
    await click(
      touch
        ? nav.locator('[data-item="推荐"]')
        : page.locator('.mast a[href*="products"]'),
    );
    await page.waitForSelector(".products-rows");
    await page.waitForTimeout(620);
    await capture("products");
    for (const [label, selector] of [
      ["推荐", ".products"],
      ["养护", ".checkin"],
      ["我的", ".profile"],
      ["检测", ".photo"],
    ]) {
      const link = nav.locator('[data-item="' + label + '"]');
      if (label !== "推荐") await click(link);
      await page.waitForSelector(".page" + selector);
      await page.waitForTimeout(480);
      assert.equal(await link.getAttribute("aria-current"), "page");
      const layout = await page.evaluate(() => {
        const bar = document.querySelector(".bee-nav").getBoundingClientRect();
        const links = [...document.querySelectorAll(".bee-link")].filter(
          (a) => a.offsetWidth,
        );
        return {
          overflow: document.documentElement.scrollWidth - innerWidth,
          links: links.length,
          hit: links.every((a) => {
            const r = a.getBoundingClientRect();
            return (
              r.height >= 44 &&
              a.contains(
                document.elementFromPoint(
                  r.x + r.width / 2,
                  r.y + r.height / 2,
                ),
              )
            );
          }),
          fixed: bar.top === 0 || bar.bottom === innerHeight,
          broken: [...document.images].filter(
            (i) => i.complete && !i.naturalWidth,
          ).length,
        };
      });
      rows.push({ width, height, label, ...layout });
      assert.deepEqual(layout, {
        overflow: 0,
        links: touch ? 5 : 6,
        hit: true,
        fixed: true,
        broken: 0,
      });
    }
    await page.goBack();
    await page.waitForSelector(".page.profile");
    await page.waitForTimeout(500);
    assert.deepEqual(errors, []);
    console.log(width, "ok");
    await page.close();
  }
  fs.writeFileSync(out + "/navigation.json", JSON.stringify(rows, null, 2));
} finally {
  await browser.close();
}
