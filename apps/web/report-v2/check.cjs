const { chromium } = require("playwright-core"),
  assert = require("node:assert/strict");
(async () => {
  const browser = await chromium.launch({
    executablePath:
      process.env.EDGE ||
      "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe",
  });
  try {
    const p = await browser.newPage(),
      errs = [];
    p.setDefaultTimeout(7000);
    p.on("pageerror", (e) => errs.push(e.message));
    const base = (process.env.QA_BASE || "http://127.0.0.1:49362") + "/#/",
      wait = (t) => p.waitForTimeout(t),
      go = async (s) => {
        await p.goto(base + s);
        await wait(850);
      },
      click = (t) => p.getByText(t, { exact: true }).first().click();
    const shot = async (name) => {
      await wait(450);
      await p.screenshot({
        path: "artifacts/extra/report-v2/" + name + ".png",
        fullPage: true,
      });
    };
    for (const width of [1440, 768, 390, 320]) {
      await p.setViewportSize({ width, height: 900 });
      await go("report");
      await p.waitForSelector(".signal");
      assert.equal(await p.locator(".signal").count(), 5);
      assert(await p.getByText(/示例报告/).count());
      console.log(
        width,
        await p.evaluate(() => [
          document.documentElement.scrollWidth,
          ...[...document.querySelectorAll(".journal,.cover,.signal,.pick")]
            .filter((x) => x.scrollWidth > x.clientWidth + 1)
            .map((x) => x.className),
        ]),
      );
      if (width !== 320) await shot("report-" + width);
    }
    await p.setViewportSize({ width: 390, height: 844 });
    await p.locator(".signal").first().click();
    await click("筛选相应产品 ↓");
    await shot("details");
    await p.locator(".signal").first().click();
    await click("收藏");
    await p.reload();
    await p.getByText("已收藏", { exact: true }).first().waitFor();
    await click("保存与分享");
    await p.waitForSelector(".poster img");
    const download = async (t, f) => {
      const pending = p.waitForEvent("download");
      await click(t);
      await (await pending).saveAs("artifacts/extra/report-v2/" + f);
    };
    await download("下载 PNG", "private.png");
    await p.locator(".poster input").uncheck();
    await download("导出 PDF", "sample.pdf");
    await p
      .locator("iframe")
      .evaluate(
        (f) =>
          (f.contentWindow.print = () =>
            (window.didPrint = f.contentDocument.images[0].naturalWidth)),
      );
    await click("打印");
    await p.waitForFunction(() => window.didPrint === 1080);
    await p.keyboard.press("Escape");
    await go("history");
    await p.getByText("还没有历史报告").waitFor();
    await shot("empty");
    for (const idx of [0, 1]) {
      await go("detect/quiz");
      for (let j = 0; j < 8; j++) {
        await p.locator(".topic").filter({hasText:"0"+(j+1)}).waitFor();
        await p.locator(".options button").nth(idx).click();
        await wait(800);
      }
      await click("确认并开始分析");
      await p.waitForSelector(".signal", { timeout: 15000 });
      await go("history");
      if (idx === 0) await p.getByText("再完成一次，即可对比").waitFor();
    }
    await p.waitForSelector(".chart");
    await click("互换 A / B");
    await click("切换为条形图");
    await p.locator("textarea").first().fill("测试体验");
    await click("保存体验");
    await p.reload();
    await p.waitForSelector(".chart");
    assert(
      (
        await p.locator("textarea").evaluateAll((a) => a.map((x) => x.value))
      ).includes("测试体验"),
    );
    for (let i = 0; i < 2; i++)
      await p
        .locator("input[type=file]")
        .nth(i)
        .setInputFiles("src/assets/" + ["silk", "micro"][i] + ".webp");
    await p.waitForSelector(".entries img");
    await shot("comparison");
    await p.setViewportSize({ width: 1440, height: 960 });
    await shot("history");
    await click("查看报告 ↗");
    await p.waitForSelector(".signal");
    assert.equal(await p.getByText(/示例报告/).count(), 0);
    assert.deepEqual(errs, []);
    console.log("PASS");
  } finally {
    await browser.close();
  }
})();
