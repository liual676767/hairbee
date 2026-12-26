import { chromium } from "playwright-core";
import fs from "node:fs";
const b = await chromium.launch({ channel: "msedge" });
const samples = [];
try {
  for (let run = 1; run <= 3; run++)
    for (const [width, height] of [
      [390, 844],
      [768, 1024],
      [1440, 900],
    ]) {
      const p = await b.newPage({
        viewport: { width, height },
        hasTouch: width < 1000,
        isMobile: width < 1000,
      });
      await p.addInitScript(() => {
        window.m = { lcp: 0, cls: 0, tasks: [] };
        for (const type of [
          "largest-contentful-paint",
          "layout-shift",
          "longtask",
        ])
          new PerformanceObserver((records) => {
            for (const e of records.getEntries()) {
              if (type === "largest-contentful-paint") m.lcp = e.startTime;
              if (type === "layout-shift" && !e.hadRecentInput)
                m.cls += e.value;
              if (type === "longtask") m.tasks.push(Math.round(e.duration));
            }
          }).observe({ type, buffered: true });
      });
      await p.goto(
        (process.env.QA_BASE || "http://127.0.0.1:49362") + "/#/home",
      );
      await p.locator(".bee-home").waitFor();
      await p.waitForTimeout(2350);
      const stats = await p.evaluate(() => ({
        ...m,
        fcp: performance.getEntriesByName("first-contentful-paint")[0]
          ?.startTime,
        mode: document.documentElement.dataset.motion,
      }));
      samples.push({ run, width, height, ...stats });
      console.log(run, width, stats);
      await p.context().close();
    }
  fs.mkdirSync("artifacts/extra", { recursive: true });
  fs.writeFileSync(
    "artifacts/extra/benchmark.json",
    JSON.stringify(samples, null, 2),
  );
} finally {
  await b.close();
}
