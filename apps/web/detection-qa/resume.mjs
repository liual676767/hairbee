import { chromium } from "playwright-core";
import assert from "node:assert/strict";
const browser = await chromium.launch({ channel: "msedge" });
try {
  const p = await browser.newPage({ viewport: { width: 390, height: 844 } });
  p.setDefaultTimeout(6500);
  await p.addInitScript(() => {
    Object.defineProperty(navigator, "hardwareConcurrency", { value: 4 });
    window.setHiddenForTest = (hidden) => {
      Object.defineProperty(document, "hidden", {
        configurable: true,
        value: hidden,
      });
      document.dispatchEvent(new Event("visibilitychange"));
    };
  });
  await p.goto((process.env.QA_BASE || "http://127.0.0.1:49362") + "/#/detect/photo");
  await p
    .locator("input[type=file]")
    .setInputFiles("src/views/detection/guide.webp");
  await p.getByRole("checkbox").check();
  await p.getByText("确认并进入问卷").click();
  for (let i = 1; i <= 8; i++) {
    await p
      .locator(".topic")
      .filter({ hasText: "0" + i })
      .waitFor();
    await p.locator(".options button").first().click();
  }
  await p.getByText("确认并开始分析").click();
  await p.getByText(/仅参考本机画质/).waitFor();
  assert.equal(
    await p.locator(".fibre").evaluate((el) => getComputedStyle(el).transform),
    "none",
  );
  await p.evaluate(() => window.setHiddenForTest(true));
  await p.waitForTimeout(1500);
  assert.equal(await p.locator("h1").innerText(), "图像特征分析");
  await p.evaluate(() => window.setHiddenForTest(false));
  await p.waitForURL(/report\?fresh=1/, { timeout: 9500 });
  assert(
    !(await p.evaluate(() =>
      JSON.stringify(localStorage).includes("data:image/webp"),
    )),
  );
  console.log(
    "PASS photo, low CPU, synthetic visibility pause/resume, report, no WebP data URL persisted",
  );
} finally {
  await browser.close();
}
