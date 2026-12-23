/**
 * 录制功能演示视频：驱动完整流程 + 窗口截屏批量抓帧（裁剪模拟器区域），合成 MP4。
 * 运行：node scripts/record-demo.mjs（需先执行 cli auto --auto-port 9420）
 */
import automator from "miniprogram-automator";
import fs from "node:fs";
import path from "node:path";
import { execFileSync } from "node:child_process";

const OUT = path.resolve("verification");
const FRAMES = path.join(OUT, "frames-" + Date.now());
fs.mkdirSync(FRAMES, { recursive: true });

// 模拟器手机画面区域（1920x1080 桌面坐标）
const CROP = [458, 110, 623, 477];

const mp = await automator.connect({ wsEndpoint: "ws://127.0.0.1:9421" });
const wait = (ms) => new Promise((r) => setTimeout(r, ms));
const page = () => mp.currentPage();

// 批量抓帧：一次 python 调用抓 n 帧，间隔 interval 秒
let idx = 0;
const capN = async (n = 1, interval = 0.4) => {
  const files = [];
  for (let i = 0; i < n; i++) files.push(path.join(FRAMES, `f${String(idx++).padStart(4, "0")}.png`));
  execFileSync("python", ["-c", `
import time
from PIL import ImageGrab
files = ${JSON.stringify(files)}
crop = (${CROP.join(",")})
for i, f in enumerate(files):
    if i: time.sleep(${interval})
    ImageGrab.grab().crop(crop).save(f)
`], { stdio: "ignore" });
  return files;
};
const cap = (hold = 900) => capN(Math.max(1, Math.round(hold / 400)), 0.4);

const waitRoute = async (expected, timeout = 12000) => {
  const end = Date.now() + timeout;
  while (Date.now() < end) {
    const p = await page();
    if (p && p.path.includes(expected)) return p.path;
    await wait(120);
  }
  throw new Error("等待路由超时: " + expected);
};
const withTimeout = (promise, ms, label) =>
  Promise.race([promise, new Promise((_, rej) => setTimeout(() => rej(new Error("超时: " + label)), ms))]);
const tap = async (sel) => {
  const el = await withTimeout((await page()).$(sel), 8000, "查找 " + sel);
  if (!el) throw new Error("未找到元素 " + sel);
  await withTimeout(el.tap(), 8000, "点击 " + sel);
};
const safe = async (label, fn) => {
  try {
    await fn();
    console.log("OK:", label);
  } catch (e) {
    console.log("SKIP:", label, "-", e.message?.slice(0, 80));
    await capN(2);
  }
};

try {
  // 全局 7 分钟看门狗：超时则放弃剩余步骤，直接用已捕获帧合成
  await withTimeout((async () => {
  // 前置开发者工具窗口
  execFileSync("python", ["-c", `
import ctypes, time
u = ctypes.windll.user32
res = []
@ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)
def cb(h, l):
    n = u.GetWindowTextLengthW(h)
    if n:
        b = ctypes.create_unicode_buffer(n + 1); u.GetWindowTextW(h, b, n + 1)
        if u.IsWindowVisible(h) and "HairBee" in b.value: res.append(h)
    return True
u.EnumWindows(cb, 0)
if res:
    u.ShowWindow(res[0], 3); u.SetForegroundWindow(res[0]); time.sleep(0.8)
`], { stdio: "ignore" });

  // 1. 首页
  await mp.reLaunch("/pages/home/index");
  await waitRoute("pages/home/index");
  await wait(800);
  await capN(4, 0.7);

  // 2. 拍照检测：示例照片
  await tap(".hero__cta");
  await waitRoute("pages/detect/photo");
  await wait(600);
  await capN(3, 0.6);
  await tap(".photo-textbtn");
  await wait(900);
  await capN(3, 0.6);
  await tap(".consent");
  await wait(250);
  await tap(".photo-next .btn");
  await waitRoute("pages/detect/quiz");

  // 3. 八题问卷
  for (let i = 0; i < 8; i++) {
    const opts = await (await page()).$$(".opt");
    if (!opts.length) throw new Error("第 " + (i + 1) + " 题未找到选项");
    await opts[0].tap();
    await wait(500);
    await capN(i === 7 ? 3 : 2, 0.45);
  }
  await tap(".quiz-footer .btn--primary, .btn--primary");

  // 4. 分析中
  await waitRoute("pages/detect/analyzing");
  await wait(400);
  await capN(6, 0.45);
  await waitRoute("pages/report/index", 20000);

  // 5. 发质报告
  await wait(700);
  await capN(4, 0.55);
  await safe("报告滚动查看", async () => {
    await mp.pageScrollTo(900);
    await wait(600);
    await capN(3, 0.55);
    await mp.pageScrollTo(0);
    await wait(400);
  });

  // 6. AI 顾问对话（结合最近报告）
  await tap(".btn--primary");
  await waitRoute("pages/advisor/index");
  await wait(700);
  await capN(3, 0.6);
  const inputEl = await (await page()).$(".composer__bar input");
  await inputEl.input("为什么给我推荐这款？");
  await wait(500);
  await capN(2, 0.5);
  await tap(".composer__send");
  const replyEnd = Date.now() + 9000;
  while (Date.now() < replyEnd) {
    const st = await mp.callWxMethod("getStorageSync", "fxm:frontend:v2");
    const ps = typeof st === "string" ? JSON.parse(st) : st;
    if ((ps?.advisorMessages?.length || 0) >= 3) break;
    await wait(280);
    if (Date.now() % 900 < 280) await capN(1, 0.2);
  }
  await wait(500);
  await capN(4, 0.6);

  // 7. 商品推荐 + 详情
  await mp.reLaunch("/pages/products/index");
  await waitRoute("pages/products/index");
  await wait(700);
  await capN(3, 0.6);
  let card = null;
  const cardEnd = Date.now() + 6000;
  while (Date.now() < cardEnd) {
    card = await (await page()).$("product-card");
    if (card) break;
    await wait(250);
  }
  if (!card) throw new Error("商品卡片未渲染");
  try {
    await withTimeout(card.tap(), 8000, "点击商品卡片");
  } catch {
    // 兜底：点击卡片内部节点
    const wrappers = await (await page()).$$(".products-list > *");
    const inner = await wrappers[1].$(".pcard");
    if (!inner) throw new Error("商品卡片内部节点未找到");
    await withTimeout(inner.tap(), 8000, "点击商品卡片内部");
  }
  await waitRoute("pages/product-detail/index");
  await wait(700);
  await capN(4, 0.6);

  // 8. 历史报告 / 打卡 / 个人中心
  for (const [route, label] of [
    ["/pages/history/index", "历史报告"],
    ["/pages/checkin/index", "21天打卡"],
    ["/pages/profile/index", "个人中心"],
  ]) {
    await safe(label, async () => {
      await mp.reLaunch(route);
      await waitRoute(route.slice(1));
      await wait(600);
      await capN(2, 0.55);
      await mp.pageScrollTo(700);
      await wait(500);
      await capN(1, 0.5);
      await mp.pageScrollTo(0);
      await wait(300);
      await capN(1, 0.5);
    });
  }

  console.log("总帧数:", idx);
  })(), 7 * 60 * 1000, "全局录制看门狗");
} catch (err) {
  console.error("RECORD FAILED:", err.message || err);
  process.exitCode = 1;
}

// 合成视频（每帧 0.25s → 4fps）
const frames = fs.readdirSync(FRAMES).filter((f) => f.endsWith(".png")).sort();
execFileSync("python", ["-c", `
import io, sys, subprocess, imageio_ffmpeg
from PIL import Image
frames = ${JSON.stringify(frames.map((f) => path.join(FRAMES, f)))}
fps = 4
w, h = Image.open(frames[0]).size
scale_w, scale_h = 540, round(h * 540 / w / 2) * 2
ff = imageio_ffmpeg.get_ffmpeg_exe()
p = subprocess.Popen([ff, "-y", "-f", "image2pipe", "-framerate", str(fps), "-i", "-",
    "-vf", "scale=%d:%d" % (scale_w, scale_h), "-pix_fmt", "yuv420p", "-c:v", "libx264",
    "-preset", "veryfast", "-crf", "23", "-movflags", "+faststart",
    r"${path.join(OUT, "hairbee-demo.mp4")}"],
    stdin=subprocess.PIPE, stderr=subprocess.DEVNULL)
for f in frames:
    buf = io.BytesIO()
    Image.open(f).save(buf, format="PNG")
    p.stdin.write(buf.getvalue())
p.stdin.close()
sys.exit(p.wait())
`], { stdio: ["ignore", "ignore", "inherit"] });
console.log("VIDEO DONE:", path.join(OUT, "hairbee-demo.mp4"), "时长约", Math.round(frames.length / 4), "秒");
