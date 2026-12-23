/**
 * 微信开发者工具自动化流程验证 + 模拟器截图（桌面抓屏）。
 * 运行：node scripts/verify-mp.mjs（需先执行 cli auto --auto-port 9420）
 */
import automator from "miniprogram-automator";
import { execFileSync } from "node:child_process";
import fs from "node:fs";
import path from "node:path";

const OUT = path.resolve("verification");
fs.mkdirSync(OUT, { recursive: true });

const errors = [];
const mp = await automator.connect({ wsEndpoint: "ws://127.0.0.1:9421" });
mp.on("console", (msg) => {
  if (msg.type === "error") errors.push(msg.text);
});
mp.on("exception", (err) => errors.push("EXCEPTION: " + (err?.message || String(err))));

const wait = (ms) => new Promise((r) => setTimeout(r, ms));
const page = () => mp.currentPage();
const tap = async (sel) => {
  const el = await (await page()).$(sel);
  if (!el) throw new Error("element not found: " + sel);
  await el.tap();
};
const typeText = async (sel, text) => {
  const el = await (await page()).$(sel);
  if (!el) throw new Error("element not found: " + sel);
  await el.input(text);
};

const shot = async (name) => {
  try {
    execFileSync("python", ["-c", `
import ctypes, time
from PIL import ImageGrab
u = ctypes.windll.user32
res = []
@ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)
def cb(h, l):
    n = u.GetWindowTextLengthW(h)
    if n:
        b = ctypes.create_unicode_buffer(n+1); u.GetWindowTextW(h, b, n+1)
        if u.IsWindowVisible(h) and "发小蜜 HairBee" in b.value: res.append(h)
    return True
u.EnumWindows(cb, 0)
if res:
    u.ShowWindow(res[0], 9); u.SetForegroundWindow(res[0]); time.sleep(0.4)
ImageGrab.grab().save(r"${path.join(OUT, name + ".png")}")
`], { stdio: "ignore" });
    console.log("screenshot:", name);
  } catch (e) {
    console.log("screenshot failed:", name, e.message);
  }
};

try {
  await wait(1000);
  console.log("initial route:", (await page()).path);
  await shot("01-home");

  // 首页 -> 拍照检测
  await tap(".hero__cta");
  await wait(900);
  console.log("after start:", (await page()).path);
  await shot("02-photo");

  // 使用示例照片 + 勾选同意 + 下一步
  await tap(".photo-textbtn");
  await wait(300);
  await tap(".consent");
  await tap(".photo-next .btn");
  await wait(900);
  console.log("after photo:", (await page()).path);
  await shot("03-quiz");

  // 8 题问卷：每题选第一个选项
  let answered = 0;
  for (let i = 0; i < 8; i++) {
    const opts = await (await page()).$$(".opt");
    if (!opts.length) break;
    await opts[0].tap();
    await wait(500);
    answered++;
  }
  console.log("answered:", answered);
  await wait(500);
  console.log("after quiz:", (await page()).path);
  await shot("04-analyzing");

  // 等待分析过渡完成 -> 报告
  await wait(4200);
  console.log("after analyzing:", (await page()).path);
  await shot("05-report");

  // 报告 -> AI 顾问
  const advisorBtn = await (await page()).$(".report-cta .btn--primary, .btn--primary");
  if (advisorBtn) {
    await advisorBtn.tap();
    await wait(1000);
  } else {
    await mp.navigateTo("/pages/advisor/index");
    await wait(900);
  }
  console.log("advisor route:", (await page()).path);
  const input = await (await page()).$(".composer__bar input");
  if (input) {
    await input.input("为什么给我推荐这款？");
    await tap(".composer__send");
    await wait(1800);
  }
  await shot("06-advisor");

  // 本地存储持久化验证
  const storage = await mp.callWxMethod("getStorageSync", "fxm:frontend:v2");
  const parsed = typeof storage === "string" ? JSON.parse(storage) : storage;
  console.log("storage reports:", parsed?.reports?.length, "active:", parsed?.activeReportId, "messages:", parsed?.advisorMessages?.length);

  // 其他关键页面截图
  for (const [name, route] of [
    ["07-products", "/pages/products/index"],
    ["08-ingredients", "/pages/ingredients/index"],
    ["09-history", "/pages/history/index"],
    ["10-checkin", "/pages/checkin/index"],
    ["11-profile", "/pages/profile/index"],
  ]) {
    await mp.reLaunch(route);
    await wait(800);
    await shot(name);
  }

  console.log("CONSOLE ERRORS:", errors.length);
  errors.forEach((e) => console.log("  ERR:", e));
} catch (err) {
  console.error("VERIFY FAILED:", err);
  process.exitCode = 1;
} finally {
  await mp.disconnect();
}
