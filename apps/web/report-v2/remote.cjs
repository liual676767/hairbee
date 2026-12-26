const { chromium } = require("playwright-core"),
  assert = require("node:assert/strict");
(async () => {
  const browser = await chromium.launch({
    executablePath:
      process.env.EDGE ||
      "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe",
  });
  try {
    const p = await browser.newPage({ reducedMotion: "reduce" });
    p.setDefaultTimeout(5000);
    const requests = [];
    await p.route("**/api/v1/**", (route) => {
      const path = new URL(route.request().url()).pathname;
      requests.push(path);
      return route.fulfill({
        json: {
          report: { id: "contract-test", created_at: "2026-01-01T00:00:00Z" },
        },
      });
    });
    await p.goto("http://127.0.0.1:5287/#/report?id=contract-test");
    await p.waitForSelector(".signal");
    assert(requests.some((x) => x.endsWith("/reports/contract-test")));
    assert.equal(
      await p.locator(".signal").filter({ hasText: "暂无法判断" }).count(),
      5,
    );
    assert.equal(await p.locator(".pick").count(), 0);
    assert.equal(
      await p
        .locator(".signal path")
        .first()
        .evaluate((el) => getComputedStyle(el).animationName),
      "none",
    );
    await p.goto("http://127.0.0.1:5287/#/report?id=other");
    await p.getByText(/这份报告已不可用/).waitFor();
    console.log(
      "PASS remote missing profile, missing products, mismatched ID, reduced motion",
    );
  } finally {
    await browser.close();
  }
})();
