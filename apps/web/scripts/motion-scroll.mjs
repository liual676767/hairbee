import { chromium } from "playwright-core";
import assert from "node:assert/strict";
import fs from "node:fs";

const browser = await chromium.launch({
  executablePath:
    process.env.QA_BROWSER ||
    "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe",
});
try {
  const samples = [];
  for (const [width, height] of [
    [390, 844],
    [1440, 900],
  ]) {
    const page = await browser.newPage({ viewport: { width, height } });
    await page.goto(
      (process.env.QA_BASE || "http://127.0.0.1:49362") + "/#/home",
    );
    await page.locator(".atelier").waitFor();
    await page.waitForTimeout(1200);
    const stats = await page.evaluate(async () => {
      const gaps = [];
      let last = performance.now();
      for (let i = 0; i < 240; i++) {
        await new Promise(requestAnimationFrame);
        const now = performance.now();
        gaps.push(now - last);
        last = now;
        scrollTo(
          0,
          ((document.documentElement.scrollHeight - innerHeight) * i) / 239,
        );
      }
      gaps.sort((a, b) => a - b);
      // Simulate the visibility event without changing the user's desktop.
      Object.defineProperty(document, "hidden", {
        configurable: true,
        value: true,
      });
      document.dispatchEvent(new Event("visibilitychange"));
      const paused =
        document.documentElement.hasAttribute("data-paused") &&
        getComputedStyle(document.querySelector(".guide-bee"))
          .animationPlayState === "paused";
      delete document.hidden;
      document.dispatchEvent(new Event("visibilitychange"));
      return {
        p95Ms: +gaps[227].toFixed(2),
        maxMs: +gaps.at(-1).toFixed(2),
        over50: gaps.filter((n) => n > 50).length,
        paused,
        resumed: !document.documentElement.hasAttribute("data-paused"),
      };
    });
    assert(stats.paused && stats.resumed);
    samples.push({ width, height, ...stats });
    await page.close();
  }
  console.log(samples);
  fs.writeFileSync(
    "artifacts/extra/design-v2/motion/scroll.json",
    JSON.stringify(samples, null, 2),
  );
} finally {
  await browser.close();
}
