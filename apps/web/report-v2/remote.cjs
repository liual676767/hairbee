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
    await p.goto("http://127.0.0.1:49364/#/report?id=contract-test");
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
    await p.goto("http://127.0.0.1:49364/#/report?id=other");
    await p.getByText(/这份报告已不可用/).waitFor();
    console.log(
      "PASS remote missing profile, missing products, mismatched ID, reduced motion",
    );
    const page = await browser.newPage({ reducedMotion: "reduce" });
    page.setDefaultTimeout(9000);
    const url = "http://127.0.0.1:49364/#/";
    let rows = [{ id: "unrelated", item_id: "unrelated" }],
      actions = [],
      loadCount = 0;
    await page.route("**/api/v1/**", async (route) => {
      const req = route.request(),
        path = new URL(req.url()).pathname,
        method = req.method();
      const product = {
        id: "chosen",
        product_uid: "uid-chosen",
        name: "合同样本",
      };
      let json = {};
      if (path.endsWith("/auth/login"))
        json = {
          user: { id: "test-user", nickname: "样本" },
          token: {
            access_token: "fixture-only",
            refresh_token: "fixture-only",
          },
        };
      else if (path.endsWith("/favorites") && method === "GET")
        json = { items: rows };
      else if (path.endsWith("/favorites") && method === "POST") {
        rows.push({ id: "chosen-fav", ...req.postDataJSON() });
        actions.push(method);
      } else if (method === "DELETE") {
        actions.push(path);
        rows = rows.filter((r) => !path.endsWith("/" + r.id));
      } else if (path.endsWith("/products")) json = { items: [product] };
      else if (path.endsWith("/products/chosen")) json = { product };
      else if (path.endsWith("/advisor/messages") && ++loadCount === 1)
        return route.fulfill({ status: 503, json: { message: "offline" } });
      else if (path.endsWith("/advisor/messages"))
        json = {
          messages: [{ id: "m1", role: "assistant", text: "重试成功" }],
        };
      else if (path.endsWith("/reports/partial"))
        json = {
          report: {
            id: "partial",
            hair_profile: { dandruff_level: "mild" },
            ai_trace: { agents: [{ model: "unspecified" }] },
          },
        };
      return route.fulfill({ json });
    });
    await page.goto(url + "profile");
    await page.waitForURL(/login\?redirect/);
    await page.locator(".login__form").waitFor();
    await page.screenshot({ path: "artifacts/extra/login.png" });
    await page.getByLabel("账号").fill("test@example.invalid");
    await page.getByLabel("密码", { exact: true }).fill("local-fixture-only");
    await page.locator(".login__submit").click();
    await page.waitForURL(/#\/profile$/);
    await page.locator(".mcard").waitFor();
    console.log("PASS anonymous guard and isolated login fixture");
    await page.goto(url + "product/chosen");
    const click = (t) => page.getByText(t, { exact: true }).first().click();
    await click("收藏");
    await click("已收藏");
    await page.getByText("收藏", { exact: true }).first().waitFor();
    assert.deepEqual(actions, [
      "POST",
      "/api/v1/user-center/favorites/chosen-fav",
    ]);
    assert.equal(rows[0].id, "unrelated");
    await page.goto(url + "advisor");
    await click("会话读取失败，点击重试");
    await page.getByText("重试成功", { exact: true }).waitFor();
    await page.goto(url + "report?id=partial");
    await page.locator(".signal").first().waitFor();
    assert.equal(
      await page.locator(".signal").filter({ hasText: "暂无法判断" }).count(),
      4,
    );
    assert.match(await page.locator(".cover").innerText(), /生成方式待确认/);
    assert.match(await page.locator(".cover").innerText(), /时间未知/);
    console.log(
      "PASS favorite identity, advisor retry, partial metrics, unknown date and AI provenance",
    );
  } finally {
    await browser.close();
  }
})();
