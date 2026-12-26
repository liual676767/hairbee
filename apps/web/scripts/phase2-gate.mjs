import { preview } from "vite";
import { chromium } from "playwright-core";
import assert from "node:assert/strict";
const stage = Number(process.argv[2] || 5);
const server = await preview({
  preview: { port: 49361, strictPort: true, host: "127.0.0.1" },
});
const browser = await chromium.launch({ channel: "msedge" });
try {
  const p = await browser.newPage({
    viewport: { width: 390, height: 844 },
    hasTouch: true,
  });
  p.setDefaultTimeout(9000);
  const errors = [];
  p.on("pageerror", (e) => errors.push(e.message));
  const go = async (route) => p.goto("http://127.0.0.1:49361/#/" + route);
  const click = (t) => p.getByText(t, { exact: true }).first().click();
  const see = (s) => p.locator(s).first().waitFor();
  await go("home");
  await see(".bee-home");
  assert.equal(await p.locator(".returning").count(), 0);
  await p.getByRole("link", { name: "开始发质检测" }).first().click();
  await p.waitForURL(/detect\/photo/);
  await p.locator("input[type=file]").first().waitFor({ state: "attached" });
  console.log("PASS first visit, navigation and photo");
  if (stage >= 2) {
    await click("跳过照片，仅做问卷");
    for (let i = 1; i <= 8; i++) {
      await p
        .locator(".topic")
        .filter({ hasText: "0" + i })
        .waitFor();
      await p.locator(".options button").first().click();
    }
    await click("确认并开始分析");
    await p.waitForURL(/analyzing/);
    await p.waitForURL(/report\?fresh=1/, { timeout: 16000 });
    await see(stage >= 3 ? ".signal" : ".hero-card__score");
    if (stage >= 3) assert.equal(await p.locator(".signal").count(), 5);
    await go("home");
    await see(".returning");
    await p.reload();
    await see(".returning");
    console.log("PASS quiz, analysis, report, return visit");
  }
  await go("products");
  if (stage >= 4) {
    await see("article a");
    await click("加入对比");
    await click("加入对比");
    await p.locator(".compare").first().click();
    await see("dialog table");
    await p.locator("dialog header button").first().click();
    await p.locator("article a").first().click();
    await see(".angles");
    console.log("PASS comparison and detail");
  } else await see(".products-rows");
  if (stage >= 5) {
    await go("checkin");
    await p.getByPlaceholder("自行填写产品名称").fill("测试");
    await click("完成并记录今天");
    await p.getByText("更新今天的记录").waitFor();
    await go("advisor");
    await p.getByLabel("给小蜜发消息").fill("洗护");
    await p.getByRole("button", { name: "发送", exact: true }).click();
    await p
      .locator(".msg--assistant .msg__text")
      .filter({ hasText: /\S/ })
      .first()
      .waitFor();
    console.log("PASS care and advisor");
  }
  assert.deepEqual(errors, []);
  console.log("PASS stage", stage);
} finally {
  await browser.close();
  server.httpServer.close();
}
