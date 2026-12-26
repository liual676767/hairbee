import { chromium } from "playwright-core";
import fs from "node:fs";
import path from "node:path";

const BASE = process.env.QA_BASE || "http://127.0.0.1:5188";
const EDGE = "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe";
const OUT = path.resolve("docs/qa/flows");
fs.mkdirSync(OUT, { recursive: true });

const results = [];
const fail = (name, error) => {
  results.push({ name, ok: false, error: String(error).slice(0, 300) });
  console.log(`✗ ${name}: ${String(error).slice(0, 200)}`);
};
const pass = (name, extra = "") => {
  results.push({ name, ok: true });
  console.log(`✓ ${name}${extra ? " — " + extra : ""}`);
};

const browser = await chromium.launch({ executablePath: EDGE, headless: true });
const ctx = await browser.newContext({ viewport: { width: 390, height: 844 }, deviceScaleFactor: 2, isMobile: true, hasTouch: true });
const page = await ctx.newPage();
const consoleErrors = [];
page.on("console", (m) => {
  if (m.type() === "error") consoleErrors.push(m.text().slice(0, 240));
});
page.on("pageerror", (e) => consoleErrors.push(`PAGEERROR ${e.message.slice(0, 240)}`));

const wait = (ms) => page.waitForTimeout(ms);
const see = async (text, timeout = 5000) => {
  await page.getByText(text, { exact: false }).first().waitFor({ timeout });
};
const shot = async (name) => page.screenshot({ path: path.join(OUT, `${name}.png`) });

const run = async () => {
  /* ---------- 1. 首页 → 拍照 → 问卷 → 分析 → 报告 ---------- */
  await page.goto(`${BASE}/#/home`, { waitUntil: "domcontentloaded" });
  await wait(1200);
  await see("读懂每一根发丝");
  await see("让每一次洗护，都更适合你");
  await see("演示模式");
  if (await page.locator(".returning").count() || /综合状态|连续打卡|上次检测/.test(await page.locator("main").innerText())) throw new Error("初访出现预置个人记录");
  pass("首页加载", "初访隐藏预置记录");
  await page.getByRole("link", { name: "开始发质检测" }).click();
  await page.waitForURL("**/detect/photo", { timeout: 4000 });
  await wait(600);
  await see("让头皮，先说话");
  pass("首页 CTA → 拍照检测页");

  // 未选照片时：主 CTA 应为真禁用（比「点了不跳转」更严格），并给出禁用原因
  const nextCta = page.getByRole("button", { name: /下一步 · 回答 8 道小题/ });
  if (!(await nextCta.isDisabled())) throw new Error("未选照片时「下一步」应为 disabled");
  const ctaReason = await page.locator("#photo-next-reason").first().innerText().catch(() => "");
  if (!/勾选|照片|授权/.test(ctaReason)) throw new Error(`禁用原因文案未说明缺什么：${ctaReason}`);
  pass("未选照片时 CTA 禁用并给出原因");

  // 真实文件上传路径
  await page.locator('input[type="file"]').first().setInputFiles(path.resolve("public/assets/bee.png"));
  await wait(700);
  await page.locator(".frame__img").waitFor({ timeout: 3000 });
  pass("真实图片上传与预览");
  await shot("photo-uploaded");

  // 改用示例照片
  await page.getByRole("button", { name: /使用示例照片体验/ }).click();
  await wait(500);
  await see("示例照片");
  await shot("photo-sample");
  pass("示例照片载入");

  // 有照片但未勾选授权：CTA 仍应为禁用（授权是硬前置）
  if (!(await nextCta.isDisabled())) throw new Error("未勾选照片授权时「下一步」应为 disabled");
  await page.locator(".consent__box").click();
  await wait(350);
  const consentChecked = await page.locator(".consent").getAttribute("aria-checked");
  if (consentChecked !== "true") throw new Error("照片授权勾选未生效");
  if (await nextCta.isDisabled()) throw new Error("已勾选授权后「下一步」仍为禁用");
  pass("照片授权必须显式勾选（未勾选时 CTA 禁用）");

  await page.getByRole("button", { name: /下一步 · 回答 8 道小题/ }).click();
  await page.waitForURL("**/detect/quiz", { timeout: 4000 });
  await wait(600);
  await see("洗完头多久开始明显出油");
  pass("进入发质问卷");

  const answers = ["约 2 天", "基本舒适", "几乎没有", "没有", "隔天一次", "气候相对温和稳定", "偶尔熬夜或压力大", "80–120 元"];
  for (let i = 0; i < answers.length; i += 1) {
    await page.locator(".opt", { hasText: answers[i] }).first().click();
    await wait(i === answers.length - 1 ? 350 : 520);
  }
  await shot("quiz-answered");
  await page.getByRole("button", { name: /生成我的发质报告/ }).click();
  await page.waitForURL("**/detect/analyzing", { timeout: 4000 });
  await wait(1300);
  await shot("analyzing-flow");
  pass("问卷作答 → 分析进度页");
  await page.waitForURL("**/report**", { timeout: 9000 });
  await wait(1700);
  await see("净澈控油");
  await see("兼顾蓬松平衡");
  const reportTop = await page.locator(".hero-card__score").innerText();
  if (!reportTop.includes("82")) throw new Error(`新报告分数应为 82，实际 ${reportTop}`);
  await see("刚刚生成");
  await shot("report-fresh");
  pass("分析完成 → 自动跳转新报告（82 分）");

  await page.getByRole("button",{name:"首页",exact:true}).click();
  await page.locator(".returning").waitFor({timeout:4000});
  await page.reload();
  await page.locator(".returning").filter({hasText:"净澈控油"}).waitFor({timeout:4000});
  pass("回访显示刚完成的本地问卷");
  /* ---------- 2. 个人中心：数据同步、打卡、绑定手机号 ---------- */
  await page.getByRole("link", { name: "我的", exact:true }).click();
  await page.waitForURL("**/profile", { timeout: 4000 });
  await wait(900);
  await see("我的发小蜜");
  const statsBefore = await page.locator(".mcard__stats").innerText();
  if (!statsBefore.includes("150") || !statsBefore.includes("5")) {
    throw new Error(`报告后个人中心数据未同步：${statsBefore.replace(/\n/g, " ")}`);
  }
  pass("个人中心同步：蜜豆 150、报告 5", statsBefore.replace(/\n/g, " "));

  await page.getByRole("button", { name: "立即打卡" }).click();
  await wait(700);
  await see("今日已打卡");
  const statsAfter = await page.locator(".mcard__stats").innerText();
  if (!statsAfter.includes("170")) throw new Error(`打卡后蜜豆应为 170，实际 ${statsAfter.replace(/\n/g, " ")}`);
  await shot("profile-checked");
  pass("立即打卡：+20 蜜豆、按钮状态切换、第 7 天解锁");

  // 绑定手机号：非法 → 提示；合法 → 脱敏显示
  await page.getByRole("button", { name: "绑定手机号" }).click();
  await wait(500);
  await page.locator(".bind__field input").fill("12345");
  await page.getByRole("button", { name: "确认绑定" }).click();
  await wait(400);
  await see("请输入正确的 11 位手机号");
  await page.locator(".bind__field input").fill("13812345678");
  await page.getByRole("button", { name: "确认绑定" }).click();
  await wait(800);
  await see("已绑定 138****5678");
  await shot("profile-bound");
  pass("绑定手机号校验与脱敏展示");

  // 收藏弹层
  await page.locator(".mcard__stats button", { hasText: "收藏" }).click();
  await wait(800);
  await see("我的收藏");
  const favCount = await page.locator(".fav").count();
  if (favCount < 2) throw new Error(`收藏弹层商品数量异常：${favCount}`);
  await page.getByRole("button", { name: "关闭" }).click();
  await wait(500);
  pass("收藏弹层列表", `${favCount} 款`);

  /* ---------- 3. 商品推荐：搜索 / 筛选 / 排序 / 收藏 ---------- */
  await page.getByRole("button", { name: "推荐" }).click();
  await page.waitForURL("**/products", { timeout: 4000 });
  await wait(900);
  await see("只留适合你的");
  if ((await page.locator(".pcard").count()) !== 6) throw new Error("初始商品数应为 6");
  pass("商品推荐页加载", "6 款商品");

  await page.locator(".products-search input").fill("泛醇");
  await wait(700);
  const searchCount = await page.locator(".pcard").count();
  if (searchCount !== 4) throw new Error(`搜索「泛醇」应得 4 款，实际 ${searchCount}`);
  pass("搜索成分「泛醇」", `${searchCount} 款`);

  await page.getByRole("button", { name: "舒缓敏感" }).click();
  await wait(700);
  const filteredCount = await page.locator(".pcard").count();
  if (filteredCount !== 2) throw new Error(`「舒缓敏感」筛选应得 2 款，实际 ${filteredCount}`);
  await shot("products-filtered");
  pass("分类筛选：舒缓敏感", `${filteredCount} 款`);

  await page.locator(".products-search__clear").click();
  await page.getByRole("button", { name: "全部", exact: true }).click();
  await wait(700);
  // 排序交互已从「单按钮循环切换」改为「打开弹层直接选择」（见 products 页 sortSheet）
  await page.locator(".products-sort").click();
  const sortSheet = page.locator(".sortlist");
  await sortSheet.waitFor({ state: "visible", timeout: 5000 });
  await page.locator(".sortlist__row", { hasText: "价格从高到低" }).click();
  await wait(700);
  const firstAfterSort = await page.locator(".pcard__name").first().innerText();
  if (!firstAfterSort.includes("净屑周期")) throw new Error(`价格降序首位应为净屑周期，实际 ${firstAfterSort}`);
  await shot("products-sorted");
  pass("排序切换：价格从高到低（弹层直选）", firstAfterSort);

  await page.locator(".pcard__fav").first().click();
  await wait(500);
  await see("已收藏，可在个人中心查看");
  pass("商品收藏交互");

  await page.locator(".pcard").first().click();
  await page.waitForURL("**/product/prod-003", { timeout: 4000 });
  await wait(900);
  await see("净屑周期调理洗发液");
  await see("为什么它适合你");
  await shot("product-detail-003");
  // 演示商品没有购买链接：CTA 必须真禁用（不是看起来像能点），且常驻说明无真实购买链接
  const buyCta = page.locator(".buybar__cta");
  const buyText = await buyCta.innerText();
  if (buyText.includes("旗舰店")) throw new Error(`购买按钮仍在承诺跳到官方旗舰店：${buyText}`);
  if (!(await buyCta.isDisabled())) throw new Error("演示态购买按钮应为 disabled（当前仍可点击）");
  const buyNote = await page.locator(".buybar__note").innerText();
  if (!buyNote.includes("无真实购买链接")) throw new Error(`缺少常驻购买说明，实际：${buyNote}`);
  // 禁用按钮不可点击，改为从商品说明入口核对文案（不得伪造「已复制」）
  await page.locator(".buybar__note--link").click();
  await wait(600);
  await see("演示商品说明");
  await see("没有购买链接");
  const purchaseText = await page.locator(".purchase-sheet").innerText();
  if (purchaseText.includes("已复制")) throw new Error("购买说明仍伪造「已复制」");
  await shot("product-detail-buy");
  await page.getByRole("button", { name: "知道了" }).click();
  await wait(400);
  pass("商品详情页与购买说明（演示态，CTA 已禁用 + 常驻说明）", buyNote.replace(/\n/g, " "));

  /* ---------- 4. 成分速查 ---------- */
  await page.goto(`${BASE}/#/ingredients`, { waitUntil: "domcontentloaded" });
  await wait(1100);
  await see("看懂瓶身上的");
  await page.locator(".ing-search input").fill("水杨酸");
  await wait(600);
  const ingCount = await page.locator(".ing").count();
  if (ingCount !== 1) throw new Error(`搜索「水杨酸」应得 1 条，实际 ${ingCount}`);
  await page.locator(".ing__head").first().click();
  await wait(500);
  await see("它是什么");
  await shot("ingredients-search");
  pass("成分搜索与手风琴展开", "水杨酸");

  await page.locator(".ing-search button").click();
  await page.locator(".ing-tab", { hasText: "友好" }).click();
  await wait(600);
  const goodCount = await page.locator(".ing").count();
  if (goodCount !== 8) throw new Error(`「友好」成分应得 8 条，实际 ${goodCount}`);
  await shot("ingredients-good");
  pass("成分分类筛选：友好", `${goodCount} 种`);

  /* ---------- 5. AI 洗护顾问 ---------- */
  await page.goto(`${BASE}/#/advisor`, { waitUntil: "domcontentloaded" });
  await wait(1000);
  await see("AI 洗护顾问");
  await page.locator(".starter", { hasText: "读懂我的报告" }).click();
  await wait(1500);
  await see("置信度");
  await shot("advisor-report");
  pass("顾问问答：报告解读");

  const input = page.locator(".composer__bar input");
  await input.fill("为什么给我推荐这款？");
  await page.locator(".composer__send").click();
  await wait(1700);
  await see("匹配度");
  const chatCards = await page.locator(".chatp").count();
  if (chatCards < 3) throw new Error(`推荐理由回复应包含 3 张商品卡，实际 ${chatCards}`);
  await shot("advisor-reply");
  pass("顾问问答：推荐理由 + 商品卡", `${chatCards} 张商品卡`);

  await input.fill("水杨酸安全吗？");
  await page.locator(".composer__send").click();
  await wait(1700);
  await see("不是“不能用”");
  await page.locator(".msg__ing").last().waitFor({ timeout: 3000 });
  await shot("advisor-ingredient");
  pass("顾问问答：成分咨询 + 成分速查入口");

  await page.locator(".chatp").first().click();
  await page.waitForURL("**/product/**", { timeout: 4000 });
  await wait(800);
  pass("顾问消息内商品卡跳转详情", page.url().split("#")[1]);

  /* ---------- 6. 历史报告与趋势 ---------- */
  await page.goto(`${BASE}/#/history`, { waitUntil: "domcontentloaded" });
  await wait(1100);
  await see("每一次检测");
  const hCount = await page.locator(".hcard").count();
  if (hCount !== 5) throw new Error(`历史报告应为 5 份，实际 ${hCount}`);
  const statText = await page.locator(".stats").innerText();
  await shot("history-all");
  pass("历史报告列表与统计", `${hCount} 份 · ${statText.replace(/\n/g, " ")}`);

  await page.locator(".history-filters .chip", { hasText: "控油" }).click();
  await wait(500);
  const oilCount = await page.locator(".hcard").count();
  if (oilCount < 2) throw new Error(`控油筛选数量异常：${oilCount}`);
  await page.locator(".hcard").nth(1).click();
  await page.waitForURL("**/report", { timeout: 4000 });
  await wait(1300);
  await see("净澈控油");
  await shot("report-older");
  pass("筛选并打开历史报告", `控油 ${oilCount} 份，已切换查看旧报告`);

  /* ---------- 7. 养护打卡页（重置为连续 6 天的演示状态） ---------- */
  await page.evaluate(() => window.__fxmReset && window.__fxmReset());
  await page.goto(`${BASE}/#/checkin`, { waitUntil: "domcontentloaded" });
  await wait(1100);
  await see("21 天，把头皮");
  await page.locator(".task").first().click();
  await wait(500);
  await see("1 / 3");
  await page.getByRole("button", { name: /完成今日打卡/ }).click();
  await wait(700);
  await see("今日已打卡");
  await see("已解锁");
  await shot("checkin-done");
  pass("打卡页：清单勾选 + 打卡 + 阶段权益解锁");

  /* ---------- 8. 报告分享海报 ---------- */
  await page.goto(`${BASE}/#/report`, { waitUntil: "domcontentloaded" });
  await wait(1400);
  await page.getByRole("button", { name: "分享报告" }).click();
  await wait(700);
  await see("长按识别，测测你的发质");
  await shot("report-share");
  await page.getByRole("button", { name: "保存海报" }).click();
  await wait(500);
  // 演示环境不导出图片，只给出诚实提示（不伪造「已保存到相册」）
  await see("未实现图片导出");
  await page.getByRole("button", { name: "关闭" }).click();
  await wait(500);
  pass("分享海报弹层与保存提示（演示态如实说明）");

  /* ---------- 9. 拍照页跳过照片 → 问卷 ---------- */
  await page.goto(`${BASE}/#/detect/photo`, { waitUntil: "domcontentloaded" });
  await wait(900);
  await page.getByRole("button", { name: /跳过照片，仅做问卷/ }).click();
  await page.waitForURL("**/detect/quiz**", { timeout: 4000 });
  await wait(500);
  pass("跳过照片，仅做问卷路径可用");

  console.log("\nConsole errors:", consoleErrors.length ? consoleErrors : "none");
  if (consoleErrors.length) results.push({ name: "console-errors", ok: false, error: consoleErrors.join(" | ") });
  fs.writeFileSync(path.join(OUT, "e2e-report.json"), JSON.stringify(results, null, 2));
  const failed = results.filter((r) => !r.ok);
  console.log(`\nRESULT: ${results.length - failed.length}/${results.length} passed`);
  if (failed.length) process.exitCode = 1;
};

try {
  await run();
} catch (err) {
  fail("E2E 流程中断", err);
  try {
    await shot("e2e-failure");
    console.log("当前 URL:", page.url());
  } catch {}
  fs.writeFileSync(path.join(OUT, "e2e-report.json"), JSON.stringify(results, null, 2));
  process.exitCode = 1;
} finally {
  await browser.close();
}
