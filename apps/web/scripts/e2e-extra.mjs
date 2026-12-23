import { chromium } from "playwright-core";
import fs from "node:fs";
import path from "node:path";

const BASE = process.env.QA_BASE || "http://127.0.0.1:5188";
const EDGE = "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe";
const OUT = path.resolve("docs/qa/flows");
fs.mkdirSync(OUT, { recursive: true });

const results = [];
const browser = await chromium.launch({ executablePath: EDGE, headless: true });
const ctx = await browser.newContext({ viewport: { width: 390, height: 844 }, deviceScaleFactor: 2, isMobile: true, hasTouch: true });
const page = await ctx.newPage();
const errors = [];
page.on("console", (m) => { if (m.type() === "error") errors.push(m.text().slice(0, 200)); });
page.on("pageerror", (e) => errors.push(e.message.slice(0, 200)));
const wait = (ms) => page.waitForTimeout(ms);
const see = (text, timeout = 5000) => page.getByText(text, { exact: false }).first().waitFor({ timeout });
const step = async (name, fn) => {
  try {
    await fn();
    results.push({ name, ok: true });
    console.log(`✓ ${name}`);
  } catch (err) {
    results.push({ name, ok: false, error: String(err).slice(0, 240) });
    console.log(`✗ ${name}: ${String(err).slice(0, 180)}`);
  }
};

await step("顾问：计划回复 → 带我去打卡 → 跳转打卡页", async () => {
  await page.goto(`${BASE}/#/advisor`, { waitUntil: "domcontentloaded" });
  await wait(900);
  const input = page.locator(".composer__bar input");
  await input.fill("帮我安排这周的洗护");
  await page.locator(".composer__send").click();
  await wait(1700);
  await see("3 步养护节奏");
  await page.locator(".chat-chip", { hasText: "带我去打卡" }).last().click();
  await wait(1700);
  await see("这就带你去养护打卡");
  await page.locator(".msg__link").last().waitFor({ timeout: 3000 });
  await page.screenshot({ path: path.join(OUT, "advisor-link.png") });
  await page.locator(".msg__link").last().click();
  await page.waitForURL("**/checkin", { timeout: 4000 });
  await wait(700);
  await see("21 天，把头皮");
});

await step("顾问：用法咨询与早晚洗头建议", async () => {
  await page.goto(`${BASE}/#/advisor`, { waitUntil: "domcontentloaded" });
  await wait(900);
  const input = page.locator(".composer__bar input");
  await input.fill("榜首这款怎么用？");
  await page.locator(".composer__send").click();
  await wait(1700);
  await see("这样用更合适");
  await input.fill("早上洗还是晚上洗？");
  await page.locator(".composer__send").click();
  await wait(1700);
  await see("早晚都可以");
  await page.screenshot({ path: path.join(OUT, "advisor-usage.png") });
});

await step("顾问：历史趋势直达入口", async () => {
  await page.goto(`${BASE}/#/advisor`, { waitUntil: "domcontentloaded" });
  await wait(900);
  const input = page.locator(".composer__bar input");
  await input.fill("看看我的历史趋势");
  await page.locator(".composer__send").click();
  await wait(1700);
  await see("你最新的综合状态是");
  await page.locator(".msg__link").last().click();
  await page.waitForURL("**/history", { timeout: 4000 });
});

await step("个人中心：会员权益弹层", async () => {
  await page.goto(`${BASE}/#/profile`, { waitUntil: "domcontentloaded" });
  await wait(900);
  await page.locator(".mcard__assets-head button").click();
  await wait(500);
  await see("升级 蜜享会员");
  await page.screenshot({ path: path.join(OUT, "sheet-member.png") });
  await page.getByRole("button", { name: "关闭" }).click();
  await wait(350);
});

await step("个人中心：优惠券弹层 → 去使用跳转精选", async () => {
  await page.locator(".duo__card").first().click();
  await wait(500);
  await see("新客首单 8 折券");
  const n = await page.locator(".coupon").count();
  if (n !== 3) throw new Error(`优惠券应为 3 张，实际 ${n}`);
  await page.screenshot({ path: path.join(OUT, "sheet-coupons.png") });
  await page.locator(".coupon__use").first().click();
  await page.waitForURL("**/products", { timeout: 4000 });
});

await step("个人中心：邀请弹层复制邀请码", async () => {
  await page.goto(`${BASE}/#/profile`, { waitUntil: "domcontentloaded" });
  await wait(800);
  await page.locator(".invite__btn").click();
  await wait(500);
  await see("FXM8827");
  await page.locator(".invite-sheet__copy").click();
  await wait(300);
  await see("邀请码已复制");
  await page.screenshot({ path: path.join(OUT, "sheet-invite.png") });
  await page.getByRole("button", { name: "关闭" }).click();
  await wait(350);
});

await step("个人中心：订阅提醒开关保存", async () => {
  await page.locator(".tool", { hasText: "订阅提醒" }).click();
  await wait(500);
  await page.locator(".toggle").nth(2).click();
  await wait(200);
  await page.getByRole("button", { name: "保存提醒设置" }).click();
  await wait(400);
  await see("提醒设置已保存");
});

await step("个人中心：意见反馈提交", async () => {
  await page.locator(".row", { hasText: "意见反馈" }).click();
  await wait(500);
  await page.locator(".feedback textarea").fill("希望增加洗护产品空瓶记录功能，方便知道什么时候用完。");
  await page.getByRole("button", { name: "提交反馈" }).click();
  await wait(400);
  await see("收到你的反馈");
});

await step("个人中心：关于弹层与重置演示数据", async () => {
  await page.locator(".row", { hasText: "关于发小蜜" }).click();
  await wait(500);
  await see("v2.0.0 · Stage 2");
  await page.screenshot({ path: path.join(OUT, "sheet-about.png") });
  await page.locator(".about__reset").click();
  await wait(700);
  await see("演示数据已重置");
});

await step("个人中心：打卡状态在刷新后保持", async () => {
  await page.goto(`${BASE}/#/profile`, { waitUntil: "domcontentloaded" });
  await wait(900);
  await page.getByRole("button", { name: "立即打卡" }).click();
  await wait(700);
  await see("今日已打卡");
  const beans = await page.locator(".mcard__stats").innerText();
  if (!beans.includes("140")) throw new Error(`打卡后蜜豆应为 140，实际 ${beans.replace(/\n/g, " ")}`);
  await page.reload({ waitUntil: "domcontentloaded" });
  await wait(1100);
  await see("今日已打卡");
  const after = await page.locator(".mcard__stats").innerText();
  if (!after.includes("140")) throw new Error(`刷新后蜜豆应保持 140，实际 ${after.replace(/\n/g, " ")}`);
});

await step("商品推荐：空状态与清空筛选", async () => {
  await page.goto(`${BASE}/#/products`, { waitUntil: "domcontentloaded" });
  await wait(900);
  await page.locator(".products-search input").fill("不存在的成分xyz");
  await wait(700);
  await see("这一格暂时空着");
  await page.screenshot({ path: path.join(OUT, "products-empty.png") });
  await page.getByRole("button", { name: "清空筛选" }).click();
  await wait(700);
  if ((await page.locator(".pcard").count()) !== 6) throw new Error("清空筛选后应恢复 6 款");
});

await step("拍照页：隐私说明弹层确认授权", async () => {
  await page.goto(`${BASE}/#/detect/photo`, { waitUntil: "domcontentloaded" });
  await wait(900);
  await page.locator(".consent__link").click();
  await wait(500);
  await see("照片与隐私说明");
  await page.screenshot({ path: path.join(OUT, "photo-privacy-sheet.png") });
  await page.getByRole("button", { name: /我已了解并同意/ }).click();
  await wait(500);
  const checked = await page.locator(".consent").getAttribute("aria-checked");
  if (checked !== "true") throw new Error("隐私弹层确认后未勾选授权");
});

await step("养护打卡：三项清单全部勾选", async () => {
  await page.goto(`${BASE}/#/checkin`, { waitUntil: "domcontentloaded" });
  await wait(900);
  for (let i = 0; i < 3; i += 1) {
    await page.locator(".task").nth(i).click();
    await wait(280);
  }
  await see("3 / 3");
});

console.log("\nConsole errors:", errors.length ? errors : "none");
fs.writeFileSync(path.join(OUT, "e2e-extra-report.json"), JSON.stringify({ results, errors }, null, 2));
const failed = results.filter((r) => !r.ok);
console.log(`\nRESULT: ${results.length - failed.length}/${results.length} passed`);
if (failed.length || errors.length) process.exitCode = 1;
await browser.close();
