# 发小蜜 HairBee 2.0 · 文件所有权清单（FILE_OWNERSHIP）

> 目的：让第二/三/四阶段三个 Agent 并行开发时**不可能改到同一个文件**。
> 规则：**没有出现在本清单「可写」列的文件，任何 Agent 都不得修改。** 需要修改先向主控 Agent 提交变更申请（格式见 §5）。

---

## 1. 分支与 worktree

| 阶段 | 分支 | worktree 目录 | 负责人 |
|---|---|---|---|
| 第一阶段（基线） | `feature/ui-audit-baseline` | `hairbee`（主工作区） | 主控 |
| 第二阶段（首页/品牌/公共组件） | `feature/ui-home` | `hairbee-wt/ui-home` | Agent A |
| 第三阶段（检测/报告） | `feature/ui-detection` | `hairbee-wt/ui-detection` | Agent B |
| 第四阶段（商城/顾问/个人中心） | `feature/ui-commerce` | `hairbee-wt/ui-commerce` | Agent C |
| 第五阶段（合并） | `feature/ui-integration` | 主工作区 | 主控 |

**强制约束**：三个 Agent 必须在各自的 worktree 内工作，**不得共用同一个目录**。共用目录会让 Agent 互相切换分支，导致全部失败。
每个 worktree 需要自己的 `node_modules`（`npm ci`）与自己的 `.env`；不得共享 `apps/*/node_modules`。

---

## 2. 只读文件（第一阶段的产物，任何 Agent 不得修改）

| 文件 | 说明 |
|---|---|
| `packages/design-tokens/tokens.json` | 唯一令牌源。新增色值必须走变更申请。 |
| `packages/design-tokens/tokens.css` | 由 `tokens.json` 同步生成。 |
| `docs/ui-upgrade/PAGE_AUDIT.md` | 审计结论，只读参考。 |
| `docs/ui-upgrade/DESIGN_BASELINE.md` | 视觉裁决依据。 |
| `docs/ui-upgrade/FILE_OWNERSHIP.md` | 本文件。 |
| `docs/ui-upgrade/COMPONENT_CONTRACTS.md` | 组件接口契约。 |
| `docs/ui-upgrade/INTEGRATION_PLAN.md` | 合并计划。 |
| `apps/client/src/pages.json` | 路由表。新增页面需变更申请。 |
| `apps/web/src/router.ts` | H5 路由表。同上。 |
| `services/**` | 后端全部。UI 阶段不得修改后端（除 §4 明确授权的例外）。 |
| `.github/workflows/**` | 部署流程。 |
| `apps/web-user-center/**`、`apps/web-admin/**`、`apps/admin/**`、`apps/ai-web/**` | 不在本次 UI 升级范围。 |

---

## 3. 各阶段「可写」清单

### 3.1 Agent A · `feature/ui-home`（首页 / 品牌 / 公共组件）

**独占可写**：

```text
apps/client/src/pages/home/index.vue
apps/client/src/pages/launch/index.vue
apps/client/src/pages/onboarding/index.vue
apps/client/src/components/HbButton.vue
apps/client/src/components/HbCard.vue
apps/client/src/components/HbTag.vue
apps/client/src/components/HbEmpty.vue
apps/client/src/components/HbSectionHead.vue
apps/client/src/components/HbModeBanner.vue
apps/client/src/components/HbTabBar.vue
apps/client/src/components/HbNavBar.vue
apps/client/src/components/HbPage.vue
apps/client/src/styles/base.scss
apps/client/src/styles/tokens.scss
apps/client/src/static/brand/**            （图片资源；不得替换为网络图片）
apps/web/src/views/HomeView.vue
apps/web/src/views/LoginView.vue
apps/web/src/components/BeeAvatar.vue
apps/web/src/components/PageHeader.vue
apps/web/src/components/SectionHead.vue
apps/web/src/components/TabBar.vue
apps/web/src/components/SheetModal.vue
apps/web/src/components/ToastHost.vue
apps/web/src/styles/global.css
apps/web/src/styles/editorial.css
apps/web/src/styles/tokens.css             （新建，见 DESIGN_BASELINE §2.1）
```

**只读但可提需求**：

```text
apps/web/src/styles/global.css 中的 .btn / .tabbar 类被 B、C 阶段引用 → A 必须先定稿再交付
```

> A 的交付顺序要求：**先交付 `tokens.scss` / `tokens.css` / `base.scss` / 10 个 `Hb*` 组件**（第 1 个 commit），再交付页面（第 2 个 commit）。这样 B、C 可以在 A 完成组件后 rebase 拿到新组件。

### 3.2 Agent B · `feature/ui-detection`（检测 / 问卷 / 分析 / 报告）

**独占可写**：

```text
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
apps/client/src/api/analysis.ts            （新建，接真实分析链路）
apps/client/src/components/HbBarChart.vue
apps/client/src/components/HbScoreRing.vue （新建）
apps/client/src/components/HbRadarChart.vue（新建，纯 view 实现）
apps/client/src/components/HbTrendLine.vue （新建，纯 view 实现）
apps/client/src/constants/questionnaire.ts （仅在「字段对齐」变更申请通过后可改）
apps/web/src/views/PhotoView.vue
apps/web/src/views/QuizView.vue
apps/web/src/views/AnalyzingView.vue
apps/web/src/views/ReportView.vue
apps/web/src/views/HistoryView.vue
apps/web/src/components/ScoreRing.vue
apps/web/src/data/questionnaire.ts         （仅在字段对齐申请通过后可改）
```

**禁止**：修改 `apps/client/src/pages/home/index.vue` 中的检测入口（属于 A）。如需首页增加「报告预览」区块，走变更申请。

### 3.3 Agent C · `feature/ui-commerce`（商城 / 成分 / 顾问 / 个人中心 / 养护）

**独占可写**：

```text
apps/client/src/pages/recommend/index.vue
apps/client/src/pages/products/category.vue
apps/client/src/pages/products/search.vue
apps/client/src/pages/products/detail.vue
apps/client/src/pages/products/compare.vue
apps/client/src/pages/ingredients/index.vue
apps/client/src/pages/ingredients/detail.vue
apps/client/src/pages/advisor/index.vue
apps/client/src/pages/mine/index.vue
apps/client/src/pages/mine/profile.vue
apps/client/src/pages/mine/favorites.vue
apps/client/src/pages/mine/points.vue
apps/client/src/pages/mine/coupons.vue
apps/client/src/pages/mine/membership.vue
apps/client/src/pages/mine/invite.vue
apps/client/src/pages/mine/notifications.vue
apps/client/src/pages/mine/subscribe.vue
apps/client/src/pages/mine/settings.vue
apps/client/src/pages/mine/privacy.vue
apps/client/src/pages/mine/delete-account.vue
apps/client/src/pages/mine/about.vue
apps/client/src/pages/care/plan.vue
apps/client/src/pages/care/checkin.vue
apps/client/src/pages/care/calendar.vue
apps/client/src/pages/support/help.vue
apps/client/src/pages/support/feedback.vue
apps/client/src/components/HbProductCard.vue （新建）
apps/client/src/components/HbChip.vue        （新建）
apps/client/src/components/HbSearchBar.vue   （新建）
apps/web/src/views/ProductsView.vue
apps/web/src/views/ProductDetailView.vue
apps/web/src/views/IngredientsView.vue
apps/web/src/views/AdvisorView.vue
apps/web/src/views/ProfileView.vue
apps/web/src/views/CheckinView.vue
apps/web/src/components/ProductCard.vue
apps/web/src/components/ProductVisual.vue
```

**禁止**：修改 `apps/client/src/pages/report/*`（属于 B）、`apps/client/src/pages/home/*`（属于 A）。

---

## 4. 共享文件冲突矩阵

下表列出**任何**跨阶段耦合点。标的「A 定稿」表示该文件由 A 独占，B/C 只能读。

| 文件 | Owner | 被谁读 | 冲突风险 |
|---|---|---|---|
| `apps/client/src/components/Hb*.vue`（10 个既有） | A | B、C | **高**：B/C 若 inline 覆写组件样式会与 A 的新样式冲突 → 禁止在页面里写 `:deep(.hb-btn)` |
| `apps/client/src/styles/base.scss` | A | B、C | **高**：B/C 只能使用已定义的 utility class，不得新增 |
| `apps/client/src/styles/tokens.scss` | A | B、C | **高**：同上 |
| `apps/web/src/styles/global.css` | A | B、C | **高**：B/C 只能使用 `.btn` / `.page` / `.eyebrow` 等既有类 |
| `apps/client/src/api/analysis.ts` | B | C（顾问可能需要） | 中：C 如需读报告，用 `apps/client/src/api/user.ts` 既有能力 |
| `apps/client/src/constants/questionnaire.ts` | B | — | 中：字段对齐需变更申请 |
| `apps/web/src/components/ProductCard.vue` | C | — | 低 |
| `apps/client/src/types/index.ts` | **无人可写** | 全部 | **高**：任何类型变更都要申请 |

---

## 5. 变更申请格式

需要修改他人文件时，在 `docs/ui-upgrade/CHANGE_REQUESTS.md`（第五阶段创建）追加：

```markdown
## CR-<序号> · <一句话标题>
- 申请方：Agent A/B/C
- 目标文件：<路径>
- 变更原因：<为什么必须改这个文件，不能改自己的文件>
- 变更内容：<具体 diff 描述>
- 影响面：<会让哪些页面/阶段需要同步改动>
- 主控裁决：待定 / 批准 / 拒绝（附理由）
```

**未经批准就修改他人文件 → 该 Agent 的提交在第五阶段被整体回退。**

---

## 6. 提交规范

```text
<type>(<scope>): <summary>

type:  feat | fix | style | refactor | docs | test
scope: home | detect | report | shop | advisor | mine | care | tokens | web
```

- 每个 Agent 至少产生 **2 个 commit**：`feat(scope): 组件/令牌层` + `feat(scope): 页面层`。
- 禁止 `git add -A`；必须显式列出文件，避免把 `.mimosa/`、`dist/`、`node_modules/` 带入。
- 禁止修改 `package.json` 的 `dependencies`（新增依赖需变更申请）。

---

## 7. 测试归属

| 测试 | Owner | 要求 |
|---|---|---|
| `apps/client` `npm run type-check` | 各自 | 交付前必须为 0 error |
| `apps/client` `npm run test` | 各自 | 不得让既有 2 个 spec 失败 |
| `apps/client` `npm run build:h5:demo` | 各自 | 必须成功 |
| `apps/client` `npm run build:mp-weixin` | 各自 | 必须成功（仅 A、B、C 各自范围内） |
| `apps/web` `npm run typecheck` | 各自 | 0 error |
| `apps/web` `npm run build` | 各自 | 成功 |
| `apps/web` `npm run qa:capture` | 主控 | 第五阶段统一执行 |
| `apps/web` `npm run qa:e2e` | 主控 | 第五阶段统一执行 |
| 后端 `pytest -q` | 主控 | 本次不修改后端，仅做基线 |
