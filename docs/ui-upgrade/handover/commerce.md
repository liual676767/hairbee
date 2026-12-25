# 第四阶段交接 · 商品商城 / AI顾问 / 个人中心

> 分支 `feature/ui-commerce` · worktree `D:/hairbee-ui-wt/commerce`
> 基线 `b486f67`（第一阶段令牌层）→ 交接点 `ccf8609`
> 本文按 `docs/ui-upgrade/INTEGRATION_PLAN.md` §9 的骨架编写。

---

## 1. 完成内容

### 1.1 新建三个通用组件（client）

| 组件 | 实际实现 |
|---|---|
| `HbProductCard.vue` | `layout: grid \| list` 两档；有 `fitScore` 时左上角显示匹配度角标 + `fit-caption`（默认「规则推导」）；`fitReason` 单行理由；心形收藏；`click / toggle-favorite / compare` 三事件。**无图时用纯 `view` 画瓶身剪影**（5 套令牌配色按 id 稳定哈希），不引用网络图片。容量与瓶盖用不同类名（`.hbc__spec` / `.hbc__cap`） |
| `HbChip.vue` | 默认 / 选中 / 可关闭三态，`sm` `md` 两档；根类名 `.hbchip`，避免与 `base.scss` 全局 `.hb-chip` 叠加 |
| `HbSearchBar.vue` | `readonly` 时不聚焦、整体触发 `click`（用于跳独立搜索页）；`search / clear / update:modelValue` 三事件 |

### 1.2 推荐页（`pages/recommend/index.vue`，854 → 827 行重写）

- **修复整页塌陷**：原来演示态只渲染一句「个性化推荐尚未接入」的 `HbEmpty`，现直接渲染 `demoOverview.recommendations` 的 3 条演示商品，用 `HbProductCard` 成列展示。
- 三重演示标注：顶部 `HbModeBanner` + 「共 3 款演示商品」区块说明 + 每张卡「演示匹配分 · 规则推导」。
- 8 个需求分类由「点击跳转」改为 `HbChip` 横向滚动**就地筛选**（有选中态，再点取消），另保留「查看分类页 ›」。
- 分段控件改为 `transform: translateX` 滑动指示条 + `220ms` 缓动，`prefers-reduced-motion` 下降级。
- 搜索框改为 `HbSearchBar` `readonly`，点击跳 `products/search`。
- 新增底部筛选弹层（纯 `view` + 遮罩，非原生组件）：品牌（由演示数据去重）、功效/需求（7 个词）、价格 3 档 + 不限、排序 3 项；弹层内注明「演示数据没有销量字段，因此不提供销量排序」。
- `match_basis` 分类：剔除预算类条件（「预算 50 至 150 元」），再按发质词表 / 功效词表分组为「适合发质」「主要功效」，不补写商品字段。
- 筛选为空时给如实空状态（`共 0 款` + 清除筛选），不虚构补位商品。

### 1.3 商品详情（`pages/products/detail.vue`）

- CSS 瓶身主视觉 + 「演示数据 / 规格」角标 + 收藏；头部品牌 → 名称 → 现价大字 + 规格 + 每 100ml 单价 + 演示编号。
- 结构化表格行（核心功效方向 / 适用发质 / 成分说明 / 使用注意），**缺失项如实写「演示商品未接入真实成分表…」**，不补写功效。
- AI 匹配理由：`match_basis` 用 `HbChip` 呈现 + 「匹配分由规则推导，不是医学准确率」说明。
- 使用方法 4 步编号列表（末步复用 `cautions`）。
- **「前往购买」演示态为禁用灰按钮** + 常驻小字「演示数据，无真实购买链接」。
- 补齐 `HbModeBanner`（`c478b58`）。

### 1.4 成分百科（`pages/ingredients/{index,detail}.vue`）

- 列表页：`HbSearchBar` + 分类 `HbChip` 横向筛选；卡片含名称 / INCI / 分类与别名 / 一句话结论 / 适用；右上角「+ 对比」；顶部「对比（n/2）」与可关闭已选 chip。
- 成分对比：选 2 个 → 底部弹层并列 `INCI / 分类 / 主要功能 / 适用条件 / 注意事项 / 别名` 6 行；不足 2 个给提示；**不生成「哪个更好」结论**。
- 详情页：结构化分区（基本信息 / 功效 / 适用与禁忌 / 资料来源 / 相关商品联动）；相关商品只按 `applicable` 文字命中演示商品匹配依据，卡片内注明「不代表该商品真实含有此成分」。

### 1.5 AI 顾问（`pages/advisor/index.vue`）

- 顶部 `HbModeBanner` + 独立诚实声明块「当前为演示界面，AI 顾问尚未接入真实服务」。
- 引导态：蜜蜂头像 +「你好，我是小蜜。」+ 5 个快捷问题卡（报告解读 / 成分查询 / 推荐依据 / 养护安排 / 日常护理）；点击**只填入输入框不发送**，并在引导态末尾写明「点击卡片只会把问题填进输入框，不会发送 —— 因为没有真实服务在回答」。
- 发送后不用 `uni.showModal`，改为用户气泡 + 对话流内**系统提示气泡**，说明未接入、不返回模拟回答，并给「去成分百科 / 查看我的报告」入口。
- 能力说明 5 条收敛为编号单行 + 「接入后可以做什么 · 规划中」标签 + 尾注「不代表当前已可用」。
- 输入框上方常驻「当前为规则/演示界面，未接入大模型，发送后只会得到未接入说明」。

### 1.6 个人中心（`pages/mine/index.vue` + 11 个子页）

| 项 | 实际处理 |
|---|---|
| 优惠券图标空白方块 | 图标名 `coupon` 在 uni-icons 字库不存在 → 改 **`wallet`**（会员中心 `vip`、蜜豆 `medal`）；`wallet` 已确认存在于 `uniicons_file.ts` |
| 三态用户卡 | 共用一套骨架，只改文案与徽标（演示账号 / 会员等级 / 未登录）；演示手机号单独带「演示」小标 |
| 权益数字「—」 | 无数据时显示「登录后查看」/「未接入」小字；有数据时数字 + 单位（张/颗/款/份），下方注明数据来源 |
| 列表样式 3 套 → 2 套 | 收敛为数字块 + 统一 `row` 列表项（图标 + 标题 + 说明 + 可选徽标 + 箭头）；8 宫格工具与 7 项账号安全共用同一套 |
| 演示/正式文案混杂 | 统一交给 `HbModeBanner`，正文不再重复「当前演示数据」；各入口用 `演示 / 未接入 / 未启用` 徽标表达 |
| 会员/积分入口 | 均带徽标；会员页开通按钮 `disabled` + 「支付未接入」 |

11 个子页改动要点：`profile`（性别选择改 `HbChip`）、`favorites`（复用 `HbProductCard` + 新增加入对比）、`points`（统一列表项 + 编号规则）、`coupons`（券卡改「左金额 + 右信息 + 底部状态」）、`membership`（档位卡统一 + 开通禁用）、`invite`（口径统一为「功能未启用」）、`notifications`（统一消息卡 + 单次演示标签）、`subscribe`（顶部「订阅通道未配置」+ 开关仅落本机）、`settings`（模式切换由原生 picker 改 `HbChip` 分段）、`privacy`（多卡收敛为单卡多行 + `HbChip` 状态）、`delete-account`（危险区独立 + 需手输确认文字才可点）、`about`（版本 `HairBee 2.0`，`APP_VERSION` 降级为构建标识）。

### 1.7 养护 3 页

- `care/plan`：横向进度条 + 7/14/21 三个里程碑节点（`done/next/todo`）+ 三张节点卡（天数 / 目标 / 蜜豆 / 解锁状态）。
- `care/checkin`：未打卡 `primary`「完成今日打卡」；已打卡 `soft` 禁用 + 「今日已打卡」；反馈由 modal 改 toast；21 格进度条改 `flex:1` 均分（修掉 390px 换行成两排）。
- `care/calendar`：图例合并四项；7/14/21 格加金色边框 + `★` 角标（原来把日期重复画了一遍）。

### 1.8 H5 端 6 个视图

| 视图 | 实际改动 |
|---|---|
| `ProductsView.vue` | 排序从「单按钮循环」改 `SheetModal` 内直接选（三项带说明与选中勾）；计数行去掉与 chip 重复的「· 全部」，只留「共 N 款 + 当前排序」 |
| `ProductDetailView.vue` | **1287 → 644 行**，拆出 `components/product/` 四个组件；「前往购买」无链接时 `disabled` + 常驻说明 |
| `IngredientsView.vue` | 搜索 / 筛选 / 展开时**隐藏 spotlight**（新增 `searching` 计算），显示「正在按 X 查看 N 条结果 + 清空」 |
| `AdvisorView.vue` | **新增显式声明块「当前为规则回复（演示），未接入大模型」**；顶部状态「在线」改「规则回复」；底部 hint 同步 |
| `ProfileView.vue` | **2286 → 519 行**，拆出 `components/profile/` 四个组件；权益数字只在会员主卡出现一次；会员开通按钮禁用 + 「支付未接入」 |
| `CheckinView.vue` | 点阵图例与周视图图例合并为一份四项图例；周视图头改「本周 n/7 天」 |

### 1.9 截图核验中修掉的 6 处真实缺陷（`00167fc`）

1. `HbProductCard` 容量文字与瓶盖共用 `.hbc__cap`，导致「400ml」被渲染成 22px 宽的粉色块 → 容量拆出 `.hbc__spec`。
2. 推荐页 `match_basis` 把「预算 50 至 150 元」误归入「主要功效」→ 预算词单独剔除。
3. `ingredients/index` 一句话结论重复了卡片底部已有独立一行的「适用：xxx」→ 只返回 `functionDesc`。
4. `ingredients/detail` 直接进入本页时未加载演示快照，「相关商品联动」误报无关联 → `onShow` 调 `ensureSessionForMode`。
5. `care/checkin` 21 格打卡条 `width` 未计入 `gap`，390px 换行成两排 → 改 `flex:1`。
6. `care/calendar` 里程碑角标把日期重复画了一遍 → 改 `★`。

---

## 2. 修改文件

`git diff --stat b486f67 ccf8609 -- apps/client/src apps/web/src` 的真实清单（41 个文件，8781 insertions / 4822 deletions）：

| 文件 | 改动要点 |
|---|---|
| `apps/client/src/components/HbChip.vue` | 新增：三态 chip，`sm/md` 两档 |
| `apps/client/src/components/HbProductCard.vue` | 新增：grid/list 双布局商品卡，无图时 CSS 瓶身 |
| `apps/client/src/components/HbSearchBar.vue` | 新增：可读搜索框 + 搜索/清空事件 |
| `apps/client/src/pages/advisor/index.vue` | 重写：演示声明块 + 系统提示气泡 + 快捷问题卡 |
| `apps/client/src/pages/care/calendar.vue` | 图例四项合并、`★` 里程碑角标 |
| `apps/client/src/pages/care/checkin.vue` | 已打卡禁用态、toast 反馈、21 格改 `flex:1` |
| `apps/client/src/pages/care/plan.vue` | 进度条 + 7/14/21 里程碑三态卡 |
| `apps/client/src/pages/ingredients/detail.vue` | 结构化分区 + 相关商品联动（`onShow` 补会话） |
| `apps/client/src/pages/ingredients/index.vue` | 搜索 + 分类筛选 + 双选对比弹层；结论去重 |
| `apps/client/src/pages/mine/about.vue` | 版本改 `HairBee 2.0` + 能力现状分区 |
| `apps/client/src/pages/mine/coupons.vue` | 券卡重排为左金额 / 右信息 / 底部状态 |
| `apps/client/src/pages/mine/delete-account.vue` | 危险区独立 + 手输确认才可提交 |
| `apps/client/src/pages/mine/favorites.vue` | 复用 `HbProductCard` + 加入对比入口 |
| `apps/client/src/pages/mine/index.vue` | 优惠券图标 `coupon`→`wallet`；列表收敛为单套 `row`；权益数字三态 |
| `apps/client/src/pages/mine/invite.vue` | 奖励口径统一为「功能未启用」 |
| `apps/client/src/pages/mine/membership.vue` | 档位卡统一 + 开通按钮禁用 |
| `apps/client/src/pages/mine/notifications.vue` | 统一消息卡 + 单次演示标签 |
| `apps/client/src/pages/mine/points.vue` | 列表项与编号规则统一 |
| `apps/client/src/pages/mine/privacy.vue` | 多卡收敛为单卡多行 + `HbChip` 状态 |
| `apps/client/src/pages/mine/profile.vue` | 性别选择改 `HbChip` |
| `apps/client/src/pages/mine/settings.vue` | 模式切换 picker→`HbChip` 分段；服务状态统一 `row` |
| `apps/client/src/pages/mine/subscribe.vue` | 顶部「订阅通道未配置」+ 开关仅落本机 |
| `apps/client/src/pages/products/category.vue` | 分类页骨架统一 |
| `apps/client/src/pages/products/compare.vue` | 对比表骨架统一 |
| `apps/client/src/pages/products/detail.vue` | 大图区重做 + 结构化表格 + 购买按钮禁用 + `HbModeBanner` |
| `apps/client/src/pages/products/search.vue` | 搜索页骨架统一 |
| `apps/client/src/pages/recommend/index.vue` | 主体重写：3 条演示卡 + 就地筛选 + 筛选弹层；预算词剔除 |
| `apps/web/src/components/product/ProductHero.vue` | 新增：详情主视觉区 |
| `apps/web/src/components/product/ProductMatchCard.vue` | 新增：匹配理由卡 |
| `apps/web/src/components/product/ProductRitualReviews.vue` | 新增：使用方法与评价区 |
| `apps/web/src/components/product/ProductSpecPanel.vue` | 新增：规格面板 |
| `apps/web/src/components/profile/ProfileCheckinCard.vue` | 新增：21 天打卡卡 |
| `apps/web/src/components/profile/ProfileMemberCard.vue` | 新增：会员主卡 + 权益数字 |
| `apps/web/src/components/profile/ProfileSheets.vue` | 新增：全部弹层（绑定/券/豆/收藏/提醒/隐私/反馈/关于） |
| `apps/web/src/components/profile/ProfileToolGrid.vue` | 新增：常用工具宫格 |
| `apps/web/src/views/AdvisorView.vue` | 新增「未接入大模型」声明块；状态改「规则回复」 |
| `apps/web/src/views/CheckinView.vue` | 图例合并 + 「本周 n/7 天」 |
| `apps/web/src/views/IngredientsView.vue` | 搜索/筛选时隐藏 spotlight |
| `apps/web/src/views/ProductDetailView.vue` | 1287→644 行，拆出 4 个 product 组件 |
| `apps/web/src/views/ProductsView.vue` | 排序改弹层直接选择 |
| `apps/web/src/views/ProfileView.vue` | 2286→519 行，拆出 4 个 profile 组件 |

---

## 3. 新增文件

**client（3）**
- `apps/client/src/components/HbProductCard.vue`
- `apps/client/src/components/HbChip.vue`
- `apps/client/src/components/HbSearchBar.vue`

**web（8）**
- `apps/web/src/components/product/ProductHero.vue`
- `apps/web/src/components/product/ProductMatchCard.vue`
- `apps/web/src/components/product/ProductSpecPanel.vue`
- `apps/web/src/components/product/ProductRitualReviews.vue`
- `apps/web/src/components/profile/ProfileMemberCard.vue`
- `apps/web/src/components/profile/ProfileCheckinCard.vue`
- `apps/web/src/components/profile/ProfileToolGrid.vue`
- `apps/web/src/components/profile/ProfileSheets.vue`

**文档 / 脚本（2）**
- `docs/ui-upgrade/handover/commerce.md`（本文件）
- `docs/ui-upgrade/screenshots/capture-commerce.mjs`（截图脚本，可用 `CAPTURE_BASE` / `CAPTURE_OUT` 覆盖目标与输出目录）

另：`docs/ui-upgrade/screenshots/commerce/` 下有本次核验的 PNG 产物（`390/`、`320/`、`web-390/` 各 18 张 + `capture-report.json`）。

---

## 4. 删除文件

**无。** `git diff b486f67 ccf8609 --diff-filter=D --name-only -- apps/client/src apps/web/src` 输出为空。

补充说明（与 §8 第 9 条相关）：期间 worktree 内出现过一次**非本会话**的 `87672c1`，把 `apps/web/docs/qa/flows/**` 的基线产物删了；已在 `e4808e7` 原样恢复。这不属于本阶段的功能删改。

---

## 5. Commit SHA

`git log --oneline b486f67..ccf8609` 的真实输出：

```text
ccf8609 docs(shop): 第四阶段交接文档（完成内容/文件/commit/测试/截图/已知问题/依赖）
e4808e7 revert: 恢复被误删的 apps/web/docs/qa 基线产物
1e1318d docs(shop): 第四阶段截图核验（自建脚本 + 320/390/430 + web 390）
87672c1 chore: 移除旧 QA 截图（apps/web/docs/qa 已加入 .gitignore，截图产物不入库）
6dc49ad docs(shop): 第四阶段真实截图核验（client 320/390/430 + web 390）
00167fc fix(shop): 按截图核验修正六处真实缺陷
3338bf6 feat(web): H5 六个视图升级与两个超大文件拆分
c478b58 fix(shop): 顾问页与商品详情补 HbModeBanner 演示标注
6d726b0 feat(mine): 个人中心与 11 个子页、养护 3 页统一骨架
efa8811 feat(shop): 推荐页/商品详情/成分百科/顾问页重写
89ce31c feat(shop): 新增 HbProductCard / HbChip / HbSearchBar 组件
```

其中 `6dc49ad` 与 `87672c1` 是本 worktree 内并发进程产生的提交（`6dc49ad` 的截图与本分支改动不完全对应，`87672c1` 误删了已入库的 QA 基线），后续已分别由 `1e1318d`、`e4808e7` 纠正。

---

## 6. 测试结果

以下为本次交付前**重新完整执行**的真实尾部输出（工作目录 `D:/hairbee-ui-wt/commerce`，Node 20.18.1，Python 3.13）。

### T1 `npm --prefix apps/client run type-check` — **通过**

```text
> @hairbee/client@0.1.0 type-check
> vue-tsc --noEmit

（无后续输出，exit 0）
```

### T2 `npm --prefix apps/client run test` — **通过**

```text
 RUN  v2.1.9 D:/hairbee-ui-wt/commerce/apps/client

 ✓ src/utils/__tests__/format.spec.ts (6 tests) 37ms
 ✓ src/utils/__tests__/routes.spec.ts (2 tests) 38ms

 Test Files  2 passed (2)
      Tests  8 passed (8)
   Duration  1.16s
```

> 覆盖范围仅 `utils/format` 与 `utils/routes` 两个既有单测文件，**没有为本阶段页面/组件新增单测**（见 §8 第 6 条）。

### T3 `npm --prefix apps/client run build:h5:demo` — **通过**

```text
Compiler version: 5.39（vue3）
Compiling...

已开启 uni统计 2.0

欢迎将web站点部署到uniCloud前端网页托管平台，高速、免费、安全、省心，详见：https://uniapp.dcloud.io/uniCloud/hosting
DONE  Build complete.
```

### T4 `npm --prefix apps/client run build:mp-weixin` — **通过**

```text
Compiler version: 5.39（vue3）
Compiling...

已开启 uni统计 2.0

DONE  Build complete.
Run method: open Weixin Mini Program Devtools, import dist\build\mp-weixin run.
```

> 仅验证**构建通过**；微信开发者工具 / 真机渲染未验证（§8 第 7 条）。

### T5 `npm --prefix apps/web run typecheck` — **通过**

```text
> faxiaomi-hairlab@2.0.0 typecheck
> vue-tsc --noEmit

（无后续输出，exit 0）
```

### T6 `npm --prefix apps/web run build` — **通过**

```text
dist/assets/ProductDetailView-CP9prRLp.js   15.01 kB │ gzip:  6.14 kB
dist/assets/ReportView-CgI8lNnN.js          16.95 kB │ gzip:  6.86 kB
dist/assets/index-BW2Wdua2.js               26.43 kB │ gzip: 11.39 kB
dist/assets/ProfileView-Djldr5Fa.js         35.45 kB │ gzip: 12.50 kB
dist/assets/index-Cfj7eHgZ.js              154.11 kB │ gzip: 60.02 kB
✓ built in 8.47s
```

### T7 截图采集（附加，非 §5 矩阵项）

```text
$ node docs/ui-upgrade/screenshots/capture-commerce.mjs   # 目标 127.0.0.1:5303
width page            overflowX bad clip occluded err failed
390   recommend       0         0   0    0        1   0
390   product-detail  0         0   0    0        0   0
390   ingredients     0         0   0    0        0   0
390   advisor         0         0   0    0        0   0
390   mine            0         0   0    0        0   0
390   care-plan       0         0   0    0        0   0
320   recommend       0         0   0    0        0   0
320   product-detail  0         0   0    0        0   0
320   ingredients     0         0   0    0        0   0
320   advisor         0         0   0    0        0   0
320   mine            0         0   0    0        0   0
320   care-plan       0         0   0    0        0   0
```

```text
$ QA_BASE=http://127.0.0.1:5188 node apps/web/scripts/qa-capture.mjs 390 844 products,product-detail,ingredients,advisor,profile,checkin
products        vw=390 sw=390 sh=1625 bad=0 clip=0 err=0
product-detail  vw=390 sw=390 sh=2997 bad=0 clip=0 err=0
ingredients     vw=390 sw=390 sh=2338 bad=0 clip=0 err=0
advisor         vw=390 sw=390 sh=844  bad=0 clip=0 err=0
profile         vw=390 sw=390 sh=1286 bad=0 clip=0 err=0
checkin         vw=390 sw=390 sh=1490 bad=0 clip=0 err=0
```

> 上表 `390/recommend` 的唯一一条 `err` 是 `favicon.ico` 404（静态服务目录没有该文件，`curl /favicon.ico` 实测 404），不是页面缺陷。

### 未执行项

- **未执行** `pytest -q`（`services/api`）：本阶段未改后端。**不标记为通过。**
- **未执行** `T8 apps/web qa:e2e`、`T9 apps/admin build`：`qa:e2e` 未在本次交接中运行；`apps/admin` 本阶段未改。**均不标记为通过。**

---

## 7. 截图

采集环境：`apps/client/dist/build/h5` 静态托管到 `127.0.0.1:5303`（`python -I -m http.server`）；`apps/web/dist` 由 `127.0.0.1:5188` 的 `vite preview` 提供；后端 `127.0.0.1:8010`（`/auth/demo` + `/demo/overview` 均 200）。截图均为 Edge headless、`deviceScaleFactor: 2`、`isMobile/hasTouch`。

目录：`docs/ui-upgrade/screenshots/commerce/`
- `390/`、`320/`：6 页 × 3 张（`-top` / `-full` / `-bottom`）= 18 张
- `web-390/`：6 视图 × 3 张 = 18 张
- `capture-report.json`：12 条 client 记录（溢出 / 越界元素 / 文本裁切 / 底栏遮挡 / console）

### 逐张看图后的 4 项结论

**① 推荐页是否有真实演示商品卡（不再是一句「尚未接入」）—— 有。**

`390/recommend-full.png`、`320/recommend-full.png`、`390/recommend-top.png` 均可见：发质档案摘要卡（头皮偏油倾向 · 发尾偏干）、8 个需求 chip、个性化推荐 / 全部商品分段、排序 chip、以及 **3 张完整商品卡**：

- A「温和控油洗发水（演示商品）」¥89 / 400ml / 每 100ml ¥22.25 / 88 匹配
- B「发尾保湿修护洗发水（演示商品）」¥119 / 500ml / 每 100ml ¥23.80 / 84 匹配
- C「蓬松轻盈洗发水（演示商品）」¥69 / 300ml / 每 100ml ¥23 / 81 匹配

每张卡都有：演示品牌名、匹配度角标、主要功效 / 适合发质 chip、「演示理由：…」、「演示匹配分 · 规则推导」、「查看详情 ›」与「对比」。页面底部还有「商品对比 / 我的收藏」两个入口。**页面上没有任何「尚未接入」的整页空状态。**

**② mine 页优惠券位置的图标是否正常显示（不是空白方块）—— 正常显示。**

`390/mine-full.png`、`320/mine-full.png` 中「会员与权益」分区第一行为「优惠券 · 演示 · 演示券，不可真实核销」，左侧图标是一个**带圆角矩形外框 + 内部折线/卡槽的票券图形**（`wallet` 字形），颜色为品牌粉、底色为浅粉圆角块，与下方「会员中心（皇冠）」「蜜豆明细（奖杯）」「邀请好友（礼盒）」同尺寸同风格。**不是空白方块，也不是缺字形时的方框。** 另外 `320/mine-bottom.png` 显示同一位置的图标在更窄宽度下也未变形。

**③ 顾问页是否有「未接入大模型」的显式文字 —— 有，且客户端的 390/320 与 web 端都有。**

- client `390/advisor-top.png`、`320/advisor-top.png`：自上而下共 **3 处**：
  1. `HbModeBanner`：「演示模式 · 顾问能力尚未接入真实服务」
  2. 独立声明块标题：「当前为演示界面，AI 顾问尚未接入真实服务」，正文「…接入 AI 网关后才会生成回答，现在不会伪造任何回复。」
  3. 输入框上方常驻黄条：「当前为规则/演示界面，**未接入大模型**，发送后只会得到未接入说明」
- client `320/advisor-bottom.png`：滚到底后仍可见该黄条与「接入后可以做什么 · 规划中」分区，以及尾注「以上为接入 AI 网关后的能力范围，不代表当前已可用。」
- web `web-390/advisor-top.png`：「当前为规则回复（演示），**未接入大模型**」声明块 + 顶部「规则回复」状态徽标 + 底部「当前为规则回复（演示），未接入大模型 · 内容不替代医生诊断」。

**④ 320px 下有无内容被固定底栏遮挡 —— 未发现遮挡。**

- 脚本判定：12 条记录 `occluded = 0`、`bad = 0`、`clip = 0`、`overflowX = 0`。判定逻辑会先排除底栏自身文本，再检查滚到底后正文最后一个可见元素是否越过底栏上沿。
- 目视复核（各页 `320/*-bottom.png`）：
  - `320/mine-bottom.png`：末行「HairBee 2.0 · 日常洗护参考，不作为医疗诊断依据」完整可见，底栏上沿之前仍有约 50px 空隙；「退出登录」按钮完整。
  - `320/recommend-bottom.png`：末行「商品对比 / 我的收藏」双按钮完整露出，底栏未压住。
  - `320/care-plan-bottom.png`：该页无 tabbar，末行「查看我的报告」距视口底约 40px，无遮挡。
  - `320/advisor-bottom.png`：固定在底部的输入区与正文之间无重叠，正文最后一行「以上为接入 AI 网关后的能力范围…」完整。
  - `320/product-detail-bottom.png`：底部操作条（收藏 / 加入对比 / 前往购买 + 「演示数据，无真实购买链接」）完整，最后一张同批商品卡未被压住。
- 另：`320/ingredients-top.png` 的分类 chip 行右侧被裁切，实测该容器是 `uni-scroll-view`（`overflow-x: auto`，`scrollWidth 864 / clientWidth 296`），属横向滚动设计，不是溢出缺陷；`overflowX` 实测为 0。

> 说明：上述 PNG 当前**未被 `.gitignore` 忽略**（`git check-ignore` 对 `docs/ui-upgrade/screenshots/commerce/390/*.png` 返回 1，即未命中忽略规则）。任务描述里说 PNG 会被忽略，与实际仓库配置不符；本次按 `git add` 指定路径提交，不会误入库无关文件。

---

## 8. 已知问题

1. **演示商品只有 3 条**：`/demo/overview` 的 `recommendations` 固定 3 条（演示品牌 A/B/C），因此推荐页「全部商品」也只有 3 条；品牌筛选、价格区间筛选的实际可选值都受这 3 条限制（例如「¥80 以下」只命中 C，「¥120 以上」只命中 B）。这不是筛选逻辑缺失，而是数据量不足。
2. **筛选维度受数据限制**：`match_basis` 只有自由文本，没有结构化商品字段。所以「主要功效 / 适合发质」是**按词表从 `match_basis` 启发式分组**的结果，不是商品属性；「预算 50 至 150 元」已剔除，但词表覆盖不全时仍可能归错。接入真实商品字段后应替换。
3. **无销量、无评价、无销量排序**：演示数据没有这些字段，因此筛选弹层明确不提供销量排序；商品卡也不展示评分与评价数。
4. **成分对比只并列不加权**：不输出「哪个更好」，因为缺少配方浓度与个人头皮数据。这是刻意设计，非未完成。
5. **成分「相关商品联动」是文字命中**：演示商品无真实成分表，只在 `applicable` 与商品 `match_basis` 之间做关键词关联；卡片内已注明不能据此判断商品真实含该成分。
6. **本阶段页面/组件没有单测**：`npm run test` 只跑了既有的 `format.spec.ts` / `routes.spec.ts`（8 条）。页面级逻辑（筛选、排序、分组、对比选择）没有自动化覆盖，只靠截图与人工点检。
7. **小程序端只验证了构建**：`build:mp-weixin` exit 0，但**未在微信开发者工具或真机验证渲染**，安全区、胶囊避让、`uni-icons` 字形在小程序端的表现均未确认。
8. **`favicon.ico` 缺失**：`apps/client/dist/build/h5/favicon.ico` 不存在，H5 每次加载都会产生一条 404 console 记录（`390/recommend` 唯一那条 err 即此）。属静态资源缺省，不影响功能，但会让「err=0」的判定无法达成。
9. **worktree 内并发进程干扰**：本次交付期间同一 worktree 有其他进程持续提交（`6dc49ad`、`87672c1`）并反复删除/覆盖 `docs/ui-upgrade/screenshots/` 与临时目录，导致我早期的截图被覆盖过一次。最终交付的截图是**用本会话脚本对 `ccf8609` 的构建产物实拍**得到，`capture-report.json` 与之同批。
10. **本地核验依赖临时配置**：`services/api/.env` 的 `CORS_ORIGINS` 需包含 `127.0.0.1:5303` / `5188` 才能让浏览器端调通 `/auth/demo` 与 `/demo/overview`。该文件被 `.gitignore` 忽略，未入库；他人复现需自行补充。（验证过程中我另起过 `8011` 的临时 API 实例、用 `CORS_ORIGINS` 环境变量覆盖，未改任何入库文件。）

---

## 9. 依赖其他分支的事项

| 依赖项 | 说明 | 当前状态 / 风险 |
|---|---|---|
| **Agent A：`HbButton` 契约变更**（`primary` 由渐变改纯色 `#EF627D`） | 我**没有修改** `HbButton.vue`，页面按现有实现使用，也未覆写 `.hb-btn` 样式 | 合并 A 后我的页面无需改动；但按钮视觉会整体变化，**需合并后目视复核一次** |
| **Agent A：`HbCard` 新增 `title / subtitle / actionText`** | 我多数页面仍是「`HbCard` + 自绘标题行」 | 不阻塞；A 交付后可逐步替换，属可选优化 |
| **Agent A：`HbTag` 的 `size / plain`** | 我只用默认 `HbTag`，小字场景靠容器字号控制 | 无阻塞 |
| **Agent A：`HbEmpty` 的 `compact / actionText`** | 我在推荐页、商品详情页用了这两个属性 | 已按当前实现验证通过；若 A 调整签名需同步 |
| **Agent B：`HbScoreRing` / `HbTrendLine`** | 商品详情与个人中心**均未使用**环形评分/趋势图（避免与报告页图表重复） | 无依赖、无冲突 |
| **B 的图表令牌**（如 `--hb-chart-*`） | 我未引用任何图表专用令牌 | 无冲突 |
| **A 的 `global.css` 类** | 只使用既有 `.btn / .chip / .card / .eyebrow / .page / .display` | 无新增全局类，无冲突 |
| **后端真实商品 / 推荐 / 账户接口** | 任务 2–7 的真实数据能力都依赖后端后续阶段；本阶段只有演示快照 | 后续阶段；当前所有相关区块均已标注演示 |
| **AI 网关** | 顾问页只做「不伪造回答」的界面，接入后需替换 `send()` 内部实现并移除两处声明 | 后续阶段 |
| **支付 / 会员 / 积分 / 优惠券 / 邀请** | 入口保留但带徽标，开通按钮禁用 | 后续阶段；不得视为已实现 |

---

## 附：红线自查

- 只改 `FILE_OWNERSHIP.md` §3.3 列出的文件 + 自建组件目录（`components/product/`、`components/profile/`）。
- 未触碰 `pages/home/`、`pages/detect/`、`pages/report/`、`packages/`；未改 A 的 9 个既有 `Hb*`；未改 B 的 `HbBarChart`。
- 未改 `package.json` 依赖、未改后端、未改 `types/index.ts`。
- 我负责的页面/组件 `<style>` 块内**硬编码 hex = 0**；`grep` 命中的 hex 全部在 `uni-icons color=` / `uni.showModal confirmColor` 属性上（框架要求传色值）。
- 未编造商品 / 价格 / 成分 / 购买链接 / 评价；所有数值均标注「演示数据」或「规则推导」。
- T1–T6 全部实跑并粘贴真实尾部输出；未执行的 pytest / admin build / e2e 已在 §6 明确标注「未执行」。
- 54 张截图逐张检视后才写下 §7 的 4 项结论；并据此定位并修掉了 §1.9 的 6 处缺陷。
