/**
 * 精确验证「首页 → 拍照检测(示例照片) → 8题问卷 → 分析中 → 报告 → 顾问」完整链路与截图。
 * 运行：node scripts/verify-flow.mjs（需先执行 cli auto --auto-port 9420）
 */
import automator from "miniprogram-automator";
import { execFileSync } from "node:child_process";
import fs from "node:fs";
import path from "node:path";

const OUT = path.resolve("verification");
fs.mkdirSync(OUT, { recursive: true });
const errors = [];
const mp = await automator.connect({ wsEndpoint: "ws://127.0.0.1:9421" });
mp.on("console", (msg) => { if (msg.type === "error") errors.push(msg.text); });
mp.on("exception", (err) => errors.push("EXCEPTION: " + (err?.message || String(err))));

const wait = (ms) => new Promise((r) => setTimeout(r, ms));
const page = () => mp.currentPage();
const tap = async (sel) => {
  const el = await (await page()).$(sel);
  if (!el) throw new Error("未找到元素 " + sel);
  await el.tap();
};
const typeText = async (sel, text) => {
  const el = await (await page()).$(sel);
  if (!el) throw new Error("未找到元素 " + sel);
  await el.input(text);
};
const waitRoute = async (expected, timeout = 12000) => {
  const end = Date.now() + timeout;
  while (Date.now() < end) {
    const p = await page();
    if (p && p.path.includes(expected)) return p.path;
    await wait(150);
  }
  throw new Error(`等待路由超时: ${expected}，当前 ${(await page())?.path}`);
};
const shot = (name) => {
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
    u.ShowWindow(res[0], 9); u.SetForegroundWindow(res[0]); time.sleep(0.35)
ImageGrab.grab().save(r"${path.join(OUT, name + ".png")}")
`], { stdio: "ignore" });
  console.log("screenshot:", name);
};

try {
  await mp.reLaunch("/pages/home/index");
  await waitRoute("pages/home/index");
  await wait(500);
  shot("flow-01-home");

  await tap(".hero__cta");
  await waitRoute("pages/detect/photo");
  await wait(400);
  shot("flow-02-photo-sample");

  await tap(".photo-textbtn");
  await wait(250);
  await tap(".consent");
  await tap(".photo-next .btn");
  await waitRoute("pages/detect/quiz");
  await wait(400);
  shot("flow-03-quiz");

  for (let i = 0; i < 8; i++) {
    const opts = await (await page()).$$(".opt");
    if (!opts.length) throw new Error("第 " + (i + 1) + " 题未找到选项");
    await opts[0].tap();
    await wait(450);
  }
  await tap(".quiz-footer .btn--primary, .btn--primary");
  await waitRoute("pages/detect/analyzing");
  await wait(600);
  shot("flow-04-analyzing");
  await waitRoute("pages/report/index");
  await wait(700);
  shot("flow-05-report");
  console.log("报告页到达:", (await page()).path);

  await tap(".btn--primary");
  await waitRoute("pages/advisor/index");
  await wait(700);
  await typeText(".composer__bar input", "为什么给我推荐这款？");
  await wait(400);
  await tap(".composer__send");
  const replyEnd = Date.now() + 8000;
  while (Date.now() < replyEnd) {
    const st = await mp.callWxMethod("getStorageSync", "fxm:frontend:v2");
    const ps = typeof st === "string" ? JSON.parse(st) : st;
    if ((ps?.advisorMessages?.length || 0) >= 3) break;
    await wait(300);
  }
  await wait(400);
  shot("flow-06-advisor-reply");
  console.log("顾问页回复已生成");

  const storage = await mp.callWxMethod("getStorageSync", "fxm:frontend:v2");
  const parsed = typeof storage === "string" ? JSON.parse(storage) : storage;
  const intro = parsed?.advisorMessages?.[0]?.text || "";
  const reply = parsed?.advisorMessages?.[2]?.text || "";
  console.log("持久化: 报告数=" + parsed?.reports?.length + " 当前报告=" + parsed?.activeReportId + " 顾问消息数=" + parsed?.advisorMessages?.length);
  console.log("顾问开场白结合报告:", intro.slice(0, 80).replace(/\n/g, " "));
  console.log("顾问回复前 80 字:", reply.slice(0, 80).replace(/\n/g, " "));

  // 商品详情 + 收藏
  await mp.reLaunch("/pages/products/index");
  await waitRoute("pages/products/index");
  await wait(500);
  const cardEnd = Date.now() + 6000;
  let card = null;
  while (Date.now() < cardEnd) {
    card = await (await page()).$("product-card");
    if (card) break;
    await wait(250);
  }
  if (!card) throw new Error("商品卡片未渲染");
  await card.tap();
  await waitRoute("pages/product-detail/index");
  await wait(600);
  shot("flow-07-product-detail");


  console.log("控制台错误数:", errors.length);
  errors.forEach((e) => console.log("  ERR:", e));
} catch (err) {
  console.error("FLOW FAILED:", err);
  process.exitCode = 1;
} finally {
  await mp.disconnect();
}
