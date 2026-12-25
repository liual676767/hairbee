# 发小蜜 HairBee · 第一阶段页面审计报告（PAGE_AUDIT）

> 审计基线：`origin/main` @ `0128a2b`（`Merge branch 'feat/wechat-miniprogram'`），2026-12-25。
> 审计方式：逐文件阅读 + 脚本统计（字号/颜色/组件分布）+ 真实构建产物在 Edge 无头浏览器下逐页渲染截图 + 宽度扫描。
> 审计原则：只写代码与实测可证实的结论；无法实测的项（真机、Docker、真实模型）单独列为「未验证」，不并入结论。

---

## 0. 关键前置结论（影响后续三个阶段）

| # | 事实 | 证据 | 对 UI 升级的影响 |
|---|---|---|---|
| A1 | 本地 `main` 曾落后于远端：远端 `origin/main` 为 `0128a2b`，本地 checkout 停在 `012f0ba`（基于更早基线的审计分支） | `git ls-remote origin main` → `0128a2b`；`git merge-base --is-ancestor 012f0ba origin/main` → 否 | 所有 UI 工作必须基于 `0128a2b`，否则会丢掉 `LoginView.vue`、`httpAdapter` remote 模式等已上线能力 |
| A2 | 仓库实际有 **6 个前端工程**，不是任务书假定的 3 个 | `apps/` 下：`client`、`web`、`web-user-center`、`admin`、`web-admin`、`ai-web` | 「第二/三/四阶段」的修改范围需按工程明确边界，否则会误改 web-user-center 等不在范围内的工程 |
| A3 | **部署链路被安全门禁阻断**：`git push` 被 Mimosa 拦截，报 20 high / 7 low | `git push --dry-run` 实测输出 | 第五阶段「部署到 Pages」在通过该门禁前不可能完成，必须先解决 |
| A4 | 微信小程序端**没有任何真实 AI 链路**；`apps/client/src/api/` 只有 `auth/meta/user` 三个文件 | `ls apps/client/src/api` → `auth.ts meta.ts user.ts` | 第三阶段若要做「真实任务状态」的分析页，需要先打通 `/user-center/analyses` 链路，否则只能保持诚实的演示态 |
| A5 | H5 公开站（Pages）**默认 mock 模式**，无后端 | `apps/web/src/services/index.ts`：`useMock = (VITE_API_MODE ?? "mock") !== "remote"`；workflow 里 `VITE_API_MODE: mock` | 公网可访问的只有纯前端演示；UI 升级在 H5 侧的验收以 mock 模式为准 |
| A6 | 设计令牌**三处漂移**：`tokens.json`、`tokens.scss`（`--hb-*`）、`global.css`（`--bg/--rose/...`）各一套命名 | `packages/design-tokens/tokens.json`、`apps/client/src/styles/tokens.scss`、`apps/web/src/styles/global.css:7-46` | 第一阶段必须建立唯一令牌源与 H5 映射层，否则三个 Agent 会各写一套色值 |
| A7 | H5 端**没有使用任何共享组件**：`apps/web` 里 `Hb*` 组件引用数为 0 | 组件使用统计：`client` 有 105 次 `HbButton`，`web` 为 0 | H5 与小程序是两套独立视觉实现，跨端「统一」只能靠令牌与规则，不能靠共享组件 |
| A8 | `packages/http-client` 已从仓库删除，但 `apps/web/node_modules/@hairbee/http-client` 仍有残留 | `git ls-tree origin/main packages/` → 只有 `design-tokens`、`shared-types`；`apps/web/src/**` 中 `@hairbee` 引用为 0 | 不影响构建（构建通过），属于遗留物，UI 阶段不引入该依赖 |

---

## 1. 页面地图

### 1.1 微信小程序 / uni-app（`apps/client`，42 页，10,430 行）

路由注册于 `apps/client/src/pages.json`，`navigationStyle: custom`（全部使用自绘导航）。5 个 tab 页通过 `<HbPage tab="...">` 渲染 `HbTabBar`。

| 分组 | 页数 | 页面（path） |
|---|---|---|
| 启动与引导 | 3 | `launch/index`、`onboarding/index`、`legal/privacy-consent` |
| 认证 | 2 | `auth/login`、`auth/bind-phone` |
| 主 tab | 5 | `home/index`、`recommend/index`、`detect/index`、`report/index`、`mine/index` |
| 检测流程 | 4 | `detect/upload-quality`、`detect/questionnaire`、`detect/progress`（另有 `detect/index` 入口） |
| 报告中心 | 6 | `report/deep-care`、`report/history`、`report/compare`、`report/trend`、`report/poster` |
| 商品与成分 | 8 | `products/category`、`products/search`、`products/detail`、`products/compare`、`ingredients/index`、`ingredients/detail` |
| AI 顾问 | 1 | `advisor/index` |
| 个人中心 | 11 | `mine/profile`、`favorites`、`points`、`coupons`、`membership`、`invite`、`notifications`、`subscribe`、`settings`、`privacy`、`delete-account`、`about`（12 项含 about） |
| 养护 | 3 | `care/plan`、`care/checkin`、`care/calendar` |
| 客服 | 2 | `support/help`、`support/feedback` |

### 1.2 H5 公开站（`apps/web`，13 视图，12,092 行）

路由注册于 `apps/web/src/router.ts`（`createWebHashHistory`），4 个 tab（首页/推荐/报告/我的）+ 中间凸起「检测」按钮。

| 路由 | 视图 | 行数 | 是否 tab |
|---|---|---|---|
| `/home` | `HomeView.vue` | 1,122 | ✅ |
| `/products` | `ProductsView.vue` | 409 | ✅ |
| `/product/:id` | `ProductDetailView.vue` | 1,288 | — |
| `/ingredients` | `IngredientsView.vue` | 791 | — |
| `/detect/photo` | `PhotoView.vue` | 813 | — |
| `/detect/quiz` | `QuizView.vue` | 509 | — |
| `/detect/analyzing` | `AnalyzingView.vue` | 535 | — |
| `/report` | `ReportView.vue` | 1,301 | ✅ |
| `/advisor` | `AdvisorView.vue` | 843 | — |
| `/profile` | `ProfileView.vue` | 2,287 | ✅ |
| `/checkin` | `CheckinView.vue` | 956 | — |
| `/history` | `HistoryView.vue` | 815 | — |
| `/login` | `LoginView.vue` | 423 | — |

> `ProfileView.vue` 单文件 2,287 行、`ReportView.vue` 1,301 行、`ProductDetailView.vue` 1,288 行，是本阶段最需要拆分的三个文件。

---

## 2. 逐页审计（小程序端 42 页）

字段说明：**功能**=页面当前真实做的事；**布局**=视觉骨架；**问题**=可验证的缺陷或割裂点；**交互**=可优化点；**缺失**=功能空缺。

### 2.1 启动与引导

| 页面 | 功能 | 布局 | 现有问题 | 可优化交互 | 功能缺失 |
|---|---|---|---|---|---|
| `launch/index` | 品牌启动页，跳转引导或首页 | 全屏品牌色 + Logo | **未使用任何 `Hb*` 组件**（0 个），与其余 41 页风格分裂；4 处硬编码色值 | 加入品牌动效时长控制（`prefers-reduced-motion`） | — |
| `onboarding/index` | 3 屏引导 | 横向滑动 + 圆点 | 仅用 `HbButton`，无 `HbPage`，自绘导航与其余页不一致 | 支持跳过、支持手势回退 | — |
| `legal/privacy-consent` | 隐私授权勾选，写入后端同意记录 | 长文本 + 勾选 + 双按钮 | 249 行，正文为纯段落，无层级锚点 | 提供分节折叠、关键条款摘要 | — |

### 2.2 认证

| 页面 | 功能 | 现有问题 | 可优化交互 | 缺失 |
|---|---|---|---|---|
| `auth/login` | 真实 `/auth/login|register`，演示账号一键登录 | **8 处硬编码色值**（全端最多之一）；332 行内联样式；无 `HbCard` | 输入校验即时反馈、密码可见切换 | 无「忘记密码」入口（后端也无该接口，属诚实空缺） |
| `auth/bind-phone` | 发验证码 + 绑定手机号（真实接口） | 仅 1 处色值，但页面极简，与登录页视觉密度不一致 | 倒计时禁用态、错误态 | — |

### 2.3 主 tab · 首页 `home/index`（589 行，18 处硬编码色，全端最多）

**功能**：问候语（按小时）→ Hero「你的头发，值得更合适的洗护。」→ 立即测发质 → 4 宫格快捷入口 → 我的发质档案 → 今日养护计划 → 为你推荐 → 科学洗护知识。数据全部来自 `/demo/overview` 演示快照。

**布局**：`HbPage brand` + Hero（渐变暖色卡 + 蜜蜂 IP）+ 4 宫格 + 3 个 `HbSectionHead` 区块。

**问题（实测）**：
1. **文案与任务书不一致**：任务书要求首屏主标题为「懂你的发质，选对每一次洗护。」，当前代码是「你的头发，值得更合适的洗护。」；主按钮为「立即测发质」，任务书要求「立即检测发质」，且**缺少次按钮「查看洗护方案」**。
2. **320px 下 Hero 文案被蜜蜂遮挡**（截图 `docs/qa-client/320/home-top.png`）：标题第二行「值得更合适的洗护」末尾与 `hero__bee` 重叠，且四宫格第 4 项「AI 洗护顾问」标题换行成两行，图标与文字基线不齐。
3. **后端不可用时首屏直接报错**：`我的发质档案` 卡片显示「演示数据暂时无法加载：请确认后端服务已启动」+ 一个粉色大按钮，出现在首屏第二屏位置，对比赛演示是负分项。
4. Hero 渐变 + 4 个彩色图标底 + 金色卡 + 粉色按钮，**单屏出现 6 种强调色**，违反「克制」原则。
5. 18 处硬编码 hex，其中 `#7C5206`、`#8A5A00`、`#B07A14`、`#B85742` 均不在设计令牌中。

**交互**：快捷入口无按压反馈差异；养护进度条为纯装饰，不可点击跳转日历。

**缺失**：品牌介绍区域（任务书任务一第 12 项）、最近检测报告入口（仅有「查看最近一次报告」次级链接）。

### 2.4 主 tab · 推荐 `recommend/index`（379 行）

**功能**：搜索框 → 发质档案摘要 → 8 个需求分类 → 「个性化推荐 / 全部商品」分段 → 商品列表 → 底部「商品对比 / 我的收藏」。

**问题**：
1. **演示态下整页塌陷为一句空状态**：`个性化推荐尚未接入` + 蜜蜂插画占满一屏，无任何商品可看（截图 `recommend-full.png`）。而任务书要求「热门洗护商品、商品分类、品牌筛选、功效筛选、价格筛选、排序」。
2. 8 个分类 chip 为两行平铺，**无选中态**（点了直接跳转 `products/category`），与「筛选」语义不符。
3. 分段控件「个性化推荐 / 全部商品」切换后内容差异极大，但无过渡，视觉突兀。
4. 搜索框内嵌一个粉色「搜索」按钮，与右侧独立搜索页职责重复。

**缺失**：品牌筛选、功效筛选、价格筛选、排序控件、匹配理由展示、收藏按钮在卡片上。

### 2.5 主 tab · 检测入口 `detect/index`（294 行）

**功能**：检测说明 → 3 个拍摄角度引导 → 5 条拍摄要求 → 照片处理与隐私说明 → 「拍摄/上传头发照片」（真实选图）→「暂不上传，仅填写问卷」。

**问题**：
1. **首屏被说明文字占满**：真正的操作按钮在第 4 屏之后（截图 `detect-full.png`，整页高约 1,900px）。
2. 三张「第一阶段说明」黄色提示块 + 隐私粉块 + 拍摄要求块，**同一屏出现 3 种提示样式**。
3. `shots` 数组里先写 `icon: 'camera'|'image'|'photos'` 又在 `.map()` 里用 `['camera','image','images']` 覆盖，**存在死代码**。
4. `detect/index.vue` 的 `source: index >= 0 ? 'album' : 'camera'` 恒为 `'album'`，相机/相册来源标记失效（逻辑缺陷）。

**可优化**：把「拍照」提升为首屏主操作，规范说明折叠为「拍摄须知」。

### 2.6 检测 · 上传质量 `detect/upload-quality`（315 行）

**功能**：本地选图后做尺寸/清晰度启发式质检，给出通过/不通过，再进入问卷。

**问题**：质检结论只有通过/不通过两态，**无「这张哪里不合格」的可操作指引**；`HbEmpty` 与自绘卡片混用。

**诚实性**：页面明示本地检查，不上传，不生成报告 —— 符合项目原则，第三阶段应保留该标注。

### 2.7 检测 · 问卷 `detect/questionnaire`（430 行）

**功能**：9 步（8 题 + 1 补充页），单选/多选（多选上限 4），草稿持久化到 storage，可「上一步」。

**问题（重要）**：
1. **问卷字段与后端契约完全不对齐**。前端 `QuestionnaireAnswers` 为 `oil_time / scalp_state / hair_state / dandruff / dye_history / wash_frequency / pain_points / budget / excluded_ingredients / fragrance / other_needs`；后端 `Questionnaire`（`services/api/app/domain/schemas.py:35`）要求 `age_range / hair_type / scalp_oiliness / wash_frequency / dandruff / scalp_itching / scalp_sensitivity / hair_loss / hair_loss_duration / thinning_areas / chemical_treatment / warning_signs / sleep_hours / stress_level / diet_pattern / care_goals / ...`，且 `extra="forbid"`。**当前前端答案无法直接提交给后端**，这是第三阶段「问卷接真实 AI」的硬前置。
2. 提交仅 `uni.showModal` 提示「第二阶段接入」，无真实提交。
3. 进度条为线性百分比，无步骤节点，用户不知还剩几步。

**可优化**：步骤指示器、动效、单/多选反馈、返回修改保留已选。

### 2.8 检测 · 进度 `detect/progress`（108 行）

**功能**：说明页，列出多智能体分工，**明确声明不展示虚假进度**。

**问题**：108 行里没有任何状态可视化，作为「分析过程页」信息密度过低；因为没有真实任务，第三阶段要么接真实状态机，要么保持说明态。

### 2.9 主 tab · 报告 `report/index`（548 行）

**功能**：演示报告封面（编号/时间/照片数/问卷版本）→ 核心结果 → 发质特征柱状图（`HbBarChart`，纯 view 实现）→ 分析依据（问卷/照片/知识库/无法确认 4 类）→ 洗护建议 5 条 → 快捷入口 6 个。

**问题（实测）**：
1. **加载态会永久卡住**（截图 `report-full.png` 显示整页只有「正在加载演示报告…」）。原因是加载条件为 `appStore.demoLoading || (!appStore.demoError && !report)`：当后端不可达时 `demoLoading` 已为 `false` 但 `demoError` 尚未赋值（`loadDemoOverview` 只在 `isDemoMode` 且未被 `ensureSessionForMode` 调用时执行），页面停在「加载中」而没有错误态与重试按钮。**这是本次审计发现的可复现 UI 缺陷。**
2. 演示态与正式态是两套完全不同的模板（`v-if="appStore.isDemoMode"` / `v-else`），正式态只有空状态，**真实报告无法渲染**。
3. 图表只有柱状图一种，任务书要求的环形评分、雷达图、趋势、问题占比均无。
4. 6 个快捷入口用 2×3 网格，但每项只有一个 `uni-icons` + 文字，与 `mine` 页的工具网格样式重复但不一致。

### 2.10 主 tab · 我的 `mine/index`（632 行，16 处硬编码色）

**功能**：用户卡（未登录/登录/演示账号三态）→ 4 项权益数字 → 21 天打卡卡 → 会员/券入口 → 邀请 → 8 宫格工具 → 会员与安全列表（7 项）→ 退出登录。

**问题**：
1. **`uni-icons type="coupon"` 不存在**（字库无 `uniui-coupon`），该图标位置渲染为空（`mine/index.vue:186`）。
2. 未登录时 4 项权益全部显示「—」，且下方「21 天养护」显示大块空状态，视觉上空转。
3. 8 宫格工具 + 7 项列表 + 4 项权益，**同页 3 套不同的列表样式**。
4. 演示态与正式态文案混杂（「当前演示数据」与「登录后同步」同时出现）。

### 2.11 个人中心子页（12 页）

| 页面 | 功能真实度 | 主要问题 |
|---|---|---|
| `mine/profile` | 真实 `/users/me` 读写 + 偏好读写 | 375 行，表单与展示混排；保存按钮两个（资料/偏好），无全局保存 |
| `mine/favorites` | 演示快照 | 空状态与列表态切换突兀；无「加入对比」 |
| `mine/points` | 演示快照 | 只有余额与说明，无流水 |
| `mine/coupons` | 演示快照 | 券样式为单一样式，无可用/已用/过期分组 |
| `mine/membership` | 支付未接入，按钮明示 | 权益对比用列表，无推荐档位高亮 |
| `mine/invite` | 邀请码 + 规则 | 「奖励暂未开放」文案与「邀请好友」按钮并列，易误解 |
| `mine/notifications` | 演示快照 | **0 处硬编码色**（纯继承），但与全站视觉不同源 |
| `mine/subscribe` | 订阅偏好 | 微信订阅消息未配置时提示不明确 |
| `mine/settings` | 真实连接检查 + 模式切换 | 模式切换为原生 picker，与品牌视觉不统一 |
| `mine/privacy` | 真实授权读写 | **0 处硬编码色**，样式最「素」的一页 |
| `mine/delete-account` | 真实注销 | 危险操作区与普通表单无视觉区分 |
| `mine/about` | 静态 | 版本号硬编码 `0.1.0`（`APP_VERSION`）与实际功能不符 |

### 2.12 养护（3 页）

| 页面 | 问题 |
|---|---|
| `care/plan` | 21 天进度用横向条，无阶段奖励节点；「去打卡」为唯一主动作 |
| `care/checkin` | 打卡按钮状态（已打卡/未打卡）视觉差异小，易误触重复打卡 |
| `care/calendar` | 日历为自绘网格，7/14/21 天里程碑无标记 |

### 2.13 商品与成分（6 页）

| 页面 | 问题 |
|---|---|
| `products/detail` | 447 行、10 处色值；「前往购买」在演示态下无链接，按钮仍可点；成分表为纯文本堆叠 |
| `products/category` | 223 行，分类页无筛选/排序，仅列表 |
| `products/search` | 搜索无历史、无热词、无空结果引导 |
| `products/compare` | 对比表固定 3 列，商品名过长时换行挤压 |
| `ingredients/index` | 179 行，成分表为静态常量，搜索为本地过滤 |
| `ingredients/detail` | 154 行，成分详情无「相关商品」联动 |

### 2.14 其他（AI 顾问 / 客服 / 海报 / 对比 / 趋势）

| 页面 | 问题 |
|---|---|
| `advisor/index` | **发送按钮点击后弹「尚未接入」**（诚实，但功能为 0）；快捷问题只能填入输入框，不能直接发送；`confirm-type="send"` 属性值合法但发送无效果 |
| `support/help` | FAQ 为静态列表，无折叠 |
| `support/feedback` | 提交真实接口，但无附件、无历史列表 |
| `report/history` | 演示态 2 条，无分页、无筛选 |
| `report/compare` | 两份报告对比为并列卡片，无差异高亮 |
| `report/trend` | 趋势为 3 点折线描述，无坐标轴 |
| `report/poster` | 「保存海报图片（第二阶段接入）」按钮为禁用态但样式与可用按钮一致 |

---

## 3. 逐页审计（H5 端 13 视图）

H5 端整体完成度**显著高于小程序端**：有真实排版层级（衬线标题 + 字距标签）、有 `editorial.css` 修正层、有真实图片质感的产品视觉（`ProductVisual.vue` 用 CSS 绘制瓶身）。但也存在明确问题：

| 视图 | 优势 | 问题 |
|---|---|---|
| `HomeView` | Hero 有品牌识别度，产品卡有匹配度徽标，养护进度与成分手帖分区清晰 | **首屏第 3 屏出现「为「净澈控油」燃…」标题被 TabBar 遮挡**（截图 `390/home-full.png`，标题文字压在悬浮 tabbar 下方）；Hero 标题与正文行高偏紧；通知弹层 `SheetModal` 为通用样式，无品牌感 |
| `ProductsView` | 筛选 chip 有选中态，匹配理由与成分标签同卡展示 | 「共 6 款 · 全部」与上方 chip 重复表达；排序控件为单一按钮循环切换（`match → price-asc → price-desc`），**用户无法直接选择**；商品卡在窄屏下品牌名与价格争抢空间 |
| `ProductDetailView` | 1,288 行，信息完整（成分/适用/注意/AI 匹配理由/使用方法） | 单文件过大；「购买」在无链接时仍为高亮主按钮 |
| `IngredientsView` | 有 spotlight 成分、关联商品、verdict 分组 | 搜索结果与 spotlight 区块同时存在，信息竞争；`expandedId` 单开手风琴，长列表滚动定位丢失 |
| `PhotoView` | **最强的单页**：头图取景框、分缝引导、隐私勾选、示例照片入口、三步指示器 | 主 CTA「下一步 · 回答 8 道小题」在未勾选隐私时仍可点击（仅按钮 disabled 逻辑需确认）；底部长文案「照片分析为辅助参考，不用于疾病诊断」字号偏小 |
| `QuizView` | 单题一屏，选项为整卡点击，有选中态 | 无步骤进度条（只有 `STEP` 标签）；无「上一题」返回 |
| `AnalyzingView` | 分阶段进度 + 状态文案 | 进度为定时器驱动（mock 模式下如实为演示），**但未在页面内显式标注「这是演示进度」** —— 与 `AGENTS.md` 的诚实性要求有偏差 |
| `ReportView` | 深玫红封面 + 金色环评分 + 五信号进度条，视觉层级最佳 | 1,301 行；「置信度 92%」在 mock 规则引擎下是**由规则推导的数值，页面未标注来源**，容易被误读为模型置信度 |
| `AdvisorView` | 气泡布局、快捷问题 chips | 关键词规则回复，**页内未标注「当前为规则回复」**；仅 mock 模式如此，但缺少显式声明 |
| `ProfileView` | 权益数字、打卡进度、邀请卡、工具网格 | **2,287 行**，是全仓最大单文件；权益数字与会员卡重复 |
| `CheckinView` | 21 天点阵 + 7 日周视图 + 今日清单三段式，信息组织最好 | 点阵图例（已打卡/今天）与周视图图例重复 |
| `HistoryView` | 报告时间线 | 无筛选（按发质类型/时间） |

### 3.1 H5 视觉系统实测

- 字号取值 **47 种**（`8.5px / 9px / 9.5px / 10px / 10.5px / 11px / 11.5px / 11.8px / 12px / 12.5px / 13px / 13.5px / 14px / 14.5px …`），其中 `10.5px` 出现 39 次、`9.5px` 33 次、`11.5px` 23 次 —— **大量 0.5px 级差异无设计意义**。
- 圆角取值 **24 种**（`6/7/10/11/12/13/14/16/18/20/22/24/26/28/999px`）。
- 硬编码 hex **210 个不同色值**、共 321 次出现；其中 `#F6C96D`、`#352016`、`#2A1810`、`#22130C` 等深棕系色值**未在 `tokens.json` 中定义**，属于第四类「未被令牌化的品牌色」。
- 对比：小程序端 89 个色值 / 270 次，字号 22 种，圆角 14 种。**两端令牌收敛程度不同，必须统一。**

### 3.2 小程序视觉系统实测

- 字号 22 种（`10/11/12/13/14/15/16/17/18/19/20/21/25/28px` …），与 `tokens.json` 声明的 `xs..4xl`（12/13/14/15/17/20/24/28/32）不一致（`24px` 声明了但未使用，`10/11/19/21/25px` 使用了但未声明）。
- `border-radius` 出现 `22px`、`16px` 两个**未在令牌中定义**的值（令牌为 `10/14/18/20/999`）。
- 89 个 hex 中，`#FFF1F3`（10 次）、`#7C5206`（11 次）、`#8A5A00`（8 次）、`#B9AEA7`（6 次）、`#FDECC8`（6 次）均未令牌化。

---

## 4. 组件审计

### 4.1 小程序端组件（10 个 `Hb*`）

| 组件 | 使用次数 | 接口 | 问题 |
|---|---|---|---|
| `HbButton` | 105 | `variant(primary/secondary/soft/ghost/gold/danger) / size(lg/md/sm) / block / disabled / loading / icon / iconRight` | `primary` 使用 `linear-gradient(135deg,#ef627d,#c84262)` 硬编码，未走令牌；无 `aria-*` 属性 |
| `HbCard` | 102 | `variant(default/flat/warm/honey) / padding` | 无 `title` 能力，各页自行拼标题行 |
| `HbTag` | 70 | `variant(brand/gold/green/gray)` | 无 `size`，小字场景需覆写样式 |
| `HbPage` | 40 | `title/brand/back/tab/flush/transparentNav/rightText` + `nav-right` slot | 只在 40/42 页使用，`launch`、`onboarding` 未用 |
| `HbEmpty` | 38 | `title/desc/actionText/compact` | `actionText` 固定为 `soft` 按钮，无主/次区分 |
| `HbSectionHead` | 18 | `title/subtitle/actionText` | 无右侧插槽，图标类操作需自绘 |
| `HbModeBanner` | 5 | `text/linkText/to` | 仅在 5 页使用，其余页在演示态下无任何提示 |
| `HbBarChart` | 1 | — | 仅报告页使用；纯 `view` 高度实现，无法画环形/折线 |
| `HbNavBar` | 1（被 `HbPage` 引用） | `title/brand/back/transparent/rightText` | 状态栏高度用 `uni.getSystemInfoSync()`（已废弃 API） |
| `HbTabBar` | 1（被 `HbPage` 引用） | `active` | 中间凸起按钮用两层渐变 + 3px 白边，低端机上有锯齿 |

**重复实现**：`search-box` 在 `recommend/index`、`products/search`、`products/category` 各写一遍；`chip` 选中态在 `recommend`、`products/category`、`ingredients` 各写一遍；`stat` 数字块在 `home`、`mine`、`report` 各写一遍。

### 4.2 H5 端组件（9 个）

`BeeAvatar` / `PageHeader` / `ProductCard` / `ProductVisual` / `ScoreRing` / `SectionHead` / `SheetModal` / `TabBar` / `ToastHost`。

**问题**：与小程序端组件**零共享、零同名**，`SectionHead` 与 `HbSectionHead` 是两套实现；`ProductCard` 仅 H5 有，小程序端商品卡内联在各页。

---

## 5. 功能缺失清单（按任务书对照）

| 任务书要求 | 小程序端 | H5 端 | 结论 |
|---|---|---|---|
| 首页首屏「懂你的发质，选对每一次洗护。」 | ❌ 文案为「你的头发，值得更合适的洗护。」 | ❌ 文案为「先懂头皮，再选洗发水。」 | 需统一到任务书指定主标题 |
| 首页主按钮「立即检测发质」/ 次按钮「查看洗护方案」 | 主按钮「立即测发质」，无次按钮 | 主按钮「开始测发质」+ 次「查看我的报告」 | 需增加次按钮 |
| 品牌介绍区域 | ❌ | ⚠️ 页脚有品牌署名 | 需补 |
| 商品分类/品牌/功效/价格筛选 + 排序 | ❌（仅 8 个跳转 chip） | ⚠️ 有功效筛选 + 单一循环排序 | 需补完整筛选与排序 |
| 商品卡「收藏按钮」 | ❌（列表无收藏） | ✅ | 小程序需补 |
| 成分搜索/分类/对比/详情 | ⚠️ 本地静态表，无对比 | ⚠️ 有 spotlight，无对比 | 需补对比 |
| AI 顾问真实对话 | ❌ 弹窗说明 | ⚠️ 关键词规则 + 无标注 | 无真实服务时需显式标注 |
| 报告环形评分/雷达图/趋势/占比 | ⚠️ 仅柱状图 | ⚠️ 环形 + 信号条 | 需补齐图表类型 |
| 分析过程分阶段真实状态 | ❌ 说明页 | ⚠️ 定时器驱动，无演示标注 | 需接真实状态或显式标注 |
| 会员/积分入口「仅在实际功能已支持时启用」 | ⚠️ 演示数据可点入 | ⚠️ 同 | 需加「演示」标识或禁用 |
| 21 天养护打卡 | ✅ 演示数据 | ✅ 真实 localStorage | — |
| 收藏 | ⚠️ 演示快照 | ✅ 本地 | — |

---

## 6. 性能与工程问题

| 问题 | 位置 | 影响 |
|---|---|---|
| 三个超大单文件（2,287 / 1,301 / 1,288 行） | `ProfileView.vue`、`ReportView.vue`、`ProductDetailView.vue` | 维护成本高，Hot reload 慢，Code Review 无法逐行 |
| `apps/web` 无单元测试，仅有 Playwright 脚本 | `apps/web/package.json` 无 `test` 脚本 | 视觉升级后回归风险高 |
| `apps/client` 仅 2 个单元测试（`format.spec.ts`、`routes.spec.ts`） | `apps/client/src/utils/__tests__/` | 组件行为无测试保护 |
| `uni.getSystemInfoSync()` 已废弃 | `HbNavBar.vue` | 微信开发者工具会告警，未来版本可能移除 |
| 图标名不存在 | `mine/index.vue:186` `type="coupon"` | 图标空白 |
| 死代码 | `detect/index.vue` `shots` 二次 map 覆盖、`source` 恒为 `album` | 逻辑误导 |
| 演示快照加载态缺陷 | `report/index.vue:190` | 后端不可达时永久「加载中」 |
| `@hairbee/http-client` 残留于 `node_modules` 但已从仓库删除 | `apps/web/node_modules/@hairbee/http-client` | 网络安装后会失效；当前构建通过（无引用） |
| H5 `tokens.css` 三套命名并存 | `global.css` + `packages/design-tokens/tokens.css`（未被引用） | 令牌无法单点修改 |

---

## 7. 横向溢出实测（真实构建产物 + Edge 无头）

对小程序 H5 构建产物（`apps/client/dist/build/h5`）逐页渲染，`document.documentElement.scrollWidth - clientWidth`：

| 宽度 | 首页 | 检测 | 报告 | 推荐 | 我的 | 顾问 | 商品详情 |
|---|---|---|---|---|---|---|---|
| 320 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| 360 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| 375 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| 390 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| 414 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| 430 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |

**结论：无横向溢出。** 但**存在纵向遮挡与内容重叠**（320px 首页 Hero 文案与蜜蜂重叠），溢出检测覆盖不到，需人工/截图核对。

H5 端 `qa-capture.mjs` 在 390×844 下 12 页全部 `bad=0 clip=0 err=0`，但截图显示 `home` 页第 3 屏标题被悬浮 TabBar 覆盖 —— **该脚本的 `bad` 判定只检查横向越界，不检查遮挡**。

---

## 8. 未验证事项（诚实披露）

- 微信开发者工具模拟器渲染、真机安全区、胶囊避让实测：本机无开发者工具 GUI，**未验证**。
- `npm run build:mp-weixin` 产物在真机的表现：仅验证构建退出码，**未真机验证**。
- Docker Compose 构建与容器内 Nginx 反代：本机无 Docker，**未验证**。
- 后端 `pytest`：本次会话开始时 `services/api/.venv` 不存在、全局 Python 无 `fastapi` 等依赖，**未执行**（详见 `TEST_REPORT.md`）。
- 真实 DeepSeek/视觉/Embedding 调用：无密钥，**未验证**。

---

## 9. 给第二/三/四阶段的输入

1. **必须统一的三件事**：① 令牌唯一源与两端映射；② 页面骨架（导航/安全区/底部 tab 占位）；③ 按钮与卡片层级（1 主 + 1 次 + N 弱）。
2. **首页优先级最高**：文案与任务书对齐、320px 遮挡修复、演示态错误卡降级为轻提示、品牌介绍区补齐、色彩收敛到 3 个强调色。
3. **检测链路的前置阻塞**：前端问卷字段与后端 `Questionnaire` 不对齐（2.7 第 1 条）。第三阶段若只做视觉不碰字段，必须在交付文档中明确「问卷仍为本地草稿，不提交后端」，不得声称已接入。
4. **报告页必须修加载态死锁**（2.9 第 1 条），否则演示现场可能白屏。
5. **H5 的 `AnalyzingView` 与 `AdvisorView` 必须显式标注演示/规则**，这是 `AGENTS.md` 的硬要求，不是视觉问题。
6. **不允许三个 Agent 同时改的文件**：`apps/client/src/styles/base.scss`、`apps/client/src/components/*`、`apps/web/src/styles/global.css`、`apps/web/src/styles/editorial.css`、`packages/design-tokens/*`。这些由第一阶段固化后只读。
