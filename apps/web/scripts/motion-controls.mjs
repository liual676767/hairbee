import { createServer } from "vite";
import { chromium } from "playwright-core";
import assert from "node:assert/strict";
const server = await createServer({ server: { port: 5267, open: false } });
await server.listen();
const browser = await chromium.launch({
  executablePath:
    process.env.QA_BROWSER ||
    "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe",
});
try {
  const page = await browser.newPage({ viewport: { width: 390, height: 844 } });
  const errors = [];
  page.on("pageerror", (e) => errors.push(e.message));
  page.setDefaultTimeout(4500);
  let failed = false;
  await page.route("**/fixture.webp", (r) => {
    if (failed) return r.fulfill({ path: "src/assets/micro.webp" });
    failed = true;
    return r.fulfill({ contentType: "image/webp", body: "invalid" });
  });
  await page.goto(server.resolvedUrls.local[0] + "scripts/motion-fixture.html");
  await page.locator("input[type=text]").fill("测试");
  await page.locator("input[type=date]").fill("2026-01-01");
  await page.locator("input[type=radio]").last().check();
  for (const c of await page.locator("input[type=checkbox]").all())
    await c.check();
  await page.locator("select").selectOption("b");
  const submit = page.locator("button[type=submit]");
  await submit.click();
  await page.keyboard.press("Escape");
  await page.waitForSelector(".sheet", { state: "detached" });
  assert.ok(await submit.evaluate((el) => el === document.activeElement));
  assert.equal(
    await page.locator("output").innerText(),
    "测试|2026-01-01|b|ab|b|cancel",
  );
  await submit.click();
  await page.waitForTimeout(360);
  await page.screenshot({ path: "design-v2/motion/confirm.jpg" });
  await page.getByText("确认", { exact: true }).click();
  assert.ok((await page.locator("output").innerText()).endsWith("|ok"));
  await page.getByText("重试", { exact: true }).click();
  await page.getByText("26", { exact: true }).waitFor();
  await page.locator(".bee-image button").click();
  await page.locator("img.loaded").waitFor();
  assert.deepEqual(errors, []);
  console.log(
    "PASS fields, ESC, focus, cancel, confirm, action, count, image retry",
  );
} finally {
  await browser.close();
  await server.close();
}
