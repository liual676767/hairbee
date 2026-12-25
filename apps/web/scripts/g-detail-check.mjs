/**
 * Agent G 专用：商品详情页站内跳转与信息完整度核查。
 * 与 e2e.mjs / e2e-extra.mjs 分开运行，不改变基线用例数量。
 * 用法：先 `npm run dev`，再 `node scripts/g-detail-check.mjs`
 */
import { chromium } from "playwright-core";
import fs from "node:fs";
import path from "node:path";

const BASE = process.env.QA_BASE || "http://127.0.0.1:5188";
const EDGE = "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe";
const OUT = path.resolve("docs/qa/flows");
fs.mkdirSync(OUT, { recursive: true });

const results = [];
const browser = await chromium.launch({ executablePath: EDGE, headless: true });
const ctx = await browser.newContext({
  viewport: { width: 390, height: 844 },
  deviceScaleFactor: 2,
  isMobile: true,
  hasTouch: true,
});
const page = await ctx.newPage();
const errors = [];
page.on("console", (m) => {
  if (m.type() === "error") errors.push(m.text().slice(0, 200));
});
page.on("pageerror", (e) => errors.push(`PAGEERROR ${e.message.slice(0, 200)}`));

const wait = (ms) => page.waitForTimeout(ms);
const see = (text, timeout = 5000) => page.getByText(text, { exact: false }).first().waitFor({ timeout });
const shot = (name) => page.screenshot({ path: path.join(OUT, `${name}.png`) });

const step = async (name, fn) => {
  try {
    await fn();
    results.push({ name, ok: true });
    console.log(`✓ ${name}`);
  } catch (err) {
    results.push({ name, ok: false, error: String(err).slice(0, 240) });
    console.log(`✗ ${name}: ${String(err).slice(0, 200)}`);
    try {
      await shot("g-detail-failure");
      console.log("当前 URL:", page.url());
    } catch {}
  }
};

const detailName = () => page.locator(".detail-name").innerText();
const detailUrlId = () => page.url().split("/product/")[1] ?? "";

await step("列表 → 详情：点击的商品与打开详情一致", async () => {
  await page.goto(`${BASE}/#/products`, { waitUntil: "domcontentloaded" });
  await wait(1000);
  const firstName = await page.locator(".pcard__name").first().innerText();
  await page.locator(".pcard").first().click();
  await page.waitForURL("**/product/**", { timeout: 4000 });
  await wait(900);
  const opened = await detailName();
  if (opened.trim() !== firstName.trim()) {
    throw new Error(`列表点击「${firstName}」，详情显示「${opened}」`);
  }
  if (!detailUrlId()) throw new Error(`URL 未带商品 id：${page.url()}`);
  await see("为什么它适合你");
});

await step("详情 → 相关商品：同路由换参数后内容真的更新", async () => {
  const beforeId = detailUrlId();
  const beforeName = (await detailName()).trim();
  const related = page.locator(".related__item").first();
  const relatedId = await related.getAttribute("data-id");
  const relatedName = (await related.locator(".related__main b").innerText()).trim();
  if (!relatedId) throw new Error("相关商品缺少 data-id");
  await related.click();
  await page.waitForURL(`**/product/${relatedId}`, { timeout: 4000 });
  await wait(900);
  const afterId = detailUrlId();
  const afterName = (await detailName()).trim();
  if (afterId !== relatedId) throw new Error(`期望跳到 ${relatedId}，实际 ${afterId}`);
  if (afterId === beforeId) throw new Error(`路由参数未变化，仍为 ${afterId}`);
  if (afterName === beforeName) throw new Error(`详情标题未更新，仍为「${afterName}」`);
  if (afterName !== relatedName) throw new Error(`点击相关商品「${relatedName}」，详情显示「${afterName}」`);
  await see("配方里有什么");
  const formulaRows = await page.locator(".formula__row").count();
  if (formulaRows === 0) throw new Error("相关商品跳转后成分表未渲染");
});

await step("详情深链直接访问 + 刷新不白屏", async () => {
  await page.goto(`${BASE}/#/product/prod-005`, { waitUntil: "domcontentloaded" });
  await wait(1000);
  const name = (await detailName()).trim();
  if (!name.includes("轻盈蓬松")) throw new Error(`深链详情标题异常：「${name}」`);
  await page.reload({ waitUntil: "domcontentloaded" });
  await wait(1100);
  const afterReload = (await detailName()).trim();
  if (afterReload !== name) throw new Error(`刷新后标题变化：「${name}」→「${afterReload}」`);
  await see("配方里有什么");
  await see("这样用，刚刚好");
});

await step("详情返回：先返回列表，再验证浏览器后退", async () => {
  await page.goto(`${BASE}/#/products`, { waitUntil: "domcontentloaded" });
  await wait(900);
  await page.locator(".pcard").nth(1).click();
  await page.waitForURL("**/product/**", { timeout: 4000 });
  await wait(800);
  await page.getByRole("button", { name: "返回" }).click();
  await page.waitForURL("**/products", { timeout: 4000 });
  await wait(800);
  if ((await page.locator(".pcard").count()) !== 6) throw new Error("返回列表后商品未恢复 6 款");
  // 浏览器后退：列表 → 详情 → 后退，应回到列表
  await page.locator(".pcard").first().click();
  await page.waitForURL("**/product/**", { timeout: 4000 });
  await wait(700);
  await page.goBack();
  await page.waitForURL("**/products", { timeout: 4000 });
  await wait(800);
  await see("只留适合你的");
  // 深链进入时无历史栈，返回应回退到精选货架
  await page.goto(`${BASE}/#/product/prod-002`, { waitUntil: "domcontentloaded" });
  await wait(900);
  await page.getByRole("button", { name: "返回" }).click();
  await page.waitForURL("**/products", { timeout: 4000 });
  await wait(800);
  await see("只留适合你的");
});

await step("不存在商品 id → 空态可回到货架", async () => {
  await page.goto(`${BASE}/#/product/prod-999`, { waitUntil: "domcontentloaded" });
  await wait(1000);
  await see("这瓶暂时找不到");
  await page.getByRole("button", { name: "回到精选货架" }).click();
  await page.waitForURL("**/products", { timeout: 4000 });
  await wait(800);
  await see("只留适合你的");
});

await step("详情页信息区块完整（品牌/规格/成分/发质/用法/注意/评价）", async () => {
  await page.goto(`${BASE}/#/product/prod-001`, { waitUntil: "domcontentloaded" });
  await wait(1000);
  await see("清序实验室", 2000);
  await see("No.01 · 日常净澈系列", 2000);
  await see("400ml", 2000);
  await see("109", 2000);
  await see("PCA 锌", 2000);
  await see("Zinc PCA", 2000);
  await see("适用发质", 2000);
  await see("控油净澈", 2000);
  await see("这样用，刚刚好", 2000);
  await see("注意事项", 2000);
  await see("水杨酸", 2000);
  await see("示例评价", 2000);
  await see("阿梨", 2000);
  const formulaRows = await page.locator(".formula__row").count();
  if (formulaRows < 3) throw new Error(`成分表只有 ${formulaRows} 行`);
  const usageRows = await page.locator(".ritual li").count();
  if (usageRows < 3) throw new Error(`用法只有 ${usageRows} 步`);
  const reviewCards = await page.locator(".review").count();
  if (reviewCards < 2) throw new Error(`评价只有 ${reviewCards} 条`);
});

await step("演示标注：列表页与详情页各一处且措辞一致", async () => {
  await page.goto(`${BASE}/#/products`, { waitUntil: "domcontentloaded" });
  await wait(900);
  await see("演示数据", 2000);
  const listNotice = await page.locator(".products-demo").innerText();
  if (!listNotice.includes("虚构")) throw new Error(`列表演示标注未说明虚构：${listNotice}`);
  await page.locator(".pcard").first().click();
  await page.waitForURL("**/product/**", { timeout: 4000 });
  await wait(900);
  const detailNotice = await page.locator(".detail-demo").innerText();
  if (!detailNotice.includes("演示")) throw new Error(`详情演示标注异常：${detailNotice}`);
  if (!detailNotice.includes("虚构")) throw new Error(`详情演示标注未说明虚构：${detailNotice}`);
});

await step("购买入口诚实：不出现「已复制」，改为演示说明弹层", async () => {
  await page.goto(`${BASE}/#/product/prod-003`, { waitUntil: "domcontentloaded" });
  await wait(1000);
  const cta = await page.locator(".buybar__cta").innerText();
  if (cta.includes("旗舰店")) throw new Error(`购买按钮仍在承诺官方旗舰店：${cta}`);
  await page.locator(".buybar__cta").click();
  await wait(600);
  await see("演示商品说明", 3000);
  await see("没有购买链接", 3000);
  const body = await page.locator(".purchase-sheet").innerText();
  if (body.includes("已复制")) throw new Error("购买弹层仍出现「已复制」");
  if (body.includes("已跳转")) throw new Error("购买弹层仍出现「已跳转」");
  await shot("product-detail-purchase");
  await page.getByRole("button", { name: "知道了" }).click();
  await wait(400);
  const leftover = await page.getByText("已复制", { exact: false }).count();
  if (leftover > 0) throw new Error("页面仍出现「已复制」文案");
});

await step("6 个商品逐一直链可达且关键区块齐全", async () => {
  for (const id of ["prod-001", "prod-002", "prod-003", "prod-004", "prod-005", "prod-006"]) {
    await page.goto(`${BASE}/#/product/${id}`, { waitUntil: "domcontentloaded" });
    await wait(800);
    const name = (await detailName()).trim();
    if (!name) throw new Error(`${id} 详情标题为空`);
    const rows = await page.locator(".formula__row").count();
    if (rows < 3) throw new Error(`${id} 成分表 ${rows} 行`);
    const tags = await page.locator(".detail-tags .tag").count();
    if (tags < 1) throw new Error(`${id} 适用发质标签缺失`);
    const demo = await page.locator(".detail-demo").count();
    if (demo === 0) throw new Error(`${id} 缺少演示标注`);
  }
});

console.log("\nConsole errors:", errors.length ? errors : "none");
fs.writeFileSync(
  path.join(OUT, "g-detail-report.json"),
  JSON.stringify({ results, errors }, null, 2),
);
const failed = results.filter((r) => !r.ok);
console.log(`\nRESULT: ${results.length - failed.length}/${results.length} passed`);
if (failed.length || errors.length) process.exitCode = 1;
await browser.close();
