import { chromium } from "playwright-core";
import fs from "node:fs";
import assert from "node:assert/strict";
const b = await chromium.launch({
  executablePath:
    process.env.QA_BROWSER ||
    "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe",
});
try {
  const p = await b.newPage({ viewport: { width: 390, height: 844 } });
  const client = await p.context().newCDPSession(p);
  const rows = [],
    errors = [];
  p.on("pageerror", (e) => errors.push(e.message));
  p.setDefaultTimeout(5000);
  await p.goto((process.env.QA_BASE || "http://127.0.0.1:49362") + "/#/home");
  for (let i = 0; i < 5; i++) {
    await p.locator(".atelier").waitFor();
    await p.waitForTimeout(850);
    await p.evaluate(() => window.scrollTo(0, 620));
    await p.waitForTimeout(100);
    await p.locator('.bee-nav [data-item="推荐"]').click();
    await p.locator(".shelf article:first-of-type").waitFor();
    await p.waitForTimeout(850);
    assert.equal(await p.locator("canvas").count(), 0);
    await client.send("HeapProfiler.collectGarbage");
    const counts = await client.send("Memory.getDOMCounters");
    const listeners = {};
    for (const expression of ["window", "document"]) {
      const { result } = await client.send("Runtime.evaluate", { expression });
      listeners[expression] = (
        await client.send("DOMDebugger.getEventListeners", {
          objectId: result.objectId,
          depth: 0,
        })
      ).listeners.length;
      await client.send("Runtime.releaseObject", { objectId: result.objectId });
    }
    await p.goBack();
    await p.locator(".atelier").waitFor();
    await p.waitForTimeout(850);
    const y = await p.evaluate(() => scrollY);
    rows.push({ ...counts, ...listeners, y });
    console.log(rows.at(-1));
  }
  assert.deepEqual(errors, []);
  assert.ok(rows.every((r) => Math.abs(r.y - 620) < 3));
  assert.ok(
    rows.at(-1).window <= rows[1].window &&
      rows.at(-1).document <= rows[1].document,
  );
  fs.writeFileSync(
    "artifacts/extra/design-v2/motion/cycles.json",
    JSON.stringify(rows, null, 2),
  );
} finally {
  await b.close();
}
