const { chromium } = require("playwright-core"),
  assert = require("node:assert/strict");
(async () => {
  const b = await chromium.launch({ channel: "msedge" });
  try {
    for (const width of [1440, 768, 390]) {
      const p = await b.newPage({
        viewport: { width, height: 960 },
        hasTouch: width < 1000,
        reducedMotion: width === 768 ? "reduce" : "no-preference",
      });
      const errors = [];
      p.on("pageerror", (e) => errors.push(e.message));
      p.setDefaultTimeout(4500);
      const loc = (s) => p.locator(s),
        click = (s) => loc(s).first().click(),
        txt = (s) => p.getByText(s, { exact: true }).first().click();
      const shot = async (key) => {
        await p.waitForTimeout(500);
        assert(
          await p.evaluate(
            () => document.documentElement.scrollWidth <= innerWidth,
          ),
        );
        await p.screenshot({ path: "artifacts/extra/product-qa/" + key + width + ".png" });
      };
      await p.goto((process.env.QA_BASE || "http://127.0.0.1:49362") + "/#/products");
      await loc("article img").first().waitFor();
      assert.equal(await loc("article").count(), 6);
      await shot("list");
      await txt("30 元以内");
      await loc(".state").waitFor();
      await txt("重置筛选");
      await txt("自定义");
      await loc("[aria-label=最低价]").fill("80");
      await loc("[aria-label=最高价]").fill("90");
      await txt("智能筛选");
      await txt("控油");
      await loc('[placeholder="如 泛醇"]').fill("泛醇");
      await loc("article").first().waitFor();
      await shot("filter");
      await loc('[placeholder="如 水杨酸"]').fill("水杨酸");
      await loc(".state").waitFor();
      await txt("重置筛选");
      await txt("收起筛选");
      await txt("收藏");
      await txt("已收藏");
      for (let j = 0; j < 4; j++) await txt("加入对比");
      assert.equal(
        await loc(".actions button:nth-child(2)[aria-pressed=true]").count(),
        3,
      );
      await click(".compare");
      await loc("table").waitFor();
      await p.waitForTimeout(2400);
      await shot("compare");
      if (width < 500)
        assert(
          await loc(".scroll").evaluate((el) => {
            el.scrollLeft = 220;
            return (
              el.scrollLeft > 0 &&
              el.querySelector("th").getBoundingClientRect().left >= 0
            );
          }),
        );
      await txt("移除");
      await loc("h3").filter({ hasText: "选择建议" }).waitFor();
      await click("dialog header button");
      await click("article a");
      await loc(".angles").waitFor();
      await p.waitForTimeout(500);
      await shot("detail");
      await txt("俯拍细节");
      await click(".gallery");
      await loc(".zoom img").waitFor();
      await shot("zoom");
      await click(".compare");
      await loc("table").waitFor();
      assert.equal(await loc("thead th").count(), 3);
      await p.goto((process.env.QA_BASE || "http://127.0.0.1:49362") + "/#/product/not-found");
      await txt("重试");
      await loc(".state button").waitFor();
      await p.route("**/*.webp", (r) => r.abort());
      await p.goto((process.env.QA_BASE || "http://127.0.0.1:49362") + "/#/products");
      await loc(".blank").first().waitFor();
      assert.deepEqual(errors, []);
      console.log(width, "PASS");
      await p.close();
    }
  } finally {
    await b.close();
  }
})();
