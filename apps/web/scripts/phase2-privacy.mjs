import { chromium } from "playwright-core";
import assert from "node:assert/strict";
import fs from "node:fs";
const base = (process.env.QA_BASE || "http://127.0.0.1:49362") + "/#/";
const browser = await chromium.launch({ channel: "msedge" });
try {
  const p = await browser.newPage({
    viewport: { width: 390, height: 844 },
    reducedMotion: "reduce",
  });
  p.setDefaultTimeout(8000);
  const errors = [];
  p.on("pageerror", (e) => errors.push(e.message));
  const click = (t) => p.getByText(t, { exact: true }).first().click();
  const go = (t) => p.goto(base + t);
  const see = (s) => p.locator(s).first().waitFor();
  const data = () =>
    p.evaluate(() => JSON.parse(localStorage.getItem("fxm:frontend:v2")));
  await go("profile");
  await see(".personal");
  assert.equal(
    await p.locator(".mcard__stats button").nth(2).locator("b").innerText(),
    "0",
  );
  assert.equal(
    await p.locator(".mcard__stats button").nth(3).locator("b").innerText(),
    "0",
  );
  await click("绑定手机号");
  await p.getByLabel("手机号", { exact: true }).fill("13000000000");
  await click("确认绑定");
  await p.getByText(/已绑定 130/).waitFor();
  await click("订阅提醒");
  await click("保存提醒设置");
  await go("checkin");
  await p.getByPlaceholder("自行填写产品名称").fill("临时记录");
  await click("完成并记录今天");
  await p.getByText("更新今天的记录", { exact: true }).waitFor();
  assert(
    !(await p.evaluate(() => JSON.stringify(localStorage))).includes(
      "临时记录",
    ),
  );
  assert.equal((await data()).beans, 5);
  await p.reload();
  assert.equal(await p.getByPlaceholder("自行填写产品名称").inputValue(), "");
  await go("profile");
  await p.locator(".consent input").check();
  await p.locator(".personal textarea").first().fill("清爽");
  await p.reload();
  assert.equal(
    await p.locator(".personal textarea").first().inputValue(),
    "清爽",
  );
  await p.locator(".consent input").uncheck();
  assert.equal(
    await p.evaluate(() => localStorage.getItem("hairbee:personal-care:v1")),
    null,
  );
  await p.locator(".consent input").check();
  await p.evaluate(() => {
    localStorage.setItem("test:other", "preserve");
    sessionStorage.setItem(
      JSON.stringify(["hairbee-note", "local", "test", "date"]),
      "手记",
    );
    localStorage.setItem("fxm:savedReports", '["sample"]');
  });
  await click("隐私与授权");
  const promise = p.waitForEvent("download");
  await click("导出本机演示数据");
  const file = await promise;
  const payload = fs.readFileSync(await file.path(), "utf8");
  assert(
    payload.includes("清爽") &&
      payload.includes("手记") &&
      !payload.includes("preserve") &&
      !payload.includes("data:image"),
  );
  p.once("dialog", (d) => d.accept());
  await Promise.all([p.waitForEvent("load"), click("清除本机演示数据")]);
  await see(".personal");
  assert.deepEqual(await p.evaluate(() => Object.keys(localStorage)), [
    "test:other",
  ]);
  assert.equal(await p.evaluate(() => sessionStorage.length), 0);
  console.log(
    "PASS new user, phone simulation, preferences, consent/revoke, local export, scoped deletion",
  );
  await p.evaluate(() => {
    const day = (i) => {
      const d = new Date();
      d.setDate(d.getDate() - i);
      return [
        d.getFullYear(),
        String(d.getMonth() + 1).padStart(2, "0"),
        String(d.getDate()).padStart(2, "0"),
      ].join("-");
    };
    const reports = [0, 21, 41, 66].map((i) => ({
      id: "FXM-" + day(i).replaceAll("-", "") + "-" + (i || "01"),
      createdAt: new Date().toISOString(),
    }));
    localStorage.setItem(
      "fxm:frontend:v2",
      JSON.stringify({
        reports,
        checkins: Array.from({ length: 6 }, (_, i) => day(i + 1)),
        favorites: ["prod-003"],
        beans: 0,
      }),
    );
  });
  await p.reload();
  await see(".personal");
  assert.equal(
    await p.locator(".mcard__stats button").nth(3).locator("b").innerText(),
    "0",
  );
  await click("立即打卡");
  await p.getByText("今日已打卡", { exact: true }).waitFor();
  const migrated = await data();
  assert.equal(migrated.reports.length, 0);
  assert.equal(migrated.checkins.length, 1);
  assert.deepEqual(migrated.favorites, ["prod-003"]);
  await p.evaluate(() => {
    const state = JSON.parse(localStorage.getItem("fxm:frontend:v2"));
    state.checkins = Array.from({ length: 21 }, (_, i) => {
      const d = new Date();
      d.setDate(d.getDate() - 1 - i);
      return [
        d.getFullYear(),
        String(d.getMonth() + 1).padStart(2, "0"),
        String(d.getDate()).padStart(2, "0"),
      ].join("-");
    });
    localStorage.setItem("fxm:frontend:v2", JSON.stringify(state));
  });
  await p.reload();
  await see(".personal");
  await click("立即打卡");
  await p.getByText("今日已打卡", { exact: true }).waitFor();
  assert.equal((await data()).beans, 10);
  assert.equal((await data()).checkins.length, 22);
  await go("checkin");
  await see(".hero__day-main");
  assert.match(await p.locator(".hero__day-main").innerText(), /01/);
  console.log(
    "PASS legacy fixtures excluded, saved favorites retained, day 22 starts a new cycle",
  );
  await go("advisor");
  const send = async (t) => {
    await p.getByLabel("给小蜜发消息").fill(t);
    await p.getByRole("button", { name: "发送", exact: true }).click();
  };
  await send("头皮出油快怎么办");
  await click("停止展示");
  await send("帮我安排这周的洗护");
  await see(".msg--assistant .msg__text");
  await p.waitForTimeout(1200);
  assert.equal(await p.locator(".msg--assistant .msg__text").count(), 1);
  assert.match(
    await p.locator(".msg--assistant .msg__text").innerText(),
    /示例问卷/,
  );
  assert.deepEqual(errors, []);
  console.log(
    "PASS advisor stop then resend; no late duplicate, no sample presented as personal data",
  );
} finally {
  await browser.close();
}
