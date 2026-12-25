# Agent E 交付报告 —— Web 前端接真实后端（`feature/E-web-remote`）

- 工作目录：`D:\hairbee-wt\E`（只改 `apps/web/**`，未触碰 services / 其他端）
- 分支：`feature/E-web-remote`
- 验证环境：Windows + Git Bash，`apps/web` 下执行 npm scripts；`node_modules` 为共享目录联接（未执行 `npm install`）
- 结论：**mock 模式零回归（typecheck 0 错 / qa:e2e 30/30 / qa:extra 13/13），remote 模式已完成登录、会话、路由守卫与全部 ApiClient 方法的真实端点映射。**

---

## 1. 改动文件清单（相对 `25cf367`）

| 状态 | 文件 | 说明 |
|---|---|---|
| 新增 | `apps/web/src/services/session.ts` | 会话存储：`fxm:token` / `fxm:refresh` / `fxm:user` / `fxm:remote:activeReportId`，导出 `getAccessToken/getRefreshToken/isAuthenticated/saveSession/clearSession/getRemoteReportId/...` |
| 新增 | `apps/web/src/services/http.ts` | remote 请求基座：`/api/v1` 前缀、双形态错误信封解析、Bearer 注入、30s 超时、401 单次 refresh 重放（并发共享一次刷新）、失败清会话并跳 `/login?redirect=` |
| 新增 | `apps/web/src/views/LoginView.vue` | 登录/注册双 tab 页（`.field` / `.btn--primary` / `.eyebrow` / `.display`，lucide 图标 + BeeAvatar，无 Emoji）；支持 `?mode=register`、`?redirect=`；前端校验与真实错误提示 |
| 新增 | `apps/web/scripts/remote-smoke.mjs` | remote 冒烟脚本（详见 §4） |
| 修改 | `apps/web/src/services/httpAdapter.ts` | 整文件重写为真实端点映射（1097 行变更），`ApiClient` 接口签名与 `src/services/types.ts` 均未改动 |
| 修改 | `apps/web/src/router.ts` | 新增 `/login`、`/logout`；`beforeEach` 守卫（仅 remote 生效，mock 直接放行） |
| 修改 | `apps/web/src/views/ProfileView.vue` | 手机号绑定改两步（发码 → 校验码，仅 remote 显示验证码 UI）；关于弹层 remote 下显示「退出登录」并清会话、调 `/auth/logout` |
| 修改 | `apps/web/src/views/HomeView.vue`、`ProductsView.vue`、`IngredientsView.vue` | remote 下加载失败时保持空状态并提示（避免未处理 Promise 拒绝、不伪造数据）；不影响 mock 分支 |

未修改：`src/services/types.ts`（ApiClient 契约）、`mockAdapter.ts`、`store/`、`components/`、其余 views、`styles/`、`vite.config.js`、`package.json`。

---

## 2. 端点映射表（`ApiClient` 方法 → 真实端点 → 实现状态）

所有路径均带 `/api/v1` 前缀（`VITE_API_BASE_URL`，默认 `/api/v1`）。

| ApiClient 方法 | 真实端点 | 状态 | 关键映射与诚实处理 |
|---|---|---|---|
| `getHomeOverview` | `GET /home/overview`；404 时回退 `GET /user-center/overview` + `GET /user-center/reports` + `GET /products` | 可用（回退路径已验证） | Agent A 的聚合端点未就绪前走组合回退；`recommendations` 取商品前 3；`latestReport` 取最新一份报告，取不到则为 `null`（不伪造） |
| `getQuestionnaire` | `GET /questionnaire` | **依赖 Agent A** | 端点在本分支后端尚不存在；404 时页面保留原有静态问卷数据（八题内置，mock 一致），不编造后端题目 |
| `listProducts` | `GET /products?keyword&efficacy&page_size=50` + `POST /recommendations`（算 fitScore） | 可用 | `keyword` ← 搜索词；`efficacy` ← 分类；sort（match/price-asc/price-desc）在前端排序；`fitScore` = 推荐 `final_score × 100`（0..1 → 0..100）；`reviews: []`、`qualityScore: 0`（后端 `public_product` 无这两个字段，注释标明） |
| `getProduct` | `GET /products/{id}` + `GET /user-center/favorites?item_type=product` + `POST /recommendations` + `GET /products?page_size=4` | 可用 | `related` 取列表前 3 且排除自身；`inTopThree` = fitScore ≥ 80；`matchedIngredients` 取前 2 个有 INCI 的成分 |
| `listIngredients` | `GET /knowledge/search?kb_code=ingredient&q=&top_k=20` | 部分可用 | 后端要求 query ≥ 2 字符，q 不足时直接返回空（不发请求）；`verdict` 后端无此字段 → 统一置 `good` 占位（代码注释标注），因此「留意」筛选在 remote 下返回空；`suit` 置空数组 |
| `listReports` | `GET /user-center/reports` | 部分可用 | `confidence: 0`（`uc_reports` 无置信度字段）、`profileId` 由综合分粗推、`secondaryName: ""` |
| `getReport` | `GET /user-center/reports/{id}`（404 回退最新一份）→ 无 id 时 `GET /user-center/reports` 取首条 | 部分可用 | 个人中心报告结构仅含六项 metrics + summary + recommendations(文本)，**无 profile/confidence/商品推荐**；`mapAnalysisReport` 从 metrics 投影五项信号，缺失字段显式留空 |
| `submitAnalysis` | `POST /user-center/analyses` →（有照片时）`POST .../photos?view_type=top`（multipart）→ `PUT .../questionnaire` → `POST .../start` → 1.5s×60 轮询 `GET .../{id}` → `GET .../report` | 链路可用，照片受限于 UI | 八题问卷经 `toQuestionnaire` 映射为第三阶段 20+ 字段（budget→`budget_min/max_cny`、care_goals 推导）；`blocked_config` → 抛 `ApiError(503, MODEL_NOT_CONFIGURED)` 明确提示「未生成报告，不会伪造结果」；`failed` → 500 |
| `getProfileOverview` | `GET /user-center/overview` + `GET /user-center/coupons` + `GET /user-center/reports` | 可用 | `member` 由 `membership` 映射；`couponCount` 取可用券数；打卡里程碑由 `checkin.current_streak` 重建 |
| `getCheckinOverview` | `GET /user-center/checkins/today` + `GET /user-center/checkins/calendar?year&month` | 可用 | 保留前端 21 天周期 / `nextReward` / `week` 结构；里程碑 7/14/21 → 20/40/80 蜜豆（与后端 `STREAK_REWARDS {3:10,7:20,14:40,21:80}` 对齐；3 天档前端 UI 不使用） |
| `checkIn` | `POST /user-center/checkins {note:""}` + 重新拉 overview 重建 status | 可用 | 返回 `awarded`（今日是否打卡成功）、`rewardPoints`（`points_awarded`）、`day`（`current_streak`）、`beans`（`points_balance`） |
| `toggleCareTask` | **无后端端点** | **仅本地** | 写入 `localStorage["fxm:remote:careTasks"]`，代码注释明确「后端无该端点，未同步」；不做任何伪装同步 |
| `toggleFavorite` | `GET /user-center/favorites?item_type=product` → 命中则 `DELETE /user-center/favorites/{favorite_id}`，否则 `POST /user-center/favorites {item_type:"product", item_id:product_uid, title, subtitle, meta:{product_id}}` | 可用 | 返回前端商品 id 集合（含 uid 与 id 双键），保持页面 `store.favorites` 语义不变 |
| `updatePhone` | `POST /user-center/phone/send-code {phone}`（页面层）+ `POST /user-center/phone/bind {phone, code}` | 可用（两步 UI 已补） | 校验 11 位手机号 → 从 `sessionStorage["fxm:remote:phoneCode"]` 读 6 位验证码 → bind → 返回 `phoneMasked`；本地适配器返回 `dev_code` 时页面自动回填并提示「本地开发环境验证码」 |
| `listMessages` / `sendAdvisorMessage` | `GET|POST /advisor/messages`（`X-Advisor-Session: uuid`，存 `sessionStorage["fxm:advisor:session"]`） | **依赖 Agent B** | 端点在本分支后端尚不存在；404/网络失败时抛出真实错误，页面 toast 提示，不伪造顾问回复 |
| `claimCoupon` | `POST /user-center/coupons/{template_id}/claim` | 可用 | 领券后用 overview 重建 `beans` |
| （新增导出）`logoutRemote()` | `POST /auth/logout {refresh_token, all_devices:false}` | 可用 | 失败忽略（令牌可能已失效）；同时清理 `fxm:remote:activeReportId`、advisor session、phoneCode、careTasks |

### 认证端点（`http.ts` / `LoginView.vue`）

| 用途 | 端点 | 说明 |
|---|---|---|
| 注册 | `POST /auth/register` | body `{account, password, nickname, consent_privacy:true}`；响应 `{code:0,data:{token:{access_token,refresh_token,...}, user:{...}, is_demo}}`，`unwrap` 解一层后读 `data.token` |
| 登录 | `POST /auth/login` | body `{account, password}`；令牌落盘 `fxm:token` / `fxm:refresh`，用户落盘 `fxm:user` |
| 刷新 | `POST /auth/refresh {refresh_token}` | 401 时单次自动重放；并发请求共享同一次 refresh（避免 refresh 轮换互踢） |
| 退出 | `POST /auth/logout {refresh_token, all_devices:false}` | 需 Bearer；失败不阻断本地清理 |

---

## 3. 路由与守卫

- 新增 `/login`（`LoginView.vue`）与 `/logout`（`beforeEnter` 清会话 → 回 `/home`）。
- `router.beforeEach`：
  - `api.mode !== "remote"` → 直接放行（**mock 零回归的关键**，e2e 直接访问 `/profile`、`/checkin`、`/history` 不被拦截）。
  - remote 下 `AUTH_REQUIRED = {profile, checkin, history}` 未登录 → `/login?redirect=<fullPath>`。
  - 已登录访问 `/login` → 安全回跳（仅接受以 `/` 开头且非 `/login` 的 `redirect`）。
  - 浏览型页面（`/home`、`/products`、`/product/:id`、`/ingredients`、`/report`、`/advisor`、`/detect/*`）不强制登录。

---

## 4. remote 冒烟脚本

`apps/web/scripts/remote-smoke.mjs`（Node 原生 fetch，无额外依赖）：

```bash
node scripts/remote-smoke.mjs                                  # 默认 http://127.0.0.1:8020
HAIRBEE_API_BASE=http://127.0.0.1:8020 node scripts/remote-smoke.mjs
SMOKE_KEEP=1 node scripts/remote-smoke.mjs                     # 保留冒烟账号便于排查
```

链路（10 个断言）：健康检查 → 注册 → 登录 → `/user-center/overview` → 创建分析 → 提交问卷（真实 22 字段，`extra="forbid"` 校验通过）→ 任务快照 → `/products`（必须带 Bearer）→ `/recommendations` → 打卡 → 今日状态 + 当月日历 → 注销冒烟账号（默认清理，`SMOKE_KEEP=1` 保留）。

三态行为（诚实优先，已实测）：

| 场景 | 行为 | 退出码 |
|---|---|---|
| 端口无服务（默认 8020 未启动） | `console.warn` 说明跳过并给出启动命令 | 0 |
| 服务可达但健康检查失败（实测 500） | 记为失败，不继续业务链路 | 1 |
| 正常链路 | 逐步打印 `✓/✗`，最终 `结果：10/10 通过` | 0 |

**实测记录（重要，说明验证边界）**：

- 真实后端未能启动：worktree 的 `services/api/.env` 指向 `127.0.0.1:56379` 的 Redis 与 `55432` 的 `hairbee` 库，但该 dev 库**缺少 `uc_users` / `analyses` / `uc_questionnaire_versions` 等表**（`information_schema` 仅 27 张表，`users` 1 行、`reco_kb_chunks` 95 行）；本 Agent 无独占数据库、不得对共享库执行迁移，故未运行 alembic，也未启动 8020。
- 为验证脚本本身正确性，用**临时本地 stub（非仓库文件，已删除）**按真实契约响应跑通：`10/10 通过`，覆盖注册/登录/概览/建任务/问卷/快照/商品/推荐/打卡/日历/注销全链路。
- 真实后端下的端到端验证**留给主控**（见 §7）。

---

## 5. 验证命令真实输出（mock 模式，零回归）

> **端口归属声明（回应协调者核查要求）**：本次 `qa:e2e` / `qa:extra` **不是**跑在 5188。执行时 5188 被 **Agent G 的 worktree**（`D:\hairbee-wt\G\apps\web` 的 vite，已用 `Get-CimInstance Win32_Process` 核对命令行确认）占用，我未杀该进程。
> 我在自己 worktree 启了 5199（`QA_BASE=http://127.0.0.1:5199`），并用同一命令核对端口进程命令行确认为 `D:\hairbee-wt\E\apps\web\node_modules\.bin\..\vite\bin\vite.js --port 5199`（PID 35156），且用 `curl http://127.0.0.1:5199/src/router.ts | grep login` = 4 处、`/src/services/httpAdapter.ts | grep user-center/overview` = 4 处确认服务的是本 worktree 的最新代码。**因此 30/30 与 13/13 是本 worktree 代码的真实结果。** 跑完已 `taskkill` 清理（含 vite 子进程），5188/5199/5200 现无本 Agent 进程。

### `npm run typecheck`（`D:\hairbee-wt\E\apps\web`）

```
> faxiaomi-hairlab@2.0.0 typecheck
> vue-tsc --noEmit
```

→ **0 错误**（命令无任何诊断输出，退出码 0）。

### `npm run qa:e2e`（`QA_BASE=http://127.0.0.1:5199`）

```
✓ 首页加载 — 标题、综合状态卡渲染
✓ 首页 CTA → 拍照检测页
✓ 未选照片时拦截并提示
✓ 真实图片上传与预览
✓ 示例照片载入
✓ 照片授权必须显式勾选
✓ 进入发质问卷
✓ 问卷作答 → 分析进度页
✓ 分析完成 → 自动跳转新报告（82 分）
✓ 个人中心同步：蜜豆 150、报告 5 — 3 优惠券 150 蜜豆 2 收藏 5 报告
✓ 立即打卡：+20 蜜豆、按钮状态切换、第 7 天解锁
✓ 绑定手机号校验与脱敏展示
✓ 收藏弹层列表 — 2 款
✓ 商品推荐页加载 — 6 款商品
✓ 搜索成分「泛醇」 — 4 款
✓ 分类筛选：舒缓敏感 — 2 款
✓ 排序切换：价格从高到低 — 净屑周期调理洗发液
✓ 商品收藏交互
✓ 商品详情页与购买反馈 — 去官方旗舰店 ¥129
✓ 成分搜索与手风琴展开 — 水杨酸
✓ 成分分类筛选：友好 — 8 种
✓ 顾问问答：报告解读
✓ 顾问问答：推荐理由 + 商品卡 — 3 张商品卡
✓ 顾问问答：成分咨询 + 成分速查入口
✓ 顾问消息内商品卡跳转详情 — /product/prod-001
✓ 历史报告列表与统计 — 5 份 · 检测次数 5 次 平均综合分 74 分 最近置信度 92 %
✓ 筛选并打开历史报告 — 控油 4 份，已切换查看旧报告
✓ 打卡页：清单勾选 + 打卡 + 阶段权益解锁
✓ 分享海报弹层与保存提示
✓ 跳过照片，仅做问卷路径可用

Console errors: none

RESULT: 30/30 passed
```

### `npm run qa:extra`（`QA_BASE=http://127.0.0.1:5199`）

```
✓ 顾问：计划回复 → 带我去打卡 → 跳转打卡页
✓ 顾问：用法咨询与早晚洗头建议
✓ 顾问：历史趋势直达入口
✓ 个人中心：会员权益弹层
✓ 个人中心：优惠券弹层 → 去使用跳转精选
✓ 个人中心：邀请弹层复制邀请码
✓ 个人中心：订阅提醒开关保存
✓ 个人中心：意见反馈提交
✓ 个人中心：关于弹层与重置演示数据
✓ 个人中心：打卡状态在刷新后保持
✓ 商品推荐：空状态与清空筛选
✓ 拍照页：隐私说明弹层确认授权
✓ 养护打卡：三项清单全部勾选

Console errors: none

RESULT: 13/13 passed
```

### remote 模式人工核验（本地 stub，非真实后端）

- 未登录 `#/profile` → `#/login?redirect=/profile`；注册提交后回到 `#/profile`，`fxm:token` / `fxm:refresh` / `fxm:user` 均已写入。
- 个人中心渲染真实 `overview` 数据（昵称、ID、统计 0 券 / 0 蜜豆 / 0 收藏 / 0 报告），未出现 mock 演示数值。
- 「关于」弹层内 remote 显示「退出登录」；点击后回 `#/home`，`fxm:token` 变为 `null`；再访问 `#/profile` → `#/login?redirect=/profile`。
- 未登录访问 `#/products`、`#/ingredients` 不跳登录（浏览型放行），页面为真实空状态。
- `#/checkin`、`#/history` 未登录 → 跳登录（个人页守卫生效）。
- 控制台 `pageerror`：**0 条**（修复前存在 `ApiError: need token` 未处理拒绝，见 §6 第 3 条）。

---

## 6. 过程中修复的问题（自查）

1. **TS7053**：`match_reasons?.[0]` 因 `Dict` 值类型 `unknown` 不可索引 → 改 `list<string>(...)[0] ?? ""`。
2. **`getReport` 参数错位**：曾把 `report.recommendations`（数组）当个人中心行传入 `mapAnalysisReport` 的第二参 → 改为 `mapAnalysisReport(report, report, {})`（两处结构相同，第二参只读 `overall_score/metrics/summary/id/title`）。
3. **remote 未登录浏览页产生未处理 Promise 拒绝**（实测 `ApiError: need token` from `HomeView.load` / `ProductsView` 的 `getReport`）：最小改动收敛——`HomeView` 捕获后保持空状态并 toast；`ProductsView.load` try/finally + 报告请求 `.catch`；`IngredientsView` 三个并发请求各自 `.catch` 降级为空列表。均仅在 remote 分支提示，mock 行为不变（改后 30/30 + 13/13 复跑通过）。
4. **`submitAnalysis` 照片来源**：原读不存在的 `window.__fxmPhoto` → 改为 `store.photo`（与 PhotoView 写入位置一致）。
5. **冒烟脚本探针语义**：初版把「可达但 5xx」当作「无服务跳过」，会掩盖环境异常 → 改为三态（不可达=0 跳过 / 可达但不健康=1 失败 / 健康=继续），并实测三种退出码。

---

## 7. 未覆盖项（诚实标注）

| # | 未覆盖项 | 原因 / 现状 | 影响 |
|---|---|---|---|
| 1 | **照片上传只支持单角度** | 后端 `min_photos=2` + `required_photo_views="top,hairline"`；现有 PhotoView 只有一张示例/用户照片（`store.photo.dataUrl`），无 hairline 采集 UI 与多图队列 | remote 下 `submitAnalysis` 只会尝试传 1 张 `top`；照片不足时问卷可保存但 `start` 会因状态非 `ready` 被后端拒绝（`ANALYSIS_STATE_CONFLICT`）。真实分析链路需补双角度采集 UI（超出本轮「页面零改动」范围，未做） |
| 2 | 照片 dataUrl 为空时不传照片 | 示例照片可能无 base64（仅视觉占位） | 与 #1 同源；remote 下未上传任何照片时明确按「无照片」处理，不伪造 |
| 3 | `toggleCareTask` 未同步后端 | 后端无养护清单端点 | 仅 `localStorage` 记录，刷新保留但跨设备不生效；代码注释已标注「未同步」 |
| 4 | 成分 `verdict` / `suit` 缺失 | `reco_kb_chunks` 检索结果无判定与适配字段 | `verdict` 统一 `good` 占位 → 「留意」筛选在 remote 下为空；`suit` 为空 → 详情页「适合你当前的…」文案走通用回退 |
| 5 | 报告列表 `confidence` 缺失 | `uc_reports` 无置信度 | `listReports` 返回 `confidence: 0`，UI 显示 0%；单份报告详情页的 `confidence` 来自分析报告 `hair_profile.confidence`，正常 |
| 6 | 历史报告无商品推荐结构 | 个人中心投影 `uc_reports` 只存六项 metrics + 文本建议 | `AnalysisReport.recommendations` 在历史报告打开时为空数组（页面已有空态），不伪造商品 |
| 7 | `/home/overview`、`/questionnaire`、`/advisor/messages` 依赖 A/B | 本分支后端无这三个端点 | 已分别做 404 回退 / 静态问卷兜底 / 真实报错提示（见映射表）；合并 A、B 后可自然生效，代码无需再改（`/questionnaire` 若 A 以不同形状提供需复核） |
| 8 | 真实后端全链路未验证 | dev 库缺表、无独占 DB、禁止对共享库迁移；8020 未启动 | 冒烟脚本已用同契约 stub 跑通 10/10；真实环境验证交由主控（见 §8） |
| 9 | `reviews` / `qualityScore` / `visual` | `public_product` 无这些字段 | `reviews: []`、`qualityScore: 0`；`visual` 用 id 哈希确定性生成（纯展示配色，非伪造业务数据，已有注释） |
| 10 | 401 时统一跳登录的行为 | `redirectToLogin()` 会写 `location.hash` | 在 remote 下刷新令牌失败即跳登录；若后端不可达（网络错误）不跳登录，只抛 NETWORK_ERROR，页面自行提示 |

---

## 8. 留给主控的事项

1. **合并顺序**：按冻结文档 §8，E 在 C 之后合并。合并时注意 `apps/web/docs/qa/flows/*.png` 与 `e2e-report.json` 是仓库跟踪的基线产物——我在每次跑完 e2e 后都用 `git checkout -- apps/web/docs/qa/flows` 还原，**未把任何截图差异混入 commit**；合并后请以主仓库基线为准重跑一次。
2. **`/questionnaire` 形状复核**：若 Agent A 最终提供 `GET /api/v1/questionnaire`，请确认返回 `{questions: DiagnosisQuestion[]}`（或裸数组，adapter 两种都兼容）。当前 remote 下该端点 404 → `getQuestionnaire` 抛错，QuizView 使用内置静态问卷。
3. **`/home/overview` 形状复核**：adapter 优先直读 `GET /home/overview` 并按 `HomeOverview`（`apps/web/src/types/index.ts`）使用；若 A 的字段名与本类型不一致，页面会显空而非报错，建议合并后对照一次。
4. **照片双角度 UI（#1）**：如本轮要求 remote 下真正跑通分析链路，需要新增 hairline 采集；建议作为独立小任务排期，涉及 PhotoView 的采集流程与 `store.photo` 结构扩展。
5. **真实后端冒烟**：请在统一入口（8020，含全部模块且已 `alembic upgrade head`）启动后执行：
   ```bash
   cd apps/web && node scripts/remote-smoke.mjs
   ```
   预期 10/10 通过；若 `blocked_config` 场景需验证，可单独在未配置模型的实例上跑并确认脚本给出明确失败信息而非伪造报告。
6. **`uc_reports` 投影字段补齐**：若产品要求历史报告展示置信度/商品推荐，需要后端在 `sync_report` 投影中补充字段（前端已按「缺失即留空」处理，补字段后无需改前端映射即可显示的部分：confidence、recommendations 商品）。
7. **未联调项**：顾问（Agent B）、问卷模板（Agent A）、首页聚合（Agent A）三处端点合并后建议各点一次页面确认，本 Agent 侧无需再改代码。
