# 第二阶段交接 · 首页与品牌视觉

> 分支：`feature/ui-home` · worktree：`D:/hairbee-ui-wt/home`
> 依据：`docs/ui-upgrade/INTEGRATION_PLAN.md` §9 · `DESIGN_BASELINE.md` §10.4 · `COMPONENT_CONTRACTS.md` §1–§3 · `FILE_OWNERSHIP.md` §3.1
> 本文件替代此前同名草稿（`7d6e6aa` → `397968a` 那版），按其 §9 的九节格式重写，并补入 Hero `min-height` 的实际修复。

> **集成入库说明（`feature/ui-integration`，2026-12-26）**：本文是 `feature/ui-home` 分支的交接记录，按内容择取后入库，以下三点与分支现状不同，以本说明为准。
> 1. **入库范围**：按集成分支的 `.gitignore`，`docs/ui-upgrade/screenshots/**/*.png` 与 `home/capture-report.json` 均不入库。§3「新增文件」与 §9.3-4 里列出的截图和 `capture-report*.json` 只存在于本机磁盘；实际入库的是本文件、`capture-home.mjs` 与 `web-{320,390,430}-qa-report.json`。
> 2. **`belowFold` 恒为空的缺陷已修**：分支版 `capture-home.mjs` 在 `if (tabbar) {}` 块内重复声明了 `const belowFold = []`，遮蔽外层数组，`return` 取到的始终是空数组。因此 §7.5 与 §8.2-9 记录的「三档 `belowFold=[]`」**不能**当作「折线以下无遮挡」的证据，只能说明 `overlap=0 / bad=0`（这两项不受影响）。集成分支已删掉内层声明，未重跑采集。
> 3. **脚本含本机绝对路径**：`capture-home.mjs` 的 `playwright-core` import 与输出目录写死为 `D:/hairbee-ui-wt/home/...`，换机器运行需先改这两处。

---

## 1. 完成内容

按 4 个主干 commit 分组；其后自检阶段另有 8 个修补/文档 commit（见 §5），内容并入相应分组。

### 1.1 `eff488b` — 组件与令牌层升级（契约 §1.1–§1.9）

按 `COMPONENT_CONTRACTS.md` 升级 10 个 `Hb*` 组件与 `base.scss`，只新增契约列出的 props/事件/slot，不改已冻结语义：

| 组件 | 实际改动 |
|---|---|
| `HbButton` | `primary` 由渐变改**纯色 `var(--hb-primary)`**；6 个 variant 按契约 §1.2 表格落到令牌（secondary 白底 + `1px solid primary`、soft = `primary-soft` + `primary-dark`、ghost 透明 + `1px solid line`、gold = `accent-soft` + `warning-ink`、danger = `danger` + 白字）；`min-height` 44px 触控红线；禁用 `opacity .45`；按压 `scale(.98)`；图标色改 `currentColor`（小程序内联样式不解析 `var()`）；补 `prefers-reduced-motion` 降级 |
| `HbCard` | 新增 `title` / `subtitle` / `actionText` props、`action` 事件、`header` / `footer` slot（`header` 优先覆盖内置标题行） |
| `HbTag` | 新增 `size`（`sm`=11px / `md`=12px，默认 `sm`）与 `plain`（仅描边）；新增 `.hb-tag--sm/--md/--plain` 样式 |
| `HbEmpty` | 新增 `actionVariant`（`primary` / `soft`，默认 `soft`）与 `imageSrc`（默认 `/static/brand/bee.png`） |
| `HbSectionHead` | 新增 `eyebrow`（英文小标，`0.18em` 字距）、`actionIcon`（无文字时用）、`right` slot（完全自定义右侧） |
| `HbModeBanner` | 新增 `fixed`（`position: sticky` 吸顶）；色值全部改令牌（`warning-soft` / `warning-ink` / `accent`） |
| `HbPage` | 新增 `noTabBar`（只渲染 spacer 不渲染 tabbar）与 `paddedBottom`（默认 `'28px'`）；`showTabBar` / `showSpacer` 分离，结构性避免遮挡 |
| `HbNavBar` | `uni.getSystemInfoSync()` → **`uni.getWindowInfo()`**（保留 `try/catch` 回退 0）；返回图标 `currentColor`；品牌字号/圆角/内边距改令牌 |
| `HbTabBar` | 中间凸起按钮去掉「两层渐变 + 3px 白边」，改**纯色 `var(--hb-primary)` + `var(--hb-shadow-float)`**；图标与文字颜色改由 CSS 令牌驱动 |
| `base.scss` | 字号/行高/圆角/阴影全部改令牌引用；补齐契约 §3.2 工具类（`.hb-press` / `.hb-row` / `.hb-between` / `.hb-col` / `.hb-gap-*` / `.hb-mt-*` / `.hb-muted` / `.hb-body` / `.hb-h1` / `.hb-h2` / `.hb-ellipsis` / `.hb-grid-2`）；小屏只收敛间距不引入新字号 |
| `tokens.scss` | 根选择器 `:root` → **`:root, page`**，规避微信小程序 WXSS 对 `:root` 支持不稳定导致 `var(--hb-*)` 全部失效 |

### 1.2 `12af707` — 小程序首页重写

- **首屏按 `DESIGN_BASELINE §10.4` 收敛**为 5 个元素：品牌区（导航栏 `bee.png` + 「发小蜜」+ `HairBee`）、主标题、主按钮、次按钮、一张品牌图。
- 主标题**逐字**为「懂你的发质，选对每一次洗护。」，断行固定在逗号后两行（`hero__title-line` 各自 `nowrap`），避免 320px 出现「护。」孤字。
- 主按钮「立即检测发质」（`size="lg" icon="scan"`）、次按钮「查看洗护方案」（`variant="secondary"`）、辅助行「约 60 秒完成 · 拍照 + 8 道小题」。
- **演示数据加载失败降级**：原「演示数据暂时无法加载：请确认后端服务已启动」大卡片 + 粉色大按钮，改为**一行轻提示**（`warning-soft` 底 + `warning-ink` 小字 + 下划线「重试」），不再抢首屏视觉。
- **强调色削减**：移除 `#7C5206` / `#8A5A00` / `#B07A14` / `#B85742`；4 宫格图标只用 3 种职能色（玫红=检测、蜂蜜金=商品、中性=成分/顾问）。
- **4 宫格文案收敛**为「测发质 / 洗发水 / 成分查询 / 洗护顾问」，配 `white-space: nowrap` + 小屏字号降级，320px 四格单行。
- 补齐品牌介绍区（任务书任务一第 12 项）：页尾 `ABOUT HAIRBEE` + 品牌理念 + `bee.png` IP + 「日常洗护参考，不替代医疗诊断」。
- 保留全部既有功能：问候语、4 个快捷入口跳转、发质档案（三种登录态）、今日养护计划、为你推荐、科学洗护知识、消息通知入口、演示横幅。

### 1.3 `246c2d5` — H5 首页与通用组件

- `HomeView.vue`：主标题「懂你的发质，选对每一次洗护。」、主按钮「立即检测发质」、次按钮「查看洗护方案」（`/products`）；接入 `DemoBanner`（`api.mode === 'mock'`）。
- **「为「净澈控油」精选」被 TabBar 遮挡**：`.home` 底部留白 `calc(var(--tabbar-space) + 6px)` → `+ 12px`。
- `PageHeader`：新增 `sticky`（默认 `true`，`.topbar--static` 取消吸顶）。
- `SectionHead`：新增 `eyebrow` / `actionTo`（有值时渲染 `RouterLink`），保留 `actionText` 与历史 `action` 以兼容既有调用方。
- `BeeAvatar`：新增 `src`（默认 `/assets/bee.png`）。
- **新建 `DemoBanner.vue`**（契约 §2.5）：视觉与小程序 `HbModeBanner` 对齐。
- `SheetModal` / `ToastHost`：圆角、阴影改令牌；`ToastHost` 去掉 `backdrop-filter` 改不透明 `ink-deep`。
- `global.css` / `editorial.css`：字号/圆角/阴影改令牌；`global.css` 补契约 §3.2 工具类。

### 1.4 `19cdf7b` — 启动页与引导页

- `launch/index.vue`：去 4 处硬编码色值与径向光晕；「跳过等待，立即进入」改 `HbButton variant="secondary"`；演示提示改为与首页一致的一行横幅。
- `onboarding/index.vue`：去渐变背景与 6 处硬编码色值；视觉圆改 `--hb-gradient-warm`；图标徽标改令牌。

### 1.5 自检阶段修补（8 个 commit，并入以上分组）

| commit | 实际做了什么 |
|---|---|
| `8e13d4a` | 收敛 `HbButton` / `HbTabBar` / `HomeView` 剩余 `rgba()` 基色到令牌色值；引导页改垂直居中；注释里的裸 hex 全部改写 |
| `46c261a` | **一度把 `min-height` 加回去**（试图用「Hero 撑满视口」实现「首屏不出现四宫格」），同时删掉误入的 `screenshots/home/before/` 副本 |
| 本次 `fix(home): Hero 去掉 min-height 撑满…` | **撤销上面的 `min-height` 与 `space-between`**，见 §8 第 1 条 |
| `7d6e6aa` / `a1e9fdf` / `25e01e5` / `648c3ed` / `397968a` / `5f8b153` | 交接文档与截图证据的迭代（含把 `capture-home.mjs` 的遮挡度量从「行盒」改为分类判定） |

---

## 2. 修改文件

`git diff --stat b486f67..19cdf7b`（任务书指定的那 4 个 commit）：

```text
 apps/client/src/components/HbButton.vue      |  72 ++--
 apps/client/src/components/HbCard.vue        |  79 ++++-
 apps/client/src/components/HbEmpty.vue       |  24 +-
 apps/client/src/components/HbModeBanner.vue  |  39 +-
 apps/client/src/components/HbNavBar.vue      |  28 +-
 apps/client/src/components/HbPage.vue        |  40 ++-
 apps/client/src/components/HbSectionHead.vue |  68 +++-
 apps/client/src/components/HbTabBar.vue      |  57 +--
 apps/client/src/components/HbTag.vue         |  20 +-
 apps/client/src/pages/home/index.vue         | 509 ++++++++++++++++++++-------
 apps/client/src/pages/launch/index.vue       | 104 +++---
 apps/client/src/pages/onboarding/index.vue   |  73 ++--
 apps/client/src/styles/base.scss             | 136 ++++---
 apps/client/src/styles/tokens.scss           |   4 +-
 apps/web/src/components/BeeAvatar.vue        |  19 +-
 apps/web/src/components/DemoBanner.vue       |  71 ++++
 apps/web/src/components/PageHeader.vue       |  17 +-
 apps/web/src/components/SectionHead.vue      |  36 +-
 apps/web/src/components/SheetModal.vue       |  22 +-
 apps/web/src/components/ToastHost.vue        |  17 +-
 apps/web/src/styles/editorial.css            |  54 +--
 apps/web/src/styles/global.css               | 167 ++++++---
 apps/web/src/views/HomeView.vue              | 177 ++++++----
 23 files changed, 1272 insertions(+), 561 deletions(-)
```

其中 `apps/web/src/components/DemoBanner.vue` 是**新增**（git 计入 stat，但属 §3）。除它以外，`b486f67..19cdf7b` 的 22 个文件全部为修改。

`19cdf7b..HEAD`（自检阶段，仅代码）：

```text
 apps/client/src/components/HbButton.vue    |  2 +-
 apps/client/src/components/HbTabBar.vue    |  2 +-
 apps/client/src/pages/home/index.vue       |  6 +++--
 apps/client/src/pages/onboarding/index.vue | 14 ++++++----
 apps/web/src/views/HomeView.vue            | 43 ++++++++++++---------------
 5 files changed, 36 insertions(+), 31 deletions(-)
```

**本次 Hero 修复（未提交前的工作区改动）**：`apps/client/src/pages/home/index.vue`，1 file / +6 −6。

**范围合规**：所有改动均在 `FILE_OWNERSHIP.md §3.1` 的 A 独占可写清单内。对禁用路径（`pages/{detect,report,recommend,products,mine,advisor,care}`、`services/**`、任一 `package.json`、`apps/web/src/router.ts`、`pages.json`、`apps/admin`、`web-user-center`、`web-admin`）改动数 = **0**（`git diff --name-status b486f67..HEAD` 实测）。

---

## 3. 新增文件

```text
apps/web/src/components/DemoBanner.vue                 （契约 §2.5 指定新建）
docs/ui-upgrade/handover/home.md                       （本文件）
docs/ui-upgrade/screenshots/capture-home.mjs           （client H5 三档截图脚本）
docs/ui-upgrade/screenshots/home/capture-report.json   （降级态度量结果）
docs/ui-upgrade/screenshots/home/capture-report-demo.json （演示数据加载态度量结果）
docs/ui-upgrade/screenshots/home/client-home-{320,390,430}-{viewport,full,screen2,screen3,bottom}.png
docs/ui-upgrade/screenshots/home/client-home-{320,390,430}-demo-{viewport,full}.png
docs/ui-upgrade/screenshots/home/client-launch-{320,390}.png
docs/ui-upgrade/screenshots/home/client-onboarding-{320,390}.png
docs/ui-upgrade/screenshots/home/web-home-{320,390,430}-{top,full,bottom,section}.png
docs/ui-upgrade/screenshots/home/web-{320,390,430}-qa-report.json
```

## 4. 删除文件

无。`git diff --name-status b486f67..HEAD | grep '^D'` 为空。

> 说明：`46c261a` 曾删除过一批 `docs/ui-upgrade/screenshots/home/before/*.png`，那些文件是 `25e01e5` 误提交的临时副本（同一批图的重复拷贝），从未进入 `b486f67..19cdf7b` 范围，也不在最终树中。

---

## 5. Commit SHA

`git log --oneline b486f67..19cdf7b`（任务书指定范围，4 条）：

```text
19cdf7b feat(launch): 启动页与引导页改用令牌与 HbButton，去除全部硬编码色值
246c2d5 feat(web): 首页文案对齐任务书 + DemoBanner/PageHeader/SectionHead/BeeAvatar 契约升级 + 令牌收口
12af707 feat(home): 重写小程序首页首屏（主标题/主次按钮/品牌图）并修复 320px 遮挡与演示态报错卡
eff488b feat(tokens): 升级 10 个 Hb* 组件与 base.scss 到 2.0 基线（契约 §1.1-§1.9）
```

`git log --oneline b486f67..HEAD`（含自检阶段，12 条，**实际交付范围**）：

```text
397968a docs(home): 交接文档记录范围合规核对结果（23 个文件、禁用路径 0 处）
648c3ed docs(home): 交接文档补齐实测证据（首屏 fold 坐标、4 宫格单行度量）与完整 commit 列表
5f8b153 docs(home): 同步恢复首屏后重新采集的三档截图
46c261a fix(home): 恢复首屏强约束（hero 撑满视口，快捷入口移出首屏）并移除误入的 before 截图副本
25e01e5 docs(home): 截图脚本遮挡度量分离，交接文档同步最终结果
a1e9fdf docs(home): 修正交接文档中 qa 产物入库说明
7d6e6aa docs(home): Agent A 交接文档与 320/390/430 三档真实截图
8e13d4a fix(home): 收敛剩余 rgba 基色到令牌 + 引导页垂直居中 + 注释去 hex
19cdf7b feat(launch): 启动页与引导页改用令牌与 HbButton，去除全部硬编码色值
246c2d5 feat(web): 首页文案对齐任务书 + DemoBanner/PageHeader/SectionHead/BeeAvatar 契约升级 + 令牌收口
12af707 feat(home): 重写小程序首页首屏（主标题/主次按钮/品牌图）并修复 320px 遮挡与演示态报错卡
eff488b feat(tokens): 升级 10 个 Hb* 组件与 base.scss 到 2.0 基线（契约 §1.1-§1.9）
```

> 本文件另有两个提交在本表之后：`fix(home): Hero 去掉 min-height 撑满…` 与 `docs(handover): 第二阶段交接文档`，SHA 见 `git log`。

---

## 6. 测试结果

命令与真实尾部输出（2026-12-25 22:0x，worktree `D:/hairbee-ui-wt/home`）。

### T1 `npm --prefix apps/client run type-check` — **PASS**

```text
> @hairbee/client@0.1.0 type-check
> vue-tsc --noEmit
```

无诊断输出，退出码 0。

### T2 `npm --prefix apps/client run test` — **PASS**

```text
 ✓ src/utils/__tests__/format.spec.ts (6 tests) 44ms
 ✓ src/utils/__tests__/routes.spec.ts (2 tests) 53ms

 Test Files  2 passed (2)
      Tests  8 passed (8)
   Duration  1.80s
```

### T3 `npm --prefix apps/client run build:h5:demo` — **PASS**

```text
Compiler version: 5.39（vue3）
Compiling...

已开启 uni统计 2.0

欢迎将web站点部署到uniCloud前端网页托管平台，高速、免费、安全、省心，详见：https://uniapp.dcloud.io/uniCloud/hosting
DONE  Build complete.
```

产物入口 `apps/client/dist/build/h5/index.html` → `assets/index-prpZGxOA.js`；`http.server 5301` 实际返回同一 hash，确认截图跑的就是本次构建。

### T4 `npm --prefix apps/client run build:mp-weixin` — **PASS**（仅构建层面）

```text
Compiler version: 5.39（vue3）
Compiling...

已开启 uni统计 2.0

DONE  Build complete.
Run method: open Weixin Mini Program Devtools, import dist\build\mp-weixin run.
```

**未在微信开发者工具或真机渲染验证**（本机无该 GUI），见 §8 第 3 条。

### T5 `npm --prefix apps/web run typecheck` — **PASS**

```text
> faxiaomi-hairlab@2.0.0 typecheck
> vue-tsc --noEmit
```

### T6 `npm --prefix apps/web run build` — **PASS**

```text
dist/assets/ProfileView-Btmmy6fQ.js        31.79 kB │ gzip: 11.01 kB
dist/assets/index-k2CWaOjE.js             179.86 kB │ gzip: 69.39 kB
✓ built in 8.11s
```

### 6.1 截图度量（真跑，不是估计）

脚本：`docs/ui-upgrade/screenshots/capture-home.mjs`，产物服务 `python -I -m http.server 5301`。

**A. 降级态**（后端 CORS 不放开 5301，`/meta/config` + `/auth/demo` 被拦 → 演示数据不可用）：

```text
320: vw=320 sw=320 sh=2192 bad=0 overlap=0 err=5 errorBlock=false
  hero: 109.2..546.4 (min-height=0px)
  quick-grid: 562.4..636.7  tabbar: 781..844
  quick-grid clear of tabbar: true
  bottom: lastLine=736.2 tabbarTop=781 clear=true gap=44.8px reachedBottom=true
390: vw=390 sw=390 sh=2230 bad=0 overlap=0 err=4 errorBlock=false
  hero: 109.2..642 (min-height=0px)
  quick-grid: 658..743.6  tabbar: 781..844
  quick-grid clear of tabbar: true
  bottom: lastLine=735.9 tabbarTop=781 clear=true gap=45.1px reachedBottom=true
430: vw=430 sw=430 sh=2212 bad=0 overlap=0 err=4 errorBlock=false
  hero: 109.2..642 (min-height=0px)
  quick-grid: 658..743.6  tabbar: 781..844
  quick-grid clear of tabbar: true
  bottom: lastLine=736.3 tabbarTop=781 clear=true gap=44.7px reachedBottom=true
```

**B. 演示数据加载态**（`QA_PROXY_API=1`，Playwright 把 `/api/v1` 转发到 8010，前端代码未改）：

```text
320: vw=320 sw=320 sh=2578 bad=0 overlap=0 err=0 errorBlock=false
390: vw=390 sw=390 sh=2567 bad=0 overlap=0 err=0 errorBlock=false
430: vw=430 sw=430 sh=2549 bad=0 overlap=0 err=0 errorBlock=false
```

两态在 3 档宽度下均 `bad=0`（无横向越界）、`overlap=0`（首屏关键区无文字被 tabbar 压住）、`errorBlock=false`（无报错卡）。

关于 A 里的 `err`：全部是浏览器 CORS 拦截（`Access to XMLHttpRequest at 'http://127.0.0.1:8010/api/v1/meta/config' ... blocked by CORS policy` + `net::ERR_FAILED`），因为后端 `services/api/app/core/config.py` 的 `CORS_ORIGINS` 只允许 `5173/5174/5175` 等端口，不含产物所在的 5301。**这是环境配置，不是前端缺陷**；B 组用转发把同一批请求放通后 `err=0`，反证了这一点。

**C. Web 首页**（`apps/web/scripts/qa-capture.mjs`，`vite preview` on 5411，本次重跑）：

```text
home            vw=320 sw=320 sh=2044 bad=0 clip=0 err=0
home            vw=390 sw=390 sh=1892 bad=0 clip=0 err=0
home            vw=430 sw=430 sh=1899 bad=0 clip=0 err=0
```

「为「净澈控油」精选」标题位置实测：320 → `top 239.6 / bottom 265.6`、390 → `239.8 / 265.8`、430 → `240.2 / 266.2`，`tabbarTop=780`，`obscured=false`（三档一致）。

**D. 短屏回归**（同一产物，仅换视口高度；滚到四宫格处判定）：

```text
390x667 quickTop=120 quickBottom=206 tabbarTop=604 quickFullyVisible=true  TAIL lastBottom=559 tabbarTop=604 clear=true
360x740 quickTop=120 quickBottom=206 tabbarTop=677 quickFullyVisible=true  TAIL lastBottom=632 tabbarTop=677 clear=true
390x780 quickTop=120 quickBottom=206 tabbarTop=717 quickFullyVisible=true  TAIL lastBottom=672 tabbarTop=717 clear=true
320x568 quickTop=120 quickBottom=195 tabbarTop=505 quickFullyVisible=true  TAIL lastBottom=460 tabbarTop=505 clear=true
```

短屏首屏放不下四宫格是正常折叠（页面可滚动，四宫格与页尾均不被 tabbar 遮挡）。**修复前**在 390×844 下四宫格整行落在 tabbar 之下且首屏无任何提示；**修复后**同一宽度下四宫格完整可见（`658..743.6 < 781`）。

---

## 7. 截图

目录：`docs/ui-upgrade/screenshots/home/`。全部为本机构建产物实拍（Edge headless，`deviceScaleFactor: 2`，视口 844 高）。

### 7.1 client H5（小程序产物）— 降级态

| 图 | 看到的现象 |
|---|---|
| `client-home-320-viewport.png` | 首屏：托盘渐变 Hero 内自上而下为问候语 → 两行主标题「懂你的发质，/ 选对每一次洗护。」→ 蜜蜂 168px → 玫红主按钮「立即检测发质」→ 白底描边次按钮「查看洗护方案」→ 「约 60 秒完成 · 拍照 + 8 道小题」。**标题与蜜蜂之间 14px、蜜蜂与按钮之间 0px，无大块空白**；底部完整露出 4 宫格（`562.4..636.7`），tabbar 从 781 开始，两者不重叠 |
| `client-home-320-full.png` | 整页 2192px：Hero → 四宫格 → 我的发质档案（演示数据降级为一行黄底轻提示 + 「重试」）→ 今日养护计划（空态）→ 为你推荐 → 科学洗护知识 3 条 → `ABOUT HAIRBEE` 品牌区 → 免责声明。页尾上方无异常留白 |
| `client-home-320-screen2.png` | 滚到四宫格：四格「测发质 / 洗发水 / 成分查询 / 洗护顾问」**全部单行**（字号 11px，宽 33/33/44/44px，`scrollWidth === clientWidth`）；其下依次是「MY PROFILE / 我的发质档案」、黄底一行提示、`DAILY RITUAL / 今日养护计划` |
| `client-home-320-screen3.png` | 养护计划卡 + 为你推荐卡（「个性化推荐将在真实商品库与推荐算法上线后…」+ 成分查询 / 商品对比两个按钮）完整在 tabbar 之上 |
| `client-home-320-bottom.png` | 滚到底：品牌区与免责声明完整，末行底边 736.2，tabbar 顶 781，**留白 44.8px** |
| `client-home-390-viewport.png` | 首屏同上，蜜蜂 240px；四宫格完整可见（`658..743.6`），下方只露出「MY PROFILE」小标的第一行（折线处的正常过渡） |
| `client-home-390-full.png` | 整页 2230px：结构同 320，字号与间距更舒展；推荐卡为两列 `A / B` 演示商品 |
| `client-home-390-screen2.png` | 四宫格 + 我的发质档案（黄底一行提示 + 重试）完整可见 |
| `client-home-390-screen3.png` | 今日养护计划空态卡 → 为你推荐卡 → 科学洗护知识起始，层级清晰 |
| `client-home-390-bottom.png` | 页尾品牌区 + 免责声明；末行底边 735.9，tabbar 顶 781，留白 45.1px |
| `client-home-430-viewport.png` | 首屏与 390 同构，左右留白更宽；四宫格完整，`MY PROFILE` 小标在折线处 |
| `client-home-430-full.png` | 整页 2212px，结构与 390 一致 |

### 7.2 client H5 — 演示数据加载态（`*-demo-*`）

| 图 | 看到的现象 |
|---|---|
| `client-home-320-demo-viewport.png` / `-390-demo-viewport.png` / `-430-demo-viewport.png` | 顶部黄底「演示模式 · 当前展示演示数据 / 模式说明」横幅；Hero 布局与降级态**完全一致**（Hero 底边 546.4 / 642 不变），说明演示数据是否加载不影响首屏几何；四宫格完整可见 |
| `client-home-320-demo-full.png` / `-390-demo-full.png` / `-430-demo-full.png` | 演示数据真实渲染：发质档案（「演示数据 2026-12-20 20:30」「头皮偏油倾向 · 发尾偏干」+ 4 个标签 + 「查看最近一次报告」）、养护计划（「温和清洁 + 发尾保湿」「第 5 / 21 天」「4 连续打卡」「19% 养护进度」「+5 今日可得蜜豆」+ 立即打卡）、为你推荐（A/B 两件演示商品，价格 ¥89 / ¥119，「演示匹配分 88 · 规则推导」「84 · 规则推导」）、科学洗护知识、品牌区、免责声明。**无报错卡、无空白区** |

> 这一组此前缺失：默认直连时后端 CORS 不放行 5301，只能拍到降级态，**演示数据能否正常渲染一直未被视觉验证过**。本次用 `QA_PROXY_API=1` 放通请求后补拍，并确认 `err=0`。

### 7.3 启动页 / 引导页

| 图 | 看到的现象 |
|---|---|
| `client-launch-320.png` / `client-launch-390.png` | **真正的启动页**（此前那两张其实是引导页，见 §8 第 4 条）：蜜蜂 156px 居中 → 「发小蜜」大字 → `H A I R B E E` 字距展开 → 副标题「懂你的发质，选对每一次洗护。」→ 3 个浅底标签（AI 发质分析 / 个性化洗护 / 21 天养护）→ 黄底「演示模式 · 页面内容含演示数据」→ 白底描边按钮「跳过等待，立即进入」→ 页尾版权行。无光晕/径向装饰 |
| `client-onboarding-320.png` / `client-onboarding-390.png` | 引导页第 1 步：左上「发小蜜」+ 右上「跳过」→ 视觉圆内蜜蜂（右下角相机徽标）→ 「目标约 60 秒完成」徽标 → 「拍一拍，了解发质特点」→ 两行说明 → 3 段进度点 → 玫红「下一步」→ 隐私说明。内容垂直居中，无溢出 |

### 7.4 Web 首页

| 图 | 看到的现象 |
|---|---|
| `web-home-320-top.png` / `-390-top.png` / `-430-top.png` | 顶栏（蜜蜂头像 + 发小蜜 + FA XIAO MI · HAIR ATELIER + 搜索/通知）→ 黄底演示横幅 → 托盘 Hero（`AI HAIR DIAGNOSIS · 60S` 小标、衬线主标题带玫红衬字与手绘下划线、说明两行、蜜蜂 IP + 2 瓶产品组成静物台、评分卡「综合状态 82 / 净澈控油 / 12.25 测」）→ 玫红「立即检测发质」+ 白底「查看洗护方案」（320 下自动换行各占一行）→ 「不诊断疾病 · 照片 30 天自动删除 · AI 辅助生成」→ 养护卡「21 天养护 · 第 7 天」→ 三栏工具卡（成分速查 / 历史报告 / 问小蜜）。评分徽标不压瓶身文字 |
| `web-home-320-full.png` / `-390-full.png` / `-430-full.png` | 整页 2044 / 1892 / 1899px：Hero 之后依次是养护卡、三栏工具、`MATCHED FOR YOU / 为「净澈控油」精选` 两列商品、21 天养护深色卡、成分/知识等区块；页尾留白足够，最后一行不被 tabbar 遮挡 |
| `web-home-320-bottom.png` / `-390-bottom.png` / `-430-bottom.png` | 滚到底：可见页尾区块完整收束在悬浮 tabbar 之上，无内容被压 |
| `web-home-320-section.png` / `-390-section.png` / `-430-section.png` | 「MATCHED FOR YOU / 为「净澈控油」精选 / 按匹配度排序 · 商品为演示数据，无购买链接」完整可见，标题在视口 `top≈240 / bottom≈266`，`tabbarTop=780` → **未被遮挡**；下方两张商品卡（94% 匹配、¥89 / ¥79、成分标签、查看）正常 |

### 7.5 度量 JSON

- `capture-report.json`：降级态三档的 `sw/vw/sh`、`bad`、`overlap`、`graze`、`belowFold`、`tabbarInfo`、`geo`（hero / quick / tabbar 坐标与 `min-height` 计算值）、`bottomCheck`、`errors`。
- `capture-report-demo.json`：演示加载态同结构。
- `web-{320,390,430}-qa-report.json`：`bad=0 / textClip=0 / errors=[]`。

---

## 8. 已知问题

### 8.1 `.hero { min-height: calc(100vh - 180px); justify-content: space-between }` —— 已复现、已修复

合并审查提出的这条，**我确认它成立，并且是本分支的真实缺陷**。三条回答：

**① 是否也发现了？**
发现了，但**发现得晚了一次**。初版 `12af707` 里 `.hero` 用的正是这套 `min-height` + `space-between`，我当时把「首屏不出现 4 宫格」当作 `DESIGN_BASELINE §10.4` 的硬要求，于是用撑满视口来把四宫格推到第二屏；自检时注意到 `client-home-390-full.png` 里四宫格紧贴 tabbar 但仍判断为人眼可接受，没意识到它其实整行落在固定栏之下。后续 `46c261a` 甚至把它当成「恢复首屏强约束」又固化了一次。本次按审查意见实测后才确认是真缺陷：

```text
390×844（修复前）   hero 109.2..773.2   quick 789.2..874.8   tabbar 781..844
```

四宫格 `789.2–874.8` 与 tabbar `781–844` 重叠 **54.8px**；而 tabbar 下沿正好是视口下沿（844），所以剩下那 `844–874.8` 落在视口之外 —— **四宫格整行在首屏既被固定栏盖住、又在视口之外，首屏完全看不到任何快捷入口**，必须滚动才出现。这同时让「四宫格把首屏高度撑开」的初衷完全落空。

**② 为什么当初仍然保留 `min-height`？**
动机是「首屏只允许 5 个元素」（`§10.4`）与「4 宫格必须在第二屏」两条的自相矛盾解法：如果不撑高，Hero 自然高度只有 437–533px，四宫格会进首屏；我选择撑高 Hero 把它顶出首屏。**这个取舍是错的**，理由有三：

1. `§10.4` 约束的是「首屏**必须包含**且只包含…」这 5 项，落点是**内容清单**；它没有要求 Hero 占满视口，也没规定四宫格必须整屏之后。
2. 撑高带来更严重的副作用：320×844 下 `hero__stage` 被 `flex:1` 拉开，标题与蜜蜂之间空 113px、蜜蜂与按钮之间又空 113px（修复前实测 `stage 126.2..612.6`，内容只占 259.6px），观感像「放大版空白页」。
3. 用固定 `calc(100vh - 180px)` 猜导航(52)+横幅(45)+tabbar(63) 的总高，本身脆弱：横幅不显示时、`env(safe-area-inset-bottom)` 变化时都会错位。

**③ 建议怎么修？—— 已按建议修掉并重跑**

`apps/client/src/pages/home/index.vue`：

```diff
   /* 高度由内容决定，不撑到折线。旧写法 min-height:calc(100vh - 180px) +
      space-between 会把 Hero 拉到 tabbar 上沿（390×844 实测 Hero 底 773、
      tabbar 顶 781），紧随其后的 4 宫格落在 789–875，整行被固定 tabbar
      （781–844）盖住；320×844 下还会在标题/蜜蜂/按钮之间各撑出约 113px 空白。
      首屏「只含品牌区/主标题/主次按钮/品牌图」由内容自然满足，无需撑高。 */
   display: flex;
   flex-direction: column;
-  justify-content: space-between;
-  min-height: calc(100vh - 180px);
+  justify-content: flex-start;
 }
```

修复后实测（同一脚本、同一产物服务）：

| 宽度 | Hero | 四宫格 | tabbar | 四宫格是否被遮 | 标题-蜜蜂 / 蜜蜂-按钮 |
|---|---|---|---|---|---|
| 320×844 | 109.2–546.4（437.2px） | 562.4–636.7 | 781–844 | 否 | 14.0 / 0.0 px |
| 390×844 | 109.2–642（532.8px） | 658–743.6 | 781–844 | 否 | 14.0 / 0.0 px |
| 430×844 | 109.2–642（532.8px） | 658–743.6 | 781–844 | 否 | 14.0 / 0.0 px |

`min-height` 计算值 `0px`（即不再生效），三档 `overlap=0`、`bad=0`。滚到底末行距 tabbar 还有 44.7–45.1px。

关于 320px 的 Hero 空白，**同一条 `min-height` + `space-between` 造成的，一并消失**：修复前 `hero__stage` 高 486.4px、内容仅 259.6px，标题下、蜜蜂下各多出约 113px；修复后 stage 高 259.6px 与内容完全贴合，截图 `client-home-320-viewport.png` 可直观看不到任何大块留白。

**副作用与取舍（必须说清）**：四宫格现在进入了首屏。这与 `§10.4`「首屏不得出现超过 3 个功能入口」有张力 —— 变成 5 个（主按钮 + 次按钮 + 4 宫格的 4 项其实算 6 个可点入口）。我的判断是：**「入口列表被固定栏吃掉」比「首屏多出快捷入口」严重得多**，且 `§10.4` 的 5 项内容全部仍在首屏、顺序未变。若主控坚持严格解释，替代方案是给 Hero 一个**内容相关**的下限（例如 `min-height: 520px`）而不用 `100vh`，这样 320 档不会撑出空白、390 档能把四宫格推到折线附近但不至于被压 —— 但该方案仍会随视口高度漂移，不如当前实现稳。**如需回退到严格解释，请告知，我可以在 `min-height: 520px` 下重跑三档并提交。**

### 8.2 其他真实遗留问题

1. **小程序真机未验证**：`build:mp-weixin` 只证明退出码 0，本机无微信开发者工具 GUI，**未在模拟器/真机渲染**。已做的加固仅两项：`tokens.scss` 加 `page` 根选择器、图标色改 `currentColor`。第五阶段需真机复验（尤其 `position: fixed` tabbar 与 `env(safe-area-inset-bottom)`）。
2. **`HbBarChart.vue` 仍有 7 个唯一裸 hex**（`#ef627d` `#f1e9e4` `#f3b84b` `#f7a6b4` `#f7efea` `#faf5f2` `#fbd08a`，共 9 处）。该文件属 **Agent B** 可写清单，A 未越界，建议 B 升级图表时一并令牌化。
3. **`ProductVisual.vue` 仍有 2 个裸 hex**（`#ffe9b8`、`#ffffff`），属 **Agent C**。H5 首页静物台直接依赖它，C 若改内部配色，首页观感会变，合并后需复核。`ScoreRing.vue` 当前 **0 处**。
4. **`client-launch-*.png` 此前拍错图**（已修）：原两张与 `client-onboarding-*.png` 的 md5 完全相同（`c847d51…` / `f2bb3ed…`），因为启动页 `onMounted` 里 `setTimeout(decideNext, 1000)` 会在约 1s 后 reLaunch，而旧截图脚本等到 2.6s 才拍。本次改为脚本加载后 450ms 抢拍，两张新图 md5 分别为 `0a5455e…` / `61a4860…`，与引导页不再相同。**旧结论「启动页令牌化后无光晕装饰」当时其实是在引导页上得出的，现已在真正的启动页上重新确认。**
5. **client H5 产物 + 后端直连时必然有 CORS 报错**：`services/api/app/core/config.py` 的 `CORS_ORIGINS` 不含产物静态服务端口（本机用 5301）。这是环境配置不是前端 bug（用转发放通后 `err=0`），但**第五阶段若要用 H5 产物做验收，需要把该端口加入白名单或统一走同源反向代理**，否则每一轮验收都会看到 4–5 条红色报错。
6. **`SectionHead` 双入参并存**：`actionText`（无跳转）+ 新 `actionTo`（渲染 `RouterLink`）。现有调用方仍用 `actionText`，未强制迁移。建议主控合并时统一。
7. **`hero__underline` 下划线装饰**在 H5 Hero 中保留（半透明描边，非色块），按 `DESIGN_BASELINE §2.1` 例外条款，未引入新 hex。
8. **硬编码 hex 存量**（本次未处理，非 A 范围）：`apps/client/src/pages` 73 个唯一值、`apps/web/src/views` 152 个唯一值。A 负责的三页（home / launch / onboarding）与 `HomeView.vue` 实测**均为 0 处**；`tokens.scss` / `tokens.css` 各有 28 处属令牌定义本身（预期）。`INTEGRATION_PLAN §4.2` 的「client ≤10 / web ≤20」需合并 B、C 后由主控统一收口。
9. **截图脚本的度量口径已改过**：旧版把「行盒下沿跨过折线 1–2px」也算作遮挡，导致 390/430 反复出现「MY PROFILE / 查看报告 被 tabbar 裁切」的假阳性。现按三档分类：`overlap`（首屏关键区即 Hero+四宫格内被压 ≥1/3 高，**真缺陷**）、`graze`（关键区内 <1/3，行盒跨线，肉眼无感）、`belowFold`（关键区之外、固定栏后面的滚动内容，**不是缺陷**）。当前三档 `overlap=0 / graze=[] / belowFold=[]`。

---

## 9. 依赖其他分支的事项

B、C 都基于本分支的组件层开发，**以下是契约稳定性承诺**。

### 9.1 已冻结、不再变的部分（B/C 可放心依赖）

| 接口 | 承诺 |
|---|---|
| `HbButton` 的 6 个 `variant` 与 3 个 `size` | 类名 `.hb-btn--{variant}` / `.hb-btn--{size}`、`variant` / `size` / `block` / `disabled` / `loading` / `icon` / `iconRight` props、`click` 事件**不再改名、不再删值**。`primary` 已是纯色令牌（不再渐变），视觉若要渐变请在页面内局部覆盖，不要改组件 |
| `HbCard` 的 `title` / `subtitle` / `actionText` / `action` / `header` / `footer` | 签名冻结。`header` slot 始终优先于内置标题行 |
| `HbTag` 的 `size`（`sm`/`md`）与 `plain` | 类名 `.hb-tag--sm` / `--md` / `--plain` 冻结 |
| `HbEmpty` 的 `actionVariant`（`primary`/`soft`）与 `imageSrc` | 冻结；默认值 `soft` / `/static/brand/bee.png` 不变 |
| `HbSectionHead` 的 `eyebrow` / `actionIcon` / `right` slot | 冻结。`actionText` 与旧 `action` 入参**保留**，不会移除（避免破坏已有调用方） |
| `HbPage` 的 `noTabBar` / `paddedBottom` | 冻结。`tab` 有值时渲染 tabbar + spacer；`noTabBar` 只渲染 spacer。**任何页面都不要自行给底部加 `padding-bottom` 来"躲" tabbar**，用这两个 props |
| `HbNavBar` 的 `getWindowInfo()` | 已替换废弃 API，调用方无需感知 |
| `HbTabBar` | 结构冻结（`.hb-tabbar` / `__inner` / `__item` / `__scan` / `__label` / `__safe`）。B/C 若需自定义 tab，请新建组件而不是改这个 |
| `base.scss` 的 `.hb-*` 工具类 | 只增不改。现有 `.hb-press` / `.hb-row` / `.hb-between` / `.hb-col` / `.hb-gap-1..4` / `.hb-mt-1..6` / `.hb-muted` / `.hb-body` / `.hb-h1` / `.hb-h2` / `.hb-ellipsis` / `.hb-grid-2` 语义不变 |
| `global.css` 的 `.btn` / `.tabbar` | 已定稿（`246c2d5`），B/C 可直接引用；如需变体请在各自 `<style scoped>` 追加，不要改基础类 |
| `DemoBanner.vue` | 新建并冻结：`v-if` 由调用方按 `api.mode === 'mock'` 控制，组件本身不判断模式 |

### 9.2 可能需要 B/C 配合的事项

| 事项 | 说明 |
|---|---|
| `tokens.scss` / `base.scss` / `global.css` / `editorial.css` 的改动权 | 依 `INTEGRATION_PLAN §3.1`，冲突**以 A 为准**。B/C 需要的页面级样式请写在各自 `<style scoped>`，不要回写这四个文件 |
| 组合令牌而非裸 hex | B/C 新增样式请只用 `var(--hb-*)`。当前 A 范围内裸 hex 已为 0，若 B/C 引入新的，`§4.2` 的统计目标会被拉回去 |
| `tokens.scss` 的 `page` 根选择器 | 这是小程序端 `var(--hb-*)` 能生效的前提，请不要删掉 `page` 只留 `:root` |
| 组件内不要写死 `#ffffff` / `currentColor` 之外的颜色 | `HbButton` 的图标色已改 `currentColor`；若 B/C 传 `color="#fff"` 会在小程序端失效 |
| 首页相关的耦合 | Agent C 的 `ProductVisual.vue` 是 H5 首页静物台的直接依赖（见 §8 第 3 条）；Agent B 的 `HbScoreRing` / `HbBarChart` 目前未被首页引用。若后续要在首页放环形评分，需先确认 B 的令牌化完成 |
| 四宫格回归 | 本分支把四宫格从「第二屏」移到「首屏尾部」。若合并后有人再动 `.hero` 的高度相关样式，必须重跑 `capture-home.mjs` 并检查 `quick-grid clear of tabbar: true` 这条断言 |

### 9.3 给主控的合并提示

1. 本分支为 `global.css` / `editorial.css` 的令牌化基础，**合并时以本分支为准**（`§3.1`）。
2. 合并后请复跑 `T11 多尺寸渲染`：至少 320/360/375/390/414/430/768 七档；本次已验证 320/360/375/390/430 与 568/667/740/780/812/844 高度组合。
3. 若要以 H5 产物做验收，先解决 §8 第 5 条的 CORS 端口白名单，否则误报会持续出现。
4. `apps/web/docs/qa/<width>/`（全站 12 页 × 3 档）是 `qa-capture.mjs` 的默认输出，按仓库惯例作本地产物不提交；本任务相关的首页截图已复制到 `docs/ui-upgrade/screenshots/home/` 受版本管理。
