import { chromium } from "playwright-core";
import assert from "node:assert/strict";
const base = (process.env.QA_BASE || "http://127.0.0.1:49362") + "/#/detect/";
const browser = await chromium.launch({
  channel: "msedge",
  args: ["--use-fake-device-for-media-stream"],
});
const p = await browser.newPage();
const errors = [];
p.on("pageerror", (e) => {
  errors.push(e.message);
  console.log(e);
});
p.setDefaultTimeout(5000);
const button = (name) => p.getByRole("button", { name, exact: true });
const click = (name) => button(name).click();
const wait = (t) => p.getByText(t, { exact: true }).first().waitFor();
const shot = async (name, width, height) => {
  await p.setViewportSize({ width, height });
  await p.waitForTimeout(460);
  const size = await p.evaluate(() => [
    document.documentElement.scrollWidth,
    document.documentElement.scrollHeight,
  ]);
  console.log(name, size);
  assert(size[0] <= width);
  await p.screenshot({
    path: "artifacts/extra/detection-qa/" + name + ".jpg",
    quality: 90,
    fullPage: true,
  });
};
try {
  await p.goto(base + "photo");
  await wait("开始拍摄");
  await shot("prepare", 1440, 900);
  await shot("tablet", 768, 1024);
  await shot("phone", 390, 844);
  await p.context().grantPermissions([]);
  await click("开始拍摄");
  await p.getByText(/未获得相机权限/).waitFor();
  await shot("denied", 375, 812);
  const upload = (file) => p.locator("input[type=file]").setInputFiles(file);
  await upload({
    name: "bad.png",
    mimeType: "image/png",
    buffer: Buffer.from("invalid"),
  });
  await p.getByText(/格式不符/).waitFor();
  await upload({
    name: "large.png",
    mimeType: "image/png",
    buffer: Buffer.alloc(12 * 1024 ** 2 + 1),
  });
  await p.getByText(/文件为空或超过/).waitFor();
  const dark = await p.evaluate(() => {
    const c = document.createElement("canvas");
    c.width = c.height = 100;
    return c.toDataURL().split(",")[1];
  });
  await upload({
    name: "test.png",
    mimeType: "image/png",
    buffer: Buffer.from(dark, "base64"),
  });
  await p.getByText(/分辨率低.*过亮.*可能模糊/).waitFor();
  await click("移除照片");
  await p.context().grantPermissions(["camera"]);
  await click("开始拍摄");
  await click("拍照");
  await wait("重新拍摄");
  await click("重新拍摄");
  await click("切换镜头");
  await p.waitForTimeout(400);
  console.log("switch", await p.locator("section").innerText());
  if (await button("关闭相机").isVisible()) await click("关闭相机");
  await upload("src/assets/silk.webp");
  await wait("确认并进入问卷");
  assert(await button("确认并进入问卷").isDisabled());
  await p.getByRole("checkbox").check();
  await shot("preview", 390, 844);
  await click("确认并进入问卷");
  const answer = async (i, n = 0) => {
    await p
      .locator(".topic")
      .filter({ hasText: "0" + i })
      .waitFor();
    await p.locator(".options button").nth(n).click();
  };
  await answer(1);
  await wait("上一题");
  await click("上一题");
  await p.locator("[aria-pressed=true]").waitFor();
  await answer(1, 1);
  await p.locator(".topic").filter({ hasText: "02" }).waitFor();
  await p.reload();
  await answer(2);
  await wait("几乎没有");
  await shot("quiz", 390, 844);
  for (let i = 3; i <= 8; i++) await answer(i);
  await wait("确认并开始分析");
  await p.locator(".review").first().click();
  await answer(1, 2);
  await wait("确认并开始分析");
  assert.match(await p.locator(".review").first().innerText(), /约 2 天/);
  await shot("review", 768, 1024);
  await click("确认并开始分析");
  await wait("取消分析");
  await shot("analysis-phone", 390, 844);
  await click("取消分析");
  await click("确认并开始分析");
  await wait("取消分析");
  await p.evaluate(() => {
    window.framesQA = [];
    let prev = performance.now();
    function frame(t) {
      window.framesQA.push(t - prev);
      prev = t;
      if (window.framesQA.length < 240) requestAnimationFrame(frame);
    }
    requestAnimationFrame(frame);
  });
  await shot("analysis-tablet", 768, 1024);
  await p.waitForTimeout(1550);
  await shot("analysis", 1440, 900);
  await p.waitForURL(/report\?fresh=1/, { timeout: 12000 });
  console.log(
    "frames",
    await p.evaluate(() => {
      const a = window.framesQA.slice(2).sort((a, b) => a - b);
      return [
        a.length,
        a[Math.floor(a.length * 0.5)],
        a[Math.floor(a.length * 0.95)],
        a.filter((x) => x > 50).length,
      ];
    }),
  );
  await p.emulateMedia({ reducedMotion: "reduce" });
  await p.goto(base + "photo");
  await click("跳过照片，仅做问卷");
  for (let i = 1; i <= 8; i++) await answer(i);
  await click("确认并开始分析");
  await wait("跳过");
  assert.equal(
    await p.locator(".fibre").evaluate((el) => getComputedStyle(el).transform),
    "none",
  );
  await p.waitForURL(/report\?fresh=1/, { timeout: 8000 });
  await p.goto(base + "analyzing");
  await wait("下一题");
  assert.deepEqual(errors, []);
  console.log("PASS");
} finally {
  await browser.close();
}
