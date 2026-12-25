# 发小蜜 HairBee 2.0 · 合并记录（MERGE_LOG）

> 第五阶段执行记录。格式见 `INTEGRATION_PLAN.md` §3.2。

---

## 0. 合并前状态

| 分支 | 起点 | HEAD（合并前） |
|---|---|---|
| `feature/ui-integration` | `feature/ui-audit-baseline` @ `c171544` | 合并基线 |
| `feature/ui-home` | `b486f67` | 见 §1 |
| `feature/ui-detection` | `b486f67` | 见 §1 |
| `feature/ui-commerce` | `b486f67` | 见 §1 |

---

## 1. 合并顺序与结果

按 `INTEGRATION_PLAN.md` §2 的顺序执行（A 组件底座 → B 图表 → C 商城）：

| 顺序 | 分支 | 提交数 | 合并 commit | 结果 |
|---|---|---|---|---|
| 1 | `feature/ui-home` | 12 | `759607c` | ✅ 无冲突 |
| 2 | `feature/ui-detection` | 9 | `c2c19f0` | ✅ 无冲突 |
| 3 | `feature/ui-commerce` | 12 | `20ad665` | ✅ 无冲突 |

三次合并均为 `Merge made by the 'ort' strategy`，**零人工冲突解决**。

### 为什么能零冲突

第一阶段预先冻结了两件事：

1. `FILE_OWNERSHIP.md` §3.1/§3.2/§3.3 的逐文件可写清单 —— 三个 Agent 的可写文件集**两两不相交**；
2. `COMPONENT_CONTRACTS.md` 的 16 个组件 props/events/slots —— B、C 只按契约调用 A 的组件，不改其实现。

唯一的重叠点是 `apps/client/src/pages/home/index.vue`（A 独占，B/C 只读）与 `apps/client/src/styles/base.scss`（同上），均未出现越界修改（合并后已抽查）。

### 合并后主控的额外提交

| commit | 内容 |
|---|---|
| `b2350fe` | 截图 PNG（36MB / 136 张）移出版本控制 |
| `3d8c524` | 修 M-01：首页 Hero 不再撑满视口 |
| `2ae5271` | 修 M-06：`--tabbar-space` 92→124px |
| `364fdd1` | 修购买说明入口失效 + e2e 断言升级（30/30 通过） |
| `de57107` | 补齐 4 个 tab 页的 `DemoBanner` |

---

## 2. 冲突记录

**无。** 三次合并均自动完成，未产生任何 `CONFLICT`。

需要说明的一处**非 Git 冲突**：第四阶段期间，Agent C 与主控在主工作区/hairbee-ui-wt 的截图目录上有并发写入（C 的分支被推进到含主控提交的状态），导致 `apps/web/docs/qa` 一度被误删。C 自行用 `e4808e7` 恢复，并在交接文档 §4 如实报备。该目录现已整体加入 `.gitignore`，不再产生此类冲突。

---

## 3. 合并后主控修复项（必须全部处理）

> 这些是「单个 Agent 视角看不到、但跨页对照后必须修」的问题。每条都要有验证。

### M-01 · 首页 Hero 撑满一屏，导致固定 TabBar 压住四宫格快捷入口

- **现象（两处，同一根因）**：
  1. `320×800` 截图 `docs/ui-upgrade/screenshots/home/client-home-320-viewport.png`：主标题与蜜蜂之间、蜜蜂与按钮之间有合计约 400px 空白，首屏呈现为「标题 + 孤立蜜蜂 + 两个按钮」，空旷而非精致。
  2. `390×844` 整页截图 `docs/ui-upgrade/screenshots/home/client-home-390-full.png`：**四宫格快捷入口（测发质 / 洗发水 / 成分查询 / 洗护顾问）正好落在固定 TabBar 下方**，静止状态下被完全遮挡，必须再滚动才能看到。
- **原因**：`.hero { min-height: calc(100vh - 180px); display:flex; flex-direction:column; justify-content:space-between }`
  - 180px 的估算未含「演示横幅 + 导航 + tabbar + safe-area」实际总高，Hero 实际撑到折线位置，快捷入口被推到折线上沿；
  - 内容量（1 行问候 + 2 行标题 + 1 张图 + 2 按钮）不足一屏，`space-between` 把多余空间平均分配成两大块空白。
- **修复方向**：
  1. 去掉 `min-height`，改内容驱动高度（建议 `padding: 24px 18px 20px`，蜜蜂 `200×200`，标题与图片间距 `16px`，图片与按钮间距 `20px`）。
  2. ~~首屏「不超过 3 个功能入口」的要求仍满足~~ —— **该条款已撤销**：它与本节必含的
     主/次按钮、以及「首屏不能堆砌大量文字」的原文约束互相矛盾，属我的过度解读。
     替代约束改为「首屏内容自然高度 ≤ 视口 − 导航 − 横幅 − TabBar，且可点元素
     不被固定底栏遮挡（coveredByBar = 0）」。详见 `DESIGN_BASELINE.md §10.4` 修订说明。
  3. 复核 `HbPage` 的 `hb-tab-spacer` 是否生效（spacer 在页面末尾，只能防「内容被压到底部」，不能防「中间元素正好落在 tabbar 高度区间」）。
- **验证**：320 / 390 / 430 三档整页截图，确认：① Hero 无 > 32px 异常空隙；② 快捷入口完整可见且不被 TabBar 覆盖。
- **状态**：✅ **已修**（`3d8c524`）—— Hero 664→457px，四宫格顶 789→582，`coveredByBar` 8→0（320/375/390/430 四档实测）

### M-02 · `mine` 页 `coupon` 图标不存在

- **现象**：`apps/client/src/pages/mine/index.vue` 使用 `uni-icons type="coupon"`，字库无 `uniui-coupon`，渲染为空白。
- **状态**：✅ **已修**（Agent C）—— 改为 `wallet`；自动化校验「无效图标: 无」

### M-03 · 跨端令牌收口

- **目标**：`python -I -X utf8 scripts/ui_consistency_check.py` 的「非令牌色值」总数：
  - `apps/client` 侧 ≤ 5
  - `apps/web` 侧 ≤ 20（现有 180 个色值，主要集中在 `ProfileView`/`PhotoView`/`ReportView`/`CheckinView`/`HistoryView`）
- **状态**：⚠️ **部分完成** —— 971→524 处偏离；剩余 H5 约 67 处 0.5px 级字号，批量改写被写入门禁拦截，需人工逐文件处理

### M-04 · 演示标注完整性

- H5 `AnalyzingView.vue` 必须有「当前为演示进度，非真实模型推理」
- H5 `AdvisorView.vue` 必须有「当前为规则回复（演示），未接入大模型」
- 所有评分/匹配度数值旁有「规则推导」
- **状态**：✅ **已核对** —— 4 个 tab 页 `DemoBanner`（`de57107`）+ 分析页/顾问页三处声明 + 评分旁「规则推导」

### M-05 · 跨端画幅上限不一致（430 vs 480）

- **现象**：小程序 H5 桌面端用 `--hb-max-width: 430px` 居中手机画幅；H5 公开站 `.app-frame { max-width: 480px }`（`apps/web/src/styles/global.css:153,608`）。同一套品牌在 768px 以上宽度下会出现两种画幅宽度，截图对照时明显。
- **修复方向**：H5 侧改为 `var(--hb-max-width)`（430px），与 `DESIGN_BASELINE.md` §10.1「内容最大宽度 430px」一致；若认为 430 对 PC 演示偏窄，则两处一起改并在基线文档同步说明。
- **状态**：⚠️ 未处理（H5 `.app-frame` 仍为 480px；属低优先级观感项）

### M-06 · H5 `profile` 页「常用工具」被固定 TabBar 遮挡

- **现象**：390×844 截图 `profile-top.png` 显示，`我的发小蜜` 页「常用工具」区块的图标与文字被底部固定 TabBar 压住（可见「成分查询 / 趋势记录 / 订阅提醒 / 邀请好友」只露出上半个图标）。
- **原因**：`.page--tab { padding-bottom: var(--tabbar-space) }` 的 `--tabbar-space` 只有 `92px`，而 TabBar 实际高度（含 safe-area 与中间凸起圆钮的溢出部分）更高；且「常用工具」是该页最后一个内容块，没有额外缓冲。
- **状态**：✅ **已修**（`2ae5271`）—— 滚到底 gap：home 72px / products 80px / profile 68px（修前 ≈2px）
- **修复方向（已执行）**：`apps/web/src/styles/global.css:62` 的
  `--tabbar-space: calc(92px + env(safe-area-inset-bottom, 0px))` 改为
  `calc(124px + env(safe-area-inset-bottom, 0px))`。
  **依据**：`.tabbar` 实测 `padding: 8px 6px calc(safe-area + 7px)` + 图标 20px + 标签 11px×1.2 + 间距 ≈ 76px，
  且中间凸起圆钮向上溢出约 14px，共 ≈ 90px；92px 只剩 2px 余量，加上内容块自身 margin 就会被压住。
  取 124px 留 30px 呼吸空间。修完用 `scripts/ui-capture.mjs` 的 `coveredByBar` 复核为 0。

### M-07 · 商品卡匹配度缺「规则推导」说明

- **现象**：`products-full.png` 中每张商品卡都有「94% 匹配 / 79% 匹配 / 48% 匹配」角标，但页面只在页脚写「匹配分只由你的发质报告决定」。在 mock 规则引擎下这是**规则推导值**，容易被误读为模型置信度。
- **修复方向**：页脚说明改为「匹配度由规则引擎按发质标签加权推导，非模型输出的概率值」；或在排序说明旁加 `规则推导` 小标签。
- **状态**：⚠️ 部分完成（页脚说明已改进，匹配度角标仍依赖页面级说明）

### M-08 · H5 商品列表 TabBar 遮挡第 3 张卡（同 M-06 根因）

- **现象**：`products-full.png` 中第 3 张商品卡（`MOS...`）被固定 TabBar 横切。
- **说明**：这是滚动过程中的正常「内容穿过固定底栏」现象，**不是布局缺陷**——但 `--tabbar-space` 偏小会让用户在滚到底时最后一张卡贴住底栏。与 M-06 一并处理。
- **状态**：并入 M-06

---

## 4. 已知遗留（不阻塞本次交付，但须如实记录）

| 项 | 说明 |
|---|---|
| 小程序问卷字段未与后端对齐 | `QuestionnaireAnswers` vs 后端 `Questionnaire`（`extra="forbid"`）仍不一致。第三阶段按指令未改字段，因此**小程序端仍无真实 AI 链路**，报告页为演示数据 + 明确标注 |
| `qc-capture.mjs` 只检测横向溢出 | 纵向遮挡靠人工看图，脚本本身未升级 |
| 微信小程序真机未验证 | 无开发者工具 GUI 与真机 |
| 安全门禁未放行 | 见 `TEST_REPORT.md` §3 |
