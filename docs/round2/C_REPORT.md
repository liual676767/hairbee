# Agent C 报告 —— 小程序接入真实后端（Round 2）

分支：`feature/C-miniprogram`（worktree `D:\hairbee-wt\C`）
范围：只改 `apps/miniprogram/**`；额外按任务书要求写本报告 `docs/round2/C_REPORT.md`。

> **诚实标注：`VITE_API_MODE=remote` 仅完成代码层对接，本轮没有后端在跑，未做微信开发者工具 / 真机联调。**
> 已实际验证的只有：`npm run build:mp-weixin` 通过（输出见 §4）、mock 模式代码路径未改动（默认仍是 mockAdapter）。

## 1. 变更文件

### 新增

| 文件 | 说明 |
| --- | --- |
| `apps/miniprogram/src/services/httpAdapter.ts`（1170 行） | 真实后端适配器：`uni.request` / `uni.uploadFile` 基座、Bearer 注入、双形态错误信封解析、401 清 token、分析链路（建任务→传照→问卷→start→2s 轮询/10 分钟上限→报告）、AI 顾问（`X-Advisor-Session` uuid）、个人中心/打卡/收藏/优惠券/手机号接口 |
| `apps/miniprogram/src/services/remoteMappers.ts`（542 行） | 远端 payload → 前端领域模型的确定性映射（商品、报告、报告列表项、优惠券、8 题问卷→后端问卷），含所有投影公式与「未提供」标注 |
| `apps/miniprogram/src/components/PageGate.vue` | 页面级登录门禁 / 错误空状态卡片（避免用 mock 数据填充） |
| `apps/miniprogram/src/composables/useRemoteAuthWatch.ts` | remote 模式下 tab 页 `onShow` 检测登录态变化后重载；mock 模式不注册任何回调 |
| `apps/miniprogram/verification/round2-notes.md` | 已接端点、降级行为、`VITE_API_MODE` 用法、未覆盖项（该路径被根 `.gitignore` 忽略，用 `git add -f` 单独纳入本分支） |
| `docs/round2/C_REPORT.md` | 本报告 |

### 修改

| 文件 | 改动 |
| --- | --- |
| `src/services/index.ts` | 按 `VITE_API_MODE`（默认 `mock`）切换 `api`，导出 `apiMode` / `isRemoteMode` / `remoteAuth` / `RemoteAnalysisError` |
| `src/services/types.ts` | 新增 `AnalysisPhotoInput`、`AnalysisProgressEvent`、`SubmitAnalysisPayload`（`photos` + `onProgress`） |
| `src/types/index.ts` | `PhotoMeta` 增加 `tempFilePath`、`viewType`（top/hairline/side/other） |
| `src/store/index.ts` | 新增 `photos: PhotoMeta[]`（按角度去重）、`clearPhotos()`；`setPhoto` 同步维护；`resetDemoData` 重置 |
| `src/pages/detect/photo.vue` | remote 模式按「头顶发缝 / 前额发际线」两个角度取景，禁用示例图与跳过，未满 2 张不能下一步；mock 模式 UI 与行为不变 |
| `src/pages/detect/analyzing.vue` | remote 走真实链路，服务端 `progress.percent` 单调推进，失败展示 `state_label` + `error_message` + 缺失服务原文；mock 保留原动画节奏 |
| `src/pages/profile/index.vue` | remote 未登录门禁 + 登录/注册弹层（`POST /auth/login|register`）+ 微信一键登录（503/50310 降级提示）+ 退出登录；mock 完全不变 |
| `src/pages/advisor/index.vue` | remote 登录门禁、错误条、`disclaimer:true` 显示「规则回复（AI 未接入）」 |
| `src/pages/home|products|report|history|checkin|ingredients|product-detail` | remote 下的加载错误 / 未登录 / 接口缺失一律展示明确空状态，不展示 mock 数据；`onShow` 登录态变化重载 |
| `package.json` | description 去掉「不接后端」，改为「默认 mock，`VITE_API_MODE=remote` 接入统一后端 /api/v1」 |

## 2. 端点映射表

| 前端方法 | 端点（相对 `VITE_API_BASE_URL`，默认 `http://127.0.0.1:8020/api/v1`） | 备注 |
| --- | --- | --- |
| `remoteAuth.login` | `POST /auth/login` `{account,password}` | token 取 `data.token.access_token` / `data.access_token`，存 `fxm:token` |
| `remoteAuth.register` | `POST /auth/register` `{account,nickname,password,consent_privacy:true}` | 与后端 `RegisterRequest` 一致（账号≥4、密码≥8 且含字母数字） |
| `remoteAuth.loginWithWechat` | `uni.login` → `POST /auth/wechat` `{code}` | 503/50310 → toast「未配置微信登录，请使用账号密码」 |
| `remoteAuth.logout` / `me` | `POST /auth/logout` / `GET /auth/me` | 退出即使服务端失败也清本地 |
| `getHomeOverview` | `GET /home/overview` | 404 → 降级 `getProfileOverview()`（真实数据，推荐为空） |
| `getQuestionnaire` | `GET /questionnaire` | 404/网络失败 → 静态 8 题配置 |
| `listProducts` | `GET /products?keyword=&efficacy=&page_size=100` | 匿名；`fitScore: 0`、`reasons: []` |
| `getProduct` | `GET /products/{id}` + `GET /products?efficacy=&page_size=4` | `fitScore: 0`、`inTopThree: false` |
| `listIngredients` | **无** | 抛 `ApiError(503,"INGREDIENTS_API_MISSING")`，不展示本地示例成分 |
| `listReports` | `GET /user-center/reports` | 未登录返回空；`confidence: 0` |
| `getReport(id)` | `GET /user-center/reports/{id}` | 个人中心投影报告（六项指标） |
| `getReport()` | `GET /user-center/analyses/{id}/report`；无则最新 uc 报告；再无则 404 | 最近分析 ID 存 `fxm:lastAnalysisId` |
| `submitAnalysis` | `POST /user-center/analyses` → `POST …/{id}/photos?view_type=`（multipart `file`）→ `PUT …/{id}/questionnaire` → `POST …/{id}/start` → `GET …/{id}`（2s / ≤10min）→ `GET …/{id}/report` | `blocked_config` / `failed` / 超时均抛 `RemoteAnalysisError`，携带 `state_label`、`error_message`、`missing_service_labels` |
| `getProfileOverview` | `GET /user-center/overview`、`/checkins/today`、`/coupons`、`/checkins/calendar`、`/favorites` | 会员成长值明确标注「服务端暂未提供」 |
| `getCheckinOverview` | `GET /user-center/overview`、`/checkins/today`、`/checkins/calendar` | 今日洗护清单服务端无接口 → 本机保存 |
| `checkIn` | `POST /user-center/checkins` `{note:""}` | 409 → `awarded:false` |
| `toggleFavorite` | `GET /user-center/favorites?item_type=product` + `POST` / `DELETE /user-center/favorites/{favorite_id}` | 以服务端为准并同步 `store.favorites` |
| `updatePhone` | `POST /user-center/phone/send-code` → 仅当返回 `dev_code` 时 `POST /user-center/phone/bind` | 否则 422 提示去 Web 个人中心完成验证码绑定 |
| `listMessages` / `sendAdvisorMessage` | `GET|POST /advisor/messages`，头 `X-Advisor-Session: <uuid>` | uuid 持久化在 `fxm:advisor:session` |
| `claimCoupon` | `POST /user-center/coupons/{id}/claim` + `GET /user-center/points` | 领取后回读蜜豆 |

响应/错误约定：

- 仅当 `code === 0` 且含 `data` 时拆信封，其余裸对象原样返回（覆盖 AI 分析路由的快照、`/user-center/*` 裸结构）。
- 错误兼容 `{code,message,data,request_id,error:{code,message}}` 与仅 `{error:{code,message}}` 两种形态；`401` 清 token/refresh/user 并 toast。
- 网络失败 → `NETWORK_ERROR`「网络连接失败，请检查网络后重试」；超时 → `TIMEOUT`「请求超时，请稍后重试」；404 →「接口不存在（404），请确认服务端版本」。

## 3. 关键决策与降级（诚实优先）

1. **问卷字段缺口**：前端只有 8 题，后端 `Questionnaire` 为 `extra="forbid"` 的 20+ 字段严格模型。`mapAnswersToRemoteQuestionnaire` 对未采集字段使用固定中性值（年龄 `25_34`、`straight_medium`、`hair_loss:none`、`diet_pattern:balanced`、`warning_signs:["none"]`），并在 `notes`（≤300 字）逐条写明「未采集 / 按默认值提交」，不编造用户信息。
2. **照片要求**：服务端 `photos_ready` 需要 top + hairline 两个角度、至少 2 张。remote 模式下拍照页强制两角度取景，并禁用示例图与「跳过照片」；`submitAnalysis` 在 `photos_ready=false` 时抛 422 并列出 `missing_views`。
3. **成分库缺失**：`listIngredients` 直接抛 503，页面显示「成分库暂不可用」，**不展示本地示例成分**，避免被误认为真实数据。
4. **匹配分缺失**：商品列表/详情接口不含用户匹配分，返回 `fitScore: 0`、`reasons: []`，页面文案改为「按商品库质量分展示」，不伪造推荐理由。
5. **报告分值来源**：AI 报告的问题分值由枚举/1–5 分按写死公式投影，每条 summary 标注「报告投影，不是独立仪器测量」；综合分优先取服务端 `personal_center.overall_score`。
6. **会员成长值 / 洗护清单 / 手机号绑定**：服务端无对应能力或 UI 未接，分别显示「服务端暂未提供」、仅本机保存、引导去 Web 端，均不假装成功。
7. **收藏态**：remote 未登录清空 `store.favorites`；登录后每次拉取收藏都以服务端列表覆盖本地，避免 mock 种子收藏（prod-002/004）被显示成账号收藏。
8. **登录态刷新**：tab 页用 `switchTab` 不会重新挂载，新增 `useRemoteAuthWatch` 在 `onShow` 比较登录态并重载；mock 下不注册。
9. **`git add -f` 说明**：`apps/miniprogram/verification/` 被根 `.gitignore` 忽略（该目录此前用于存放截图），本轮按任务书要求把 `round2-notes.md` 用 `git add -f` 纳入提交，未修改根 `.gitignore`。

## 3.1 自查后补充的修正

| 问题 | 修正 |
| --- | --- |
| 门禁卡片放在组件里，微信小程序默认样式隔离会丢掉全局 `.btn` 样式 | `PageGate` 自带 `.gate__action` 样式与 `--font-serif` 字体族，不依赖全局类 |
| 首页/商品页错误时「空状态」与「门禁卡片」重复出现 | 空状态加 `!loadError` 条件 |
| 远端拍照点「重选」时 `setPhoto(null)` 会清空另一个角度 | 新增 `removePhotoByView(viewType)`，只删当前角度 |
| 历史页点报告只 `setActiveReport`（本地 store），云报告 id 丢失 | remote 下 `router.push({path:"/report", query:{id}})`；报告页读 `route.query.id`，读不到时回退最近一份 |
| 分析完成后把 analysis id 当 report id 传给报告页 | 只传 `fresh=1`，报告页用 `fxm:lastAnalysisId` 取真实报告 |
| 顾问页 `getActiveReport()` 在 remote 下可能拿到本地种子报告 | remote 改用 `api.getReport()` 的云端报告，读不到就无上下文 |
| 「报告已生成，+30 蜜豆已到账」是 mock 口径 | remote 下只提示「报告已生成」 |
| remote 未登录时 `store.favorites` 仍保留 mock 种子收藏 | `fetchFavorites` 未登录即清空；登录后以服务端列表覆盖 |

## 4. 构建结果（真实输出）

命令：`cd D:/hairbee-wt/C/apps/miniprogram && npm run build:mp-weixin`

```
> hairbee-miniprogram@1.0.0 build:mp-weixin
> uni build -p mp-weixin

Compiler version: 5.39（vue3）
Compiling...
小程序端 style 暂不支持 select 标签选择器，推荐使用 class 选择器，详情参考：https://uniapp.dcloud.net.cn/tutorial/migration-to-vue3.html#style
DONE  Build complete.
Run method: open Weixin Mini Program Devtools, import dist\build\mp-weixin run.
```

- 退出码 0；产物 `dist/build/mp-weixin`（约 1.2 MB），含 10 个页面包与 `custom-tab-bar`。
- 另外跑过一次 `VITE_API_MODE=remote npm run build:mp-weixin`，同样 `DONE Build complete.`；构建产物中 `services/index.js` 的判定被内联为 `"remote"===String("remote")...`，说明环境变量确实生效。
- 唯一警告为 uni-app 对全局 `global.css` 中 `select` 标签选择器的既有提示（改动前就存在，非本轮引入）。
- 说明：`npm run build:mp-weixin` 是唯一声明的构建脚本；仓库内 `apps/miniprogram` 没有 H5 构建入口（无 `index.html`），本轮未新增 H5 构建目标，也未改动任何平台特有 API 用法（`uni.*` 均为跨端 API）。

## 5. 未覆盖 / 风险

1. **未真机 / 未开发者工具联调**：remote 模式全链路（含 `uni.uploadFile` 小程序文件路径写入、轮询、401 退登）只做了代码层实现与编译验证。
2. **等待 Agent A**：`GET /home/overview`、`GET /questionnaire` 按冻结契约调用，当前后端没有这两个路由（404/网络失败走降级）；A 合并后前端无需改动。
3. **等待 Agent B**：`/advisor/messages` 已按冻结契约对接；B 上线后 `disclaimer` 标记与商品卡跳转自动生效。
4. **后端缺口**：成分库 `/ingredients`、洗护清单勾选、会员成长值、按用户画像算分的商品列表接口均不存在，前端按上述方式降级。
5. **手机号绑定**：未实现短信验证码两步输入 UI，仅在后端返回 `dev_code`（开发模式）时自动绑定，其余引导到 Web 个人中心。
6. **H5 端**：`resolveUploadPath` 对 H5 用 Blob URL 的分支写了但未验证（本轮构建目标只有 mp-weixin）。
7. **验证脚本**：`scripts/verify-fav.mjs`、`verify-extra.mjs` 不在本 worktree（主仓库中为未跟踪文件，未提交），本轮未复制、未修改；`verify-flow.mjs`、`verify-mp.mjs` 保持原样，mock 模式选择器与 `fxm:frontend:v2` 结构未变。

## 5.1 提交清单（`25cf367..HEAD`，按时间正序）

```
3a984fc feat(c): 新增远端 http 适配器与 VITE_API_MODE 双模式切换
58736bc feat(c): 检测链路接入远端分析（双角度拍照、2 秒轮询、失败展示服务端原始状态）
5b08fd7 feat(c): 个人中心支持远端登录/注册/微信登录与未登录门禁
436dc1d feat(c): AI 顾问接入远端会话并标注规则回复
1a481a6 feat(c): 其余页面远端模式降级为登录/错误空状态，不展示演示数据
5685904 docs(c): 补充远端模式对接说明与本轮 C 报告
03329f4 feat(c): 打卡页脚注说明洗护勾选仅本机保存
1cfe361 fix(c): 门禁卡片自带按钮样式并避免与空状态重复展示
33e0f09 style(c): 移除门禁卡片中无效的全局 display class
ee02001 fix(c): 远端拍照按角度移除照片时不再清空另一角度
50db824 fix(c): 报告上下文与 id 路由对齐个人中心，顾问不引用本地演示报告
eff3a3f refactor(c): 成分页报告与商品加载互不影响
```

## 6. 交接给主控

- 合并顺序按冻结文档：D → B → A → **C** → E → F。C 的 remote 分支依赖 A 的 `/home/overview`、`/questionnaire` 与 B 的 `/advisor/messages`，缺失时已有降级，不会崩。
- 联调前置：在后端 `.env` 配置 `DEEPSEEK_API_KEY` 等模型密钥（否则分析会停在 `blocked_config`，这正是本轮前端如实展示的状态）；微信登录需配置 AppID/Secret。
- 联调方式：`VITE_API_MODE=remote VITE_API_BASE_URL=http://127.0.0.1:8020/api/v1 npm run build:mp-weixin`，用微信开发者工具导入 `dist/build/mp-weixin`，在「详情 → 本地设置」勾选不校验合法域名。
- 需要主控确认的一项：`apps/miniprogram/verification/round2-notes.md` 是用 `git add -f` 强制纳入的（该目录被根 `.gitignore` 忽略）；若不符合仓库约定，可改放 `docs/round2/`。
