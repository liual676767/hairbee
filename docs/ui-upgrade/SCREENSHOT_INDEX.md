# 发小蜜 HairBee 2.0 · 截图索引（SCREENSHOT_INDEX）

> 截图是**验收证据**，不是源码。
> `.gitignore` 已忽略 `docs/ui-upgrade/screenshots/**/*.png` 与 `apps/web/docs/qa/`，因此 PNG 不入库，但**保留在本地磁盘**供复核；本文件记录路径、命令与「看到了什么」。
> 复核方式：按 §3 的命令重新生成即可，脚本已入库。

---

## 1. 目录结构

```text
docs/ui-upgrade/screenshots/
├── home/                     # 第二阶段（Agent A）
│   ├── client-<w>-*.png      # 小程序 H5 产物：320/390/430
│   ├── web-<w>-*.png         # H5 公开站：320/390/430
│   ├── capture-home.mjs      # 截图脚本（已入库）
│   └── web-<w>-qa-report.json
├── detection/                # 第三阶段（Agent B）
│   ├── client-320|390|430/   # 小程序 H5 产物
│   ├── client-390-offline/   # ★ 后端不可达场景，用于验证「报告页死锁已修」
│   ├── web-320|390|430/      # H5 公开站
│   └── *-report.json         # 横溢/裁切/死锁检测指标（已入库）
├── commerce/                 # 第四阶段（Agent C）
│   ├── 320|390/web-390/      # 54 张
│   ├── capture-commerce.mjs  # 截图脚本（已入库）
│   └── capture-report.json
└── client/                   # 第五阶段（主控，统一脚本产出）
    ├── 320|360|375|390|414|430/<page>-full.png / <page>-viewport.png
    └── capture-report.json   # 含 coveredByBar 底栏遮挡指标
```

---

## 2. 关键证据截图（附「看到了什么」）

### 2.1 首页（第二阶段 + 主控修复）

| 截图 | 关键观察 |
|---|---|
| `home/client-home-320-viewport.png` | 修前：主标题与蜜蜂之间约 400px 空白，蜜蜂孤立居中 |
| `client/390/home-viewport.png` | **修后**：首屏 = 品牌区 + 「懂你的发质，选对每一次洗护。」两行 + 蜜蜂 + 「立即检测发质」主按钮 + 「查看洗护方案」次按钮 + 「约 60 秒完成」；四宫格完整可见，不再被 TabBar 压住 |
| `client/390/home-full.png` | 整页：首屏 → 四宫格 → 我的发质档案（演示数据不可用时为一行轻提示 + 重试）→ 今日养护 → 为你推荐 → 科学洗护知识 → 品牌介绍 → 免责声明 |
| `client/320/home-full.png` | 320px：标题两行不折孤字，四宫格四项均单行 |

### 2.2 报告页（第三阶段）

| 截图 | 关键观察 |
|---|---|
| `detection/client-390-offline/report-*.png` | **后端不可达时**：不再永久「正在加载演示报告…」，而是空态 + 重试按钮（脚本判定 `deadlock=false empty=true`） |
| `detection/client-390/report-*.png` | 环形评分（两段半圆遮罩实现）+ 横向特征条形 + 分析依据时间线 + **「风险提示与信息边界」** |
| `web-390/report-top.png`（detection） | H5：深玫红封面 + 金色环 + 「置信度 92% · 规则推导」+ 五信号条 |

### 2.3 检测流程（第三阶段）

| 截图 | 关键观察 |
|---|---|
| `detection/client-390/detect-*.png` | 首屏即出主操作（拍摄/上传 + 仅填问卷）；拍摄须知折叠 |
| `detection/client-390/questionnaire-*.png` | 9 步可点击指示器（已答/当前/未答三态）+ 选中态玫红描边 + 右侧 check |
| `detection/client-390/analyzing` 与 `web-390/analyzing-top.png` | **显式声明「当前为演示进度，非真实模型推理」**（AGENTS.md 硬要求） |

### 2.4 商城与顾问（第四阶段）

| 截图 | 关键观察 |
|---|---|
| `commerce/390/recommend-full.png` | **不再塌陷**：3 张完整演示商品卡（¥89/¥119/¥69），每张有匹配度角标、功效 chip、「演示理由」「演示匹配分 · 规则推导」 |
| `commerce/390/mine-full.png` | 优惠券位置的图标是**清晰的票券图形**（`wallet`），不是空白方块；权益数字只在会员主卡出现一次 |
| `commerce/390/advisor-top.png` | 三处声明：顶部横幅 + 页头声明块 + 输入框上方「未接入大模型」 |
| `web-390/advisor-top.png`（commerce） | **「规则回复」徽标 + 「当前为规则回复（演示），未接入大模型」声明块 + 输入框下同款提示** |
| `web-390/profile-top.png`（commerce） | 权益数字去重；「常用工具」不再被压（修 `--tabbar-space` 后间距 68px） |
| `web-390/product-detail-*.png`（commerce） | 「前往购买」为 disabled + 常驻「演示数据，无真实购买链接 · 查看说明」 |

### 2.5 多尺寸适配（第五阶段，最强证据）

`client/<w>/` 下 6 个宽度 × 11 页 = 66 组 `-full.png` 与 `-viewport.png`：

| 宽度 | 页数 | 横向溢出 | 底栏遮挡 |
|---|---|---|---|
| 320 / 360 / 375 / 390 / 414 / 430 | 11 | **0** | **0** |

`client/capture-report.json` 是逐页逐宽度的原始指标（`vw`、`sw`、`sh`、`barTop`、`covered`、`errors`）。

> ⚠️ **更正**：该文件曾被我在一次单页复验（只跑 home）时覆盖成 3 行，却在提交信息里
> 声称它是「66 次渲染的完整指标」——**这是我的错误陈述**。已重新跑完整 6 宽度 × 11 页
> 并覆盖回完整版本（66 行）。复核方法：`python -c "import json;print(len(json.load(open('docs/ui-upgrade/screenshots/client/capture-report.json'))))"` 应为 66。

---

## 3. 复现命令

```bash
# 1) 小程序 H5 产物
cd apps/client && npm run build:h5:demo
cd dist/build/h5 && python -I -m http.server 5321 --bind 127.0.0.1 &

# 2) 多宽度截图（含底栏遮挡检测）
cd ../../..            # 回到仓库根
cp scripts/ui-capture.mjs apps/web/.cap.mjs
# 把 .cap.mjs 里的 playwright-core 路径改为本仓 apps/web/node_modules
QA_BASE=http://127.0.0.1:5321 node apps/web/.cap.mjs client 320,360,375,390,414,430

# 3) H5 公开站
cd apps/web && npm run build && npx vite preview --host 127.0.0.1 --port 5188 --strictPort &
node scripts/qa-capture.mjs 390 844      # 单页/全量截图 + bad/clip/err 判定
npm run qa:e2e                            # 30 条交互链路

# 4) 各阶段的专用脚本（已入库）
node docs/ui-upgrade/screenshots/capture-home.mjs
node apps/web/scripts/capture-detection.mjs   # 含 offline 死锁检测
node docs/ui-upgrade/screenshots/capture-commerce.mjs
```

> ⚠️ **踩坑记录**：`vite preview` 与 `python -m http.server` 在同一端口上若被**旧进程占着**，会继续提供旧 `dist`，导致「改了代码但截图不变」的假象。本阶段因此误判过两次。复现前务必确认端口无残留进程（`netstat -ano | grep :5188`）。

---

## 4. 未截取的页面（诚实说明）

| 页面 | 原因 |
|---|---|
| 小程序真机 / 微信开发者工具模拟器 | 本机无开发者工具 GUI |
| 管理后台 `apps/admin` 各页 | 本阶段未改动该工程 |
| `apps/web-user-center` 22 页 | 不在本次 UI 升级范围 |
| 微信小程序 `login` / `bind-phone` / `settings` 等子页 | 属于第三/四阶段范围的次级页，Apple A/C 已各自截图，未纳入主控统一批次 |
