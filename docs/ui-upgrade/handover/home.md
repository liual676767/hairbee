# Agent A 交接文档 · 第二阶段（首页与品牌视觉升级）

> 分支：`feature/ui-home` · worktree：`D:/hairbee-ui-wt/home`
> 交付日期：2026-12-25
> 依据文档：`PAGE_AUDIT.md`、`DESIGN_BASELINE.md`、`COMPONENT_CONTRACTS.md`、`FILE_OWNERSHIP.md §3.1`

---

## 1. 完成内容

### 1.1 组件与令牌层（commit 1）
按 `COMPONENT_CONTRACTS.md` §1.1–§1.9 升级 10 个 `Hb*` 组件，只新增契约列出的 props，不改变已冻结语义：

| 组件 | 变更 |
|---|---|
| `HbButton` | `primary` 由渐变改为**纯色 `var(--hb-primary)`**；6 个 variant 的底色/文字/边框严格按契约 §1.2 表格（secondary 白底 + `1px solid primary`；soft = `primary-soft` + `primary-dark`；ghost = 透明 + `1px solid line`；gold = `accent-soft` + `warning-ink`；danger = `danger` + 白字）；禁用 `opacity .45`；按压 `scale(.98)` + `opacity .9 / 150ms`；新增 `prefers-reduced-motion` 降级 |
| `HbCard` | 新增 `title` / `subtitle` / `actionText` props、`action` 事件、`header` / `footer` slot（`header` 优先于内置标题行） |
| `HbTag` | 新增 `size`（`sm`=11px / `md`=12px，默认 `sm`）、`plain`（仅描边） |
| `HbEmpty` | 新增 `actionVariant`（`primary` / `soft`，默认 `soft`）、`imageSrc`（默认 `/static/brand/bee.png`） |
| `HbSectionHead` | 新增 `eyebrow`（英文小标，`0.18em` 字距）、`actionIcon`（无文字时用）、`right` slot（完全自定义右侧） |
| `HbModeBanner` | 新增 `fixed`（吸顶，`position: sticky`）；色值全部改令牌（`warning-soft` / `warning-ink` / `accent`） |
| `HbPage` | 新增 `noTabBar`（只渲染 spacer，不渲染 tabbar）、`paddedBottom`（默认 `'28px'`） |
| `HbNavBar` | `uni.getSystemInfoSync()` → **`uni.getWindowInfo()`**，保留 `try/catch` 回退 `0`；硬编码色改令牌 |
| `HbTabBar` | 中间凸起按钮去掉「两层渐变 + 3px 白边」，改为**纯色 `var(--hb-primary)` + `var(--hb-shadow-float)`**；图标色改用 `currentColor` 由 CSS 令牌驱动（小程序内联样式不解析 `var()`） |
| `base.scss` | `.hb-card` 圆角/阴影、`.hb-h1` / `.hb-h2` 字号改为引用令牌变量；补齐契约 §3.2 工具类（`.hb-press` / `.hb-row` / `.hb-between` / `.hb-col` / `.hb-gap-1..4` / `.hb-mt-1..6` / `.hb-muted` / `.hb-body` / `.hb-h1` / `.hb-h2` / `.hb-ellipsis` / `.hb-grid-2` / `.hb-card`）；新增 `.hb-tag--md` / `.hb-tag--sm` / `.hb-tag--plain` 支撑新 props |

**额外加固**：`tokens.scss` 的根选择器由 `:root` 改为 `:root, page`（微信小程序 WXSS 对 `:root` 支持不稳定，`page` 是官方根选择器），保证小程序端 `var(--hb-*)` 一定能解析。

### 1.2 小程序首页重写（commit 2）
- **首屏按 `DESIGN_BASELINE.md §10.4` 收敛**：品牌区（导航栏 `bee.png` + 「发小蜜」+ `HairBee` 副标）+ 主标题 **「懂你的发质，选对每一次洗护。」**（逐字照抄，断行固定为逗号后两行，`hero__title-line` 各自 `nowrap`）+ 主按钮 **「立即检测发质」** + 次按钮 **「查看洗护方案」** + 一张品牌图（`bee-avatar.png`）。首屏不含任何统计数字与报错卡片。
- **320px 遮挡修复**：改为纵向居中构图 + `min-width: 0` + `flex-shrink: 0`，并去掉绝对定位的蜜蜂；`≤340px` 下蜜蜂 `168px`、标题降为 `--hb-font-xl`。实测 320/390/430 三档均无文字与图片重叠。
- **演示数据加载失败降级**：原「演示数据暂时无法加载：请确认后端服务已启动」大卡片 + 粉色大按钮，改为**一行轻提示**（`--hb-warning-soft` 底 + `--hb-warning-ink` 一行小字 + 右侧下划线「重试」），不再抢首屏视觉。
- **强调色削减**：`#7C5206` / `#8A5A00` / `#B07A14` / `#B85742` 全部移除；4 宫格图标改为三色职能（玫红 = 检测主操作、蜂蜜金 = 商品、中性 = 成分/顾问）。单屏强调色 ≤ 3。
- **4 宫格 320px 单行**：文案由「AI 测发质 / 洗发水推荐 / 成分查询 / AI 洗护顾问」改为「测发质 / 洗发水 / 成分查询 / 洗护顾问」，配合 `white-space: nowrap` + 小屏字号降级，320px 下四格全部单行（实测截图确认）。
- **补齐品牌介绍区域**（任务书任务一第 12 项）：页面底部「ABOUT HAIRBEE」区块，含品牌理念一段 + `bee.png` 蜜蜂 IP + 「日常洗护参考，不替代医疗诊断」声明。
- **保留全部既有功能**：问候语、4 个快捷入口跳转、我的发质档案（三种登录态）、今日养护计划、为你推荐（横滑商品卡）、科学洗护知识、消息通知入口、演示模式横幅均在。
- 硬编码 hex：**0 处**（改造前 18 处）。

### 1.3 H5 首页（commit 3）
- 主标题改为 **「懂你的发质，选对每一次洗护。」**、主按钮 **「立即检测发质」**、次按钮 **「查看洗护方案」**（`/products`）。
- **「为「净澈控油」精选」被 TabBar 遮挡**：`.home` 底部留白由 `calc(var(--tabbar-space) + 6px)` 增至 `+ 12px`；实测滚动到底 `.home-foot` 底边距 tabbar 顶部 **34px**，该标题在其自然滚动位置 `bottom=246 < tabbarTop=780`，`obscured=false`（三档宽度一致）。
- Hero 行高改用 `--hb-leading-tight`（标题）/ `--hb-leading-relaxed`（正文），正文由 `12.8px` 降为 `--hb-font-sm`。
- 硬编码 hex：**0 处**（改造前 15 处）；所有 `rgba()` 基色已收敛到令牌色值。
- 接入 `DemoBanner`（`api.mode === 'mock'` 时显示）。

### 1.4 H5 通用组件（commit 3）
- `PageHeader`：新增 `sticky`（默认 `true`，`.topbar--static` 取消吸顶）；暗色模式色值改令牌。
- `SectionHead`：新增 `eyebrow`（已有）+ `actionTo`（有值时渲染 `RouterLink`）；保留 `actionText` 与历史 `action` 入参以兼容既有调用方。
- `BeeAvatar`：新增 `src`（默认 `/assets/bee.png`）；背景/环/阴影改令牌，新增 `prefers-reduced-motion` 降级。
- **新建 `DemoBanner.vue`**：契约 §2.5，视觉与小程序 `HbModeBanner` 一致（`warning-soft` 底 / `warning-ink` 字 / `accent` 圆点 / `--hb-radius-md`）。
- `SheetModal` / `ToastHost`：圆角改 `--hb-radius-lg` / `--hb-radius-pill`，阴影改 `--hb-shadow-sheet` / `--hb-shadow-float`；`ToastHost` 去掉 `backdrop-filter`，改不透明 `ink-deep` 底。
- `global.css` / `editorial.css`：**硬编码 hex 清零**（global 改造前 2 处、editorial 12 处），字号/圆角/阴影全部改令牌；`global.css` 补齐契约 §3.2 的 `.press / .row / .between / .col / .gap-* / .mt-* / .ellipsis / .grid-2`。

### 1.5 启动页与引导页（commit 4）
- `launch/index.vue`：去掉 4 处硬编码色值与径向光晕装饰，改为令牌；「跳过等待」由裸 `text` 改为 `HbButton variant="secondary"`；演示提示改为与首页一致的一行横幅样式。
- `onboarding/index.vue`：去掉渐变背景与 6 处硬编码色值；视觉圆改为 `--hb-gradient-warm`；图标徽标色改令牌；已使用 `HbButton`。
- 两页硬编码 hex：**0 处**。

---

## 2. 修改文件

```text
apps/client/src/components/HbButton.vue
apps/client/src/components/HbCard.vue
apps/client/src/components/HbTag.vue
apps/client/src/components/HbEmpty.vue
apps/client/src/components/HbSectionHead.vue
apps/client/src/components/HbModeBanner.vue
apps/client/src/components/HbPage.vue
apps/client/src/components/HbNavBar.vue
apps/client/src/components/HbTabBar.vue
apps/client/src/styles/base.scss
apps/client/src/styles/tokens.scss          （仅根选择器 :root → :root, page）
apps/client/src/pages/home/index.vue
apps/client/src/pages/launch/index.vue
apps/client/src/pages/onboarding/index.vue
apps/web/src/views/HomeView.vue
apps/web/src/components/PageHeader.vue
apps/web/src/components/SectionHead.vue
apps/web/src/components/BeeAvatar.vue
apps/web/src/components/SheetModal.vue
apps/web/src/components/ToastHost.vue
apps/web/src/styles/global.css
apps/web/src/styles/editorial.css
```

## 3. 新增文件

```text
apps/web/src/components/DemoBanner.vue
docs/ui-upgrade/handover/home.md
docs/ui-upgrade/screenshots/capture-home.mjs        （client H5 截图脚本，自用）
docs/ui-upgrade/screenshots/home/*.png              （320/390/430 三档截图）
docs/ui-upgrade/screenshots/home/*.json             （H5 qa-report 副本）
```

## 4. 删除文件

无。

---

## 5. Commit SHA

| # | SHA | 说明 |
|---|---|---|
| 1 | `eff488b` | `feat(tokens): 升级 10 个 Hb* 组件与 base.scss 到 2.0 基线（契约 §1.1-§1.9）` |
| 2 | `12af707` | `feat(home): 重写小程序首页首屏（主标题/主次按钮/品牌图）并修复 320px 遮挡与演示态报错卡` |
| 3 | `246c2d5` | `feat(web): 首页文案对齐任务书 + DemoBanner/PageHeader/SectionHead/BeeAvatar 契约升级 + 令牌收口` |
| 4 | `19cdf7b` | `feat(launch): 启动页与引导页改用令牌与 HbButton，去除全部硬编码色值` |

---

## 6. 测试结果（真实执行，2026-12-25）

| # | 命令 | 工作目录 | 结果 |
|---|---|---|---|
| T1 | `npm run type-check` | `apps/client` | **0 error**（`vue-tsc --noEmit` 无输出） |
| T2 | `npm run test` | `apps/client` | **2 files / 8 tests passed**（`format.spec.ts` 6 + `routes.spec.ts` 2） |
| T3 | `npm run build:h5:demo` | `apps/client` | **`DONE Build complete.`** |
| T4 | `npm run build:mp-weixin` | `apps/client` | **`DONE Build complete.`** |
| T5 | `npm run typecheck` | `apps/web` | **0 error** |
| T6 | `npm run build` | `apps/web` | **`✓ built in 8.73s`** |

> 说明：T3/T4 输出中 `已开启 uni统计 2.0` 是既有脚手架的提示，非错误。

### 6.1 截图核验（真实执行）

**小程序 H5 产物**（`apps/client/dist/build/h5` → `python -I -m http.server 5301`）：

```text
320: vw=320 sw=320 sh=2419 bad=0 overlap=0 err=5 errorBlock=false
  title: 懂你的发质，选对每一次洗护。
390: vw=390 sw=390 sh=2361 bad=0 overlap=0 err=4 errorBlock=false
  title: 懂你的发质，选对每一次洗护。
430: vw=430 sw=430 sh=2344 bad=0 overlap=0 err=4 errorBlock=false
  title: 懂你的发质，选对每一次洗护。
```

- `bad=0`：无横向越界；`overlap=0`：无文字被 tabbar 裁切；`errorBlock=false`：首屏无「无法加载」大块报错。
- `err` 为浏览器控制台的 **CORS 报错**：截图时后端（`127.0.0.1:8010`）未启动，`/meta/config`、`/auth/demo` 请求失败 —— 这正是本次要修的「演示数据不可用」场景，页面已降级为一行轻提示且无报错卡（已看图确认）。**该 err 不是前端代码缺陷。**

**H5 公开站**（`vite preview` on `127.0.0.1:5411`，`scripts/qa-capture.mjs`）：

```text
320  home  vw=320 sw=320 sh=2044 bad=0 clip=0 err=0
390  home  vw=390 sw=390 sh=1892 bad=0 clip=0 err=0
430  home  vw=430 sw=430 sh=1899 bad=0 clip=0 err=0
```

全站 390 宽度 12 页回归（`qa-capture.mjs 390 844`，不限定页面）：`home / products / product-detail / ingredients / photo / quiz / report / advisor / profile / checkin / history / analyzing` **全部 `bad=0 clip=0 err=0`**，证明组件与 `global.css` / `editorial.css` 的令牌化未引入跨页回归。

### 6.2 逐张看图结论

| 图 | 结论 |
|---|---|
| `client-home-320/390/430-viewport.png` | 首屏文案逐字正确；320px 无遮挡、无孤字；主次按钮均在 tabbar 之上 |
| `client-home-320-full.png` | 整页 2,419px：无非预期留白；品牌介绍区在页尾完整呈现 |
| `client-home-*-screen2.png` | 4 宫格 320px 四项全部单行；演示数据不可用处为一行轻提示 + 「重试」 |
| `client-home-*-bottom.png` | 品牌介绍区 + 免责声明完整；tabbar 不遮挡末尾文字 |
| `client-launch-320/390.png` | 启动页令牌化后无光晕装饰，按钮为 `HbButton secondary` |
| `client-onboarding-320.png` | 引导页内容垂直居中，圆点/标题/正文/按钮层级正常 |
| `web-home-320/390/430-top.png` | 主标题正确；320px 主次按钮自动换行各占一行；评分徽标不压瓶身文字 |
| `web-home-*-section.png` | 「为「净澈控油」精选」标题在视口内 `bottom=246 < tabbarTop=780`，**未被遮挡** |

---

## 7. 截图目录

```text
docs/ui-upgrade/screenshots/home/
├── capture-home.mjs                    截图脚本（client H5）
├── capture-report.json                 client 三档度量结果
├── client-home-{320,390,430}-viewport.png
├── client-home-{320,390,430}-full.png
├── client-home-{320,390}-screen2.png / -screen3.png / -bottom.png
├── client-launch-{320,390}.png
├── client-onboarding-{320,390}.png
├── web-home-{320,390,430}-top.png
├── web-home-{320,390,430}-full.png
├── web-home-{320,390,430}-bottom.png / -section.png
└── web-{320,390,430}-qa-report.json
```

> `apps/web/docs/qa/` 已被 `.gitignore` 忽略（`.gitignore:77`），因此 H5 截图已复制到上面的受版本管理目录。

---

## 8. 已知问题

1. **小程序真机未验证**：`build:mp-weixin` 仅验证构建退出码为 0，本机无微信开发者工具 GUI，**未在模拟器/真机渲染验证**。已通过「`tokens.scss` 增加 `page` 根选择器」「图标色改用 `currentColor`」两项加固降低小程序端风险，但仍需第五阶段真机确认。
2. **`HbBarChart.vue` 仍有 6 处硬编码色**（`#f7efea`、`#f7a6b4`、`#ef627d`、`#fbd08a`、`#f3b84b`、`#f1e9e4`、`#faf5f2`）。该组件属于 **Agent B** 的可写清单（`FILE_OWNERSHIP.md §3.2`），A 未越界修改。建议 B 在升级图表时一并令牌化。
3. **`ScoreRing.vue`（7 处）与 `ProductVisual.vue`（10 处）仍有硬编码色**，均属 **Agent B / C** 的文件，A 未越界。
4. **`apps/client/src/pages` 与 `apps/web/src/views` 仍有其他页面的硬编码 hex**（client 73 个唯一值、web 152 个唯一值）。A 只负责首页/启动/引导三页，其余页面属 B、C；`INTEGRATION_PLAN.md §4.2` 的目标（client ≤10 / web ≤20）需三阶段合并后由主控统一收口。
5. **`hero__underline` 的下划线装饰**在 H5 Hero 中仍保留（半透明描边，非色块）。它属于品牌手绘元素且未使用新 hex，按 `DESIGN_BASELINE §2.1` 的例外条款保留。
6. **H5 Hero 的商品静物台**依赖 `ProductVisual.vue`（Agent C 文件）。若 C 修改其内部配色，H5 首页静物台观感会变化，需在合并后复核。
7. **`SectionHead` 同时保留 `actionText` 与历史 `action` 入参**：现有 5 个视图使用 `actionText`（无跳转），契约新值 `actionTo` 已在首页外的调用方未强制迁移。后续可在主控合并时统一改为 `actionTo`。

---

## 9. 依赖其他分支的事项

| 依赖 | 说明 |
|---|---|
| Agent B 的 `HbScoreRing` / `HbBarChart` | 若 H5 首页后续要展示环形评分，需要 B 的 `ScoreRing` 令牌化完成 |
| Agent C 的 `ProductVisual` / `ProductCard` | H5 Hero 静物台与「为你推荐」卡片的外观由 C 决定；A 只保证容器与契约 props 正确 |
| 主控的 `MERGE_LOG.md` | 本分支对 `global.css` / `editorial.css` 的令牌化是全站基础，合并时**以本分支为准**（`INTEGRATION_PLAN.md §3.1`），B/C 的新增样式应迁到各自 `<style scoped>` |
| 主控的硬编码色收口 | `INTEGRATION_PLAN.md §4.2` 的统计目标需在合并 B、C 后统一执行 |

---

## 10. 交付红线自检

| 红线 | 状态 |
|---|---|
| 只改 `FILE_OWNERSHIP.md §3.1` 内的文件 | ✅ 全部文件均在 §3.1 清单内（`DemoBanner.vue` 为契约 §2.5 指定的新建文件） |
| 未碰 `pages/detect|report|recommend|products|mine|advisor|care` | ✅ |
| 未改 `package.json` 依赖 | ✅ 未触碰任何 `package.json` |
| 未改 `services/**` | ✅ |
| 未删除既有功能 | ✅ 首页全部跳转与数据绑定保留（问候语/4 入口/档案/养护/推荐/知识/通知/演示横幅） |
| 未新增 `tokens.json` 以外的 hex | ✅ `tokens.json` 未修改；本次新增代码 hex 数为 0（`rgba()` 基色全部来自令牌） |
| 未用 Emoji 当图标 | ✅ 全部 `uni-icons` / `lucide-vue-next` |
| 未用 AI 图/网络图替换品牌资源 | ✅ 只使用既有 `/static/brand/bee.png`、`bee-avatar.png`、`/assets/bee.png` |
| 未在未验证时声称完成 | ✅ 六项命令 + 三档宽度截图均真实执行，未验证项已在 §8 明示 |
