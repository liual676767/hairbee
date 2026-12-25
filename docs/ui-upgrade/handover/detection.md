# Agent B 交接文档 · 第三阶段（检测系统与报告中心）

> 分支：`feature/ui-detection`　worktree：`D:/hairbee-ui-wt/detection`
> 依据：`PAGE_AUDIT.md` §2.5–§2.9 / §3、`DESIGN_BASELINE.md`、`FILE_OWNERSHIP.md` §3.2、`COMPONENT_CONTRACTS.md` §1.10–§1.13 与 §2.7
> 结论先说：**没有接入真实 AI 链路，也没有伪造。** 所有分析结果都是演示数据，页面内均有显式标注。

---

## 1. 完成内容

### 1.1 图表组件（commit 1）

| 文件 | 状态 | 实现要点 |
|---|---|---|
| `apps/client/src/components/HbScoreRing.vue` | 新建 | **两段半圆旋转遮罩**（不是 conic-gradient）：底层 `border` 画轨道 → 左右两个半圆盘在 `overflow:hidden` 容器内绕环心旋转扫过 → 最上层内圆遮罩挖成环。只用 `border / border-radius / transform / overflow`，微信小程序与 H5 都能渲染。支持 `score/max/size/thickness/label/tone/caption/suffix/holeBg/animated`，含 `prefers-reduced-motion` 降级 |
| `apps/client/src/components/HbTrendLine.vue` | 新建 | 点阵 + 绝对定位 1.5px 旋转线段。容器宽度用 `uni.createSelectorQuery().boundingClientRect` 实测（H5 / 小程序都支持）；**量不到宽度时自动降级为「点 + 竖线」**，保证任何环境下不错位。2–12 点可用 |
| `apps/client/src/components/HbBarChart.vue` | 改写 | 补 `height` / `animated` / `showValue` / `tone`；新增 `layout="vertical" \| "horizontal"`、`showLevel` + `levelLabels`、`note`；横向变体同时承担雷达图替代职责 |

**未新增 `HbRadarChart`**（契约 §1.12 已决策：跨端风险，用横向条形替代）。

### 1.2 小程序检测流程 4 页（commit 2）

| 页面 | 关键改动 |
|---|---|
| `pages/detect/index.vue` | 首屏即出主操作（主按钮 + 次按钮 + 取景示意）；拍摄须知折叠到下方卡片；**删除死代码**：`shots` 数组 icon 二次覆盖、`source` 恒为 `'album'` → 改为用 `showActionSheet` 让用户显式选择拍照/相册并把结果作为 source 传入；三套提示（黄块 / 粉块 / 要求块）收敛为 `HbModeBanner` 演示提示 + 一行隐私声明 |
| `pages/detect/upload-quality.vue` | 质检结论 →「通过 / 建议重拍 + 具体原因」，原因逐条来自体积 / 可读性 / 分辨率检查；统一 `HbCard` / `HbEmpty`；未做本机检查时点「下一步」给出明确选择而不是静默拦截 |
| `pages/detect/questionnaire.vue` | 9 步可点击指示器（已答 / 当前 / 未答三态）+ 段式进度条 + 底部序号；选中态按 `DESIGN_BASELINE §6`（`1.5px #EF627D` + `#FDECEF` + 右侧 check）；保留草稿持久化 / 上一步 / 多选上限 4；提交文案仍为「问卷草稿已保存 … AI 分析任务尚未接入」 |
| `pages/detect/progress.vue` | 从说明页升级为「状态占位 + 5 阶段职责表 + 真实状态机字段」。**页内没有任何跑动的进度条或百分比**，并明确写出「当前没有进行中的分析任务」 |

### 1.3 小程序报告中心 6 页（commit 2）

| 页面 | 关键改动 |
|---|---|
| `pages/report/index.vue` | **修掉加载态死锁**：三态互斥 —— `demoLoading` → 骨架；`!report` → `HbEmpty` + 重试（**不论 `demoError` 是否有值**）；`report` → 内容。封面用 `HbScoreRing` 展示「最显著特征」并标注「演示相对特征值 · 非综合评分 · 规则推导」；特征图 → 横向条形 + 数值 + 等级；分析依据 → 时间线；**新增「风险提示与信息边界」**（只聚合 `evidence.unknown` + `care_advice.avoid`）；快捷入口 → 横向滚动卡 |
| `pages/report/trend.vue` | `HbTrendLine` 展示新旧两点；**显式写明「当前只有 2 个数据点，趋势线仅用于说明图表结构，不足以判断发质变化」**；缺值维度不补齐、不做趋势推断 |
| `pages/report/history.vue` | 按「本月 / 更早」时间分组 + 组内数量；筛选带计数；空态用 `HbEmpty` |
| `pages/report/compare.vue` | 并列卡 + 差异行高亮（玫红左线 + 底色 + 维度名变色）+ 差异 / 一致 / 不可比计数；不可比项明确标注 |
| `pages/report/deep-care.vue` | 5 张等权长文卡 → 「清洁 / 护理 / 避雷」三组，组头带说明 |
| `pages/report/poster.vue` | 禁用按钮从「和可用按钮一样」改为虚线框 + 灰字 + 「未开放」徽标 + 可点击的原因说明；可用主操作只有「复制分享文案」 |

### 1.4 H5 检测与报告 5 视图 + 拆分（commit 3）

| 文件 | 关键改动 |
|---|---|
| `views/PhotoView.vue` | 保持结构，只做令牌替换（`<style>` 内裸 hex 已清零）。**隐私未勾选时主 CTA `disabled` + `aria-disabled` + `aria-describedby`，按钮下方显示黄底原因**（原来可点击、只弹 toast） |
| `views/QuizView.vue` | 新增步骤指示器（序号圆点三态，可回跳已答/当前题）+ 线性完成度条；「上一题」保留并清理了无意义的 `:disabled="step === 0 && false"` |
| `views/AnalyzingView.vue` | **新增显式声明**「当前为演示进度，非真实模型推理：页面按固定时间推进并展示示例报告，未调用视觉模型或大模型」（进度卡下方 `--hb-text-3` 小字）；环形标签改「演示进度」，页脚改「演示模式 · 前端计时器驱动」；步骤描述加「接入后：」前缀避免被误读为正在执行 |
| `views/ReportView.vue` | 从 **1301 行拆到 713 行**；抽出 3 个子组件（见下）；**「置信度 92%」加「· 规则推导」**，环下也加 `caption="规则推导"`；新增数据来源说明行（读 `aiMetadata.generationMethod`，`rule_engine` 时不称 AI 生成）；免责声明按来源切换措辞 |
| `views/HistoryView.vue` | 新增时间筛选（全部 / 近 30 天 / 更早，带计数）与「本月 / 更早」时间分组；置信度标签加「· 规则推导」 |
| `components/ScoreRing.vue` | 加 `caption` + `label` props（契约 §2.7）与 `max` 支持；`caption` 继承父级文字色，深色封面卡上可读 |

**新建**（本人新建目录，在可写范围内）：

```text
apps/web/src/components/report/ReportCoverCard.vue   封面主卡 + 环形评分（204 行）
apps/web/src/components/report/ReportSignals.vue     五项信号（176 行）
apps/web/src/components/report/ReportPoster.vue      分享海报弹层内容（343 行）
```

### 1.5 新增的截图工具

`apps/web/scripts/capture-detection.mjs` —— client H5 构建产物的 320/390/430 截图 + 横溢/文本裁切/死锁检测。
本地后端的 `CORS_ORIGINS` 只允许 5173–5175（`services/api/app/core/config.py:45`），5302 预览端口会被浏览器拦，
因此脚本用 Node `fetch` 取真实数据后回填（**只改截图环境，不改后端也不改前端**）。`offline` 参数可模拟后端不可达。

---

## 2. 修改 / 新增 / 删除文件

**修改（全部在 `FILE_OWNERSHIP.md` §3.2 内）**

```text
apps/client/src/components/HbBarChart.vue
apps/client/src/pages/detect/index.vue
apps/client/src/pages/detect/upload-quality.vue
apps/client/src/pages/detect/questionnaire.vue
apps/client/src/pages/detect/progress.vue
apps/client/src/pages/report/index.vue
apps/client/src/pages/report/deep-care.vue
apps/client/src/pages/report/history.vue
apps/client/src/pages/report/compare.vue
apps/client/src/pages/report/trend.vue
apps/client/src/pages/report/poster.vue
apps/web/src/views/PhotoView.vue
apps/web/src/views/QuizView.vue
apps/web/src/views/AnalyzingView.vue
apps/web/src/views/ReportView.vue
apps/web/src/views/HistoryView.vue
apps/web/src/components/ScoreRing.vue
```

**新增**

```text
apps/client/src/components/HbScoreRing.vue
apps/client/src/components/HbTrendLine.vue
apps/web/src/components/report/ReportCoverCard.vue
apps/web/src/components/report/ReportSignals.vue
apps/web/src/components/report/ReportPoster.vue
apps/web/scripts/capture-detection.mjs
docs/ui-upgrade/screenshots/detection/**            （截图产物）
docs/ui-upgrade/handover/detection.md               （本文件）
```

**删除**：无。
**未改**：`apps/client/src/api/analysis.ts`（**没有新建** —— 没有真实接口可接，建一个空壳会给第五阶段误导）、`constants/questionnaire.ts`、`types/index.ts`、`package.json`、后端任何文件。

---

## 3. Commit SHA

| # | SHA | 内容 |
|---|---|---|
| 1 | `86db9f8` | `feat(detect): 新增 HbScoreRing / HbTrendLine 图表组件并扩展 HbBarChart` |
| 2 | `43003cc` | `feat(detect): 小程序检测流程 4 页与报告中心 6 页升级` |
| 3 | `9059718` | `feat(detect): H5 检测与报告视图升级、ReportView 拆分与 ScoreRing caption` |
| 4 | `9a8e3e8` | `docs(detect): 第三阶段交接文档与 320/390/430 截图核验产物` |
| 5 | `e0ffd3a` | `style(detect): 收敛检测与报告页残留裸 hex 到 --hb-* 令牌` |
| 6 | `64199e2` | `docs(detect): 同步最终构建后的 390px 报告截图与检测指标` |
| 7 | `85d5ee1` | `docs(detect): 交接文档补全全部 commit SHA` |
| 8 | `d7a563b` | `chore(detect): 截图 PNG 移出版本控制，与 feature/ui-integration 的决策对齐` |

> 说明：`feature/ui-integration` 已在 `b2350fe` 把截图 PNG 移出版本控制（136 个 PNG / 36MB）。
> 第 8 个 commit 是我的分支与之对齐的动作：PNG 从索引移除但**保留在磁盘**，
> 仅 4 份 `report-*.json` 检测指标继续入库。截图验收以磁盘文件为准。

---

## 4. 测试结果（均为真实执行）

```text
npm --prefix apps/client run type-check        → 0 error
npm --prefix apps/client run test              → 2 files / 8 tests passed
npm --prefix apps/client run build:h5:demo     → DONE Build complete
npm --prefix apps/client run build:mp-weixin   → DONE Build complete
npm --prefix apps/web run typecheck            → 0 error
npm --prefix apps/web run build                → ✓ built
```

**截图自动化实测**（`bad` = 横向越界元素数，`clip` = 文本裁切数，`err` = 控制台错误数）：

```text
client 320：detect / questionnaire / report / report-trend / report-compare  全部 bad=0 clip=0 err=0
client 390：同上                                                             全部 bad=0 clip=0 err=0
client 430：同上                                                             全部 bad=0 clip=0 err=0
client 390 offline：report → deadlock=false empty=true（死锁修复已验证）
web 320：photo / quiz / report / analyzing                                  全部 bad=0 clip=0 err=0
web 390：photo / quiz / report / analyzing / history                        全部 bad=0 clip=0 err=0
web 430：photo / quiz / report / analyzing                                  全部 bad=0 clip=0 err=0
```

---

## 5. 截图目录

```text
docs/ui-upgrade/screenshots/detection/
├── client-320/            detect / questionnaire / report / report-trend / report-compare（-top / -full / -bottom）
├── client-390/            上述 + detect-upload-quality / progress / report-history / report-deep-care / report-poster
├── client-390-offline/    report（后端不可达，验证死锁修复）
├── client-430/
├── web-320/               photo / quiz / report / analyzing
├── web-390/               上述 + history + history-group-detail.png
├── web-430/
├── zoom-detect-390.png    检测入口首屏放大
└── zoom-ring-390.png      封面环形评分放大
```

**逐张已核对的结论**

- 报告页不再出现「正在加载演示报告…」；后端断开时显示「演示报告暂时无法加载」+ 重新加载按钮。
- 分析页（H5）在进度卡下方有灰底声明条「当前为演示进度，非真实模型推理…」，环形标签为「演示进度」。
- 320px 下 detect 首屏标题不换行溢出、取景框与按钮不重叠；报告封面环形 112px + 说明文字在 320px 下仍两列排布、无遮挡。
- 报告页环形评分的「规则推导」caption 在深玫红封面卡上改为继承色后清晰可读。

---

## 6. 已知问题与未验证事项（诚实披露）

1. **问卷字段仍未与后端对齐**（`PAGE_AUDIT §2.7` 第 1 条硬阻塞）。我没有做字段映射 —— 需要变更申请与后端 schema 一起决定，且 `extra="forbid"` 下任何猜测都会导致 422。因此：问卷只在本机持久化，**不提交后端**，页面文案如实说明。
2. **没有 `api/analysis.ts`**。当前 `apps/client/src/api/` 仍只有 `auth/meta/user` 三个文件；没有真实接口可接，建空壳文件会让第五阶段误判为「链路已通」。
3. **真机未验证**：「两段半圆旋转遮罩」与「测量宽度后画线段」在微信开发者工具与真机上的表现**未实测**（本机无开发者工具 GUI）。两条实现都设计了降级路径（宽度量不到 → 点 + 竖线），但建议第五阶段在真机补一次。
4. **`conic-gradient` 未使用** —— 按任务要求选择了两段半圆方案，代价是圆环颜色为纯色（`tone` 三选一），不能做渐变环。若要渐变环需要真机验证后再改。
5. **H5 `ReportPoster.vue` 的二维码是占位点阵**（页面内已注明「演示版式」），非真实二维码；`AnalyzingView` 仍是替换式跳转，进度环由 `conic-gradient` 绘制（H5 支持，不受小程序限制）。
6. **后端限流**：连续截图会触发后端 429（`/auth/demo` 频率限制），重跑单页即可。不影响前端逻辑。
7. **截图用的 API 回填是脚本层适配**，不是前端代码的一部分。若第五阶段要在 5302 端口直接看真实数据，需要把该端口加入后端 `CORS_ORIGINS`（属后端变更，我未改）。
8. **截图 PNG 未入库**：`feature/ui-integration` 在 `b2350fe` 决定把截图移出版本控制（36MB 二进制），
   我的 `d7a563b` 与之对齐 —— `docs/ui-upgrade/screenshots/detection/` 下的 108 个 PNG 仍在磁盘上可查阅，
   但不再被 git 跟踪；入库的只有 4 份 `report-*.json`（每页 `bad/clip/err` 计数与死锁检查结果）。
   第五阶段做 `SCREENSHOT_INDEX.md` 时请以磁盘文件 + 这些 json 为准，不要期待 `git archive` 里带图。
9. `apps/web/docs/qa/` 是 `qa-capture.mjs` 的默认输出目录（脚本固定写 `docs/qa`，在 `apps/web` 下运行即为
   `apps/web/docs/qa`）。我按任务要求把需要的图复制到了 `docs/ui-upgrade/screenshots/detection/`，
   并删掉了自己在 `apps/web/docs/qa` 下新增的 320/390/430 目录（该目录含仓库原有的已跟踪文件，已恢复原状）。

---

## 7. 依赖其他分支的事项

- **依赖 Agent A**：`HbCard` 的 `title/subtitle/actionText`（契约 §1.3）、`HbEmpty` 的 `actionVariant/imageSrc`（§1.5）、`HbSectionHead` 的 `eyebrow/actionIcon`（§1.6）目前**尚未在 A 的组件里实现**。我的页面已尽量只用现有 props（例如没有用 `HbCard` 的 `title`），所以 A 落地后无需返工，但也不会自动获得这些能力。
- **A 的 `HbButton` primary 去渐变**（契约 §1.2 破坏性变更）会直接影响检测入口与问卷的主按钮观感 —— 我的页面没有覆写按钮样式，能直接承接。
- **`HbModeBanner` 只在 `isDemoMode` 时渲染**：我在 `report/index.vue` 里保留了它，若 A 改了渲染条件需同步确认。
- **第五阶段**：`ReportView.vue` 拆分后新增了 `apps/web/src/components/report/` 目录，合并时请把它一并纳入 B 的文件集合（`FILE_OWNERSHIP.md` 未列出该目录）。
