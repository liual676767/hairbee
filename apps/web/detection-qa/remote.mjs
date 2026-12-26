import { chromium } from "playwright-core";
import assert from "node:assert/strict";
const browser = await chromium.launch({ channel: "msedge" });
try {
  const p = await browser.newPage({ viewport: { width: 390, height: 844 } });
  p.setDefaultTimeout(6500);
  let attempts = 0;
  const click = (name) => p.getByRole("button", { name, exact: true }).click();
  const see = (text) => p.getByText(text, { exact: true }).first().waitFor();
  await p.addInitScript(() => {
    const delay = window.setTimeout;
    window.setTimeout = (fn, ms, ...args) =>
      delay(fn, ms === 30000 ? 850 : ms, ...args);
  });
  await p.route("**/api/v1/**", async (route) => {
    const url = route.request().url();
    if (url.endsWith("/questionnaire")) {
      const questions = await p.evaluate(
        async () =>
          (await import("/src/data/questionnaire.ts")).diagnosisQuestions,
      );
      return route.fulfill({ json: { questions } });
    }
    assert(url.endsWith("/user-center/analyses"));
    attempts++;
    if (attempts === 1) return route.abort("failed");
    if (attempts === 2) return;
    return route.fulfill({
      status: 503,
      json: { error: { code: "UNAVAILABLE", message: "测试服务暂不可用" } },
    });
  });
  await p.goto("http://127.0.0.1:49363/#/detect/quiz");
  await see("远端服务");
  for (let i = 1; i <= 8; i++) {
    await p
      .locator(".topic")
      .filter({ hasText: "0" + i })
      .waitFor();
    await p.locator(".options button").first().click();
  }
  await click("确认并开始分析");
  await see("网络连接失败，请检查网络后重试");
  await click("重试");
  await see("请求超时，请稍后重试");
  await click("重试");
  await see("测试服务暂不可用");
  assert.equal(attempts, 3);
  await p.screenshot({ path: "artifacts/extra/detection-qa/error.jpg", fullPage: true });
  await click("返回问卷");
  await see("确认并开始分析");
  console.log(
    "PASS remote intercepted network failure, accelerated timeout, retry 503, return to review",
  );
} finally {
  await browser.close();
}
