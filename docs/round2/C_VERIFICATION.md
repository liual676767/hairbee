# Round 2 · 小程序接入真实后端（Agent C）验证说明

> 说明：本文件原位于 `apps/miniprogram/verification/round2-notes.md`，
> 该目录被根 `.gitignore:96` 忽略（`apps/miniprogram/verification/`），
> Agent C 曾用 `git add -f` 强制纳入。主控合并时将其迁移至 `docs/round2/`，
> 以遵守仓库的 gitignore 约定，内容未作改动。

> **诚实标注：`VITE_API_MODE=remote` 链路仅完成代码层对接，本轮没有后端在跑，未做开发者工具/真机联调。**
> 已通过的验证：`npm run build:mp-weixin` 编译通过（输出见 `docs/round2/C_REPORT.md`）；
> mock 模式（默认）行为未改动，`node scripts/verify-flow.mjs` / `verify-mp.mjs` 的既有选择器与 store key 均保留。

## 1. VITE_API_MODE 用法

小程序端通过构建期环境变量切换数据源，默认 mock，零网络请求：

```bash
# 默认：mock 演示数据（不访问任何后端）
cd apps/miniprogram
npm run build:mp-weixin

# 远端：走统一入口 /api/v1（Git Bash / macOS / Linux）
cd apps/miniprogram
VITE_API_MODE=remote npm run build:mp-weixin

# 远端并指定后端地址（默认 http://127.0.0.1:8020/api/v1）
VITE_API_MODE=remote VITE_API_BASE_URL=http://127.0.0.1:8020/api/v1 npm run build:mp-weixin
```

- PowerShell 用 `$env:VITE_API_MODE="remote"; npm run build:mp-weixin`，或在本目录放 `.env.local`（已被根 `.gitignore` 忽略）。
- 解析逻辑在 `src/services/index.ts`：只有严格等于 `remote`（忽略大小写与空白）才启用 `httpAdapter`，其余任何值都回落 `mockAdapter`。
- BASE_URL 读取 `import.meta.env.VITE_API_BASE_URL`，末尾 `/` 会被去掉。
- 小程序正式环境需要在微信后台配置 request / uploadFile 合法域名；本地开发可在开发者工具里勾选「不校验合法域名」。

## 2. 已接入端点（全部来自冻结契约 / 现有后端源码）

| 前端方法 | 方法 + 路径 | 说明 |
| --- | --- | --- |
| `remoteAuth.login` | `POST /auth/login` | body `{account,password}`，token 取 `data.token.access_token` 或 `data.access_token` |
| `remoteAuth.register` | `POST /auth/register` | body `{account,nickname,password,consent_privacy:true}` |
| `remoteAuth.loginWithWechat` | `POST /auth/wechat` | 先 `uni.login({provider:"weixin"})` 取 code；503/50310 → toast「未配置微信登录，请使用账号密码」 |
| `remoteAuth.logout` | `POST /auth/logout` | 失败也清本地；本地清 `fxm:token` / `fxm:token:refresh` / `fxm:user` |
| `remoteAuth.me` | `GET /auth/me` | 只读缓存用户资料，401 静默返回 null |
| `getHomeOverview` | `GET /home/overview` | Bearer 可选；404 时降级为 `getProfileOverview()`（真实个人中心数据），`recommendations: []`，不伪造推荐 |
| `getQuestionnaire` | `GET /questionnaire` | 404 / 网络失败回落 `src/data/questionnaire.ts` 的静态 8 题配置（配置数据，不是用户数据） |
| `listProducts` | `GET /products?keyword=&efficacy=&page_size=100` | 匿名可用；前端做价格排序；`fitScore: 0`、`reasons: []`（服务端列表不含匹配分） |
| `getProduct` | `GET /products/{id}` + `GET /products?efficacy=&page_size=4` | 同一接口取相关推荐；`fitScore: 0`、`inTopThree: false` |
| `listIngredients` | **无接口** | 抛 `ApiError(503,"INGREDIENTS_API_MISSING")`，明确不展示本地示例成分（见 §3） |
| `listReports` | `GET /user-center/reports` | 未登录返回空列表；`confidence: 0`（服务端不提供），主问题取六项指标最低项 |
| `getReport(id)` | `GET /user-center/reports/{id}` | 个人中心投影报告（六项指标），`confidence: 0` |
| `getReport()` | `GET /user-center/analyses/{id}/report` → 回落 `/user-center/reports` | 优先最近一次分析（storage `fxm:lastAnalysisId`），其次最新 uc 报告，都没有则 404「你还没有生成过报告」 |
| `submitAnalysis` | `POST /user-center/analyses` → `POST .../photos?view_type=` → `PUT .../questionnaire` → `POST .../start` → 轮询 `GET /user-center/analyses/{id}` → `GET .../report` | 轮询 2s / 上限 10 分钟；`blocked_config`、`failed` 抛 `RemoteAnalysisError` 并展示中文原始状态 |
| `getProfileOverview` | `GET /user-center/overview` + `/checkins/today` + `/coupons` + `/checkins/calendar` + `/favorites` | 会员成长值进度服务端未提供，明确标注「服务端暂未提供」 |
| `getCheckinOverview` | `GET /user-center/overview` + `/checkins/today` + `/checkins/calendar` | 打卡清单为前端本地清单，服务端无对应写入接口 |
| `checkIn` | `POST /user-center/checkins` | 409 → `{awarded:false}`；成功后重拉今日状态 |
| `toggleCareTask` | **无接口** | 只写入本机 `care.done`，代码注释与文案均说明不冒充云端记录 |
| `toggleFavorite` | `GET /user-center/favorites?item_type=product` → `DELETE /user-center/favorites/{favorite_id}` 或 `POST /user-center/favorites` | 未登录 401；以服务端收藏列表为准并同步 `store.favorites` |
| `updatePhone` | `POST /user-center/phone/send-code` → `POST /user-center/phone/bind` | 只有服务端返回 `dev_code` 时才自动完成绑定；否则 422 提示去 Web 个人中心完成两步验证码（小程序端未接验证码输入 UI） |
| `listMessages` | `GET /advisor/messages` | 请求头 `X-Advisor-Session: <uuid>`（存 `fxm:advisor:session`） |
| `sendAdvisorMessage` | `POST /advisor/messages` | body `{text}`；回复带 `disclaimer:true` 时展示「规则回复（AI 未接入）」 |
| `claimCoupon` | `POST /user-center/coupons/{id}/claim` + `GET /user-center/points` | 领取后回读蜜豆余额 |

公共约定：

- 成功响应只有 `{code:0, data, ...}` 时才拆信封，其余（AI 分析路由 / 个人中心路由的裸对象）原样返回。
- 错误按双形态解析：`{code:<num>,message,error:{code,message}}`；`401` 统一清 token 并 toast「登录已过期，请重新登录」。
- 网络错误/超时映射中文：`NETWORK_ERROR`「网络连接失败，请检查网络后重试」、`TIMEOUT`「请求超时，请稍后重试」。

## 3. 降级与「不冒充真实数据」清单

| 场景 | 行为 |
| --- | --- |
| 成分速查（`/ingredients`） | 服务端无成分库接口 → 页面展示「成分库暂不可用」说明，**不展示本地示例成分**，避免被误认为真实数据 |
| 首页 `/home/overview` 未上线 | 降级为个人中心真实数据，推荐位为空并提示完成检测；不生成假推荐 |
| 未登录访问首页 / 报告 / 历史 / 打卡 / 顾问 | 展示登录门禁卡片（`PageGate` / `chat-gate`），**不展示任何 mock 数据** |
| 商品匹配度 | 列表/详情接口不含匹配分 → 显示 0 且文案改为「按商品库质量分展示」，不伪造匹配理由 |
| 报告置信度 | 个人中心投影报告无 confidence → 0；AI 报告取 `hair_profile.confidence` 或 `vision.confidence` |
| 报告问题分值 | 由 AI 报告枚举/1–5 分**确定性投影**得出，每条 summary 都写明「报告投影，不是独立仪器测量」 |
| 会员成长值 | 只有等级与有效期，没有成长值 → 明确显示「会员成长值进度服务端暂未提供」 |
| 手机号绑定 | 未接验证码输入 UI → 明确提示去 Web 个人中心完成，不静默假装成功 |
| AI 模型未配置（`blocked_config`） | 分析页展示服务端 `state_label` + `error_message` + `missing_service_labels` 原文，并提供「重新检查 / 返回拍照」 |
| 分析失败 / 超时 | `failed` 显示原始错误；10 分钟未完成提示稍后在历史报告查看 |
| 微信登录未配置 | 503 / 50310 → toast「未配置微信登录，请使用账号密码」，账号密码登录照常可用 |
| 演示数据重置 | 「重置演示数据」按钮在 remote 模式隐藏（不会写入任何示例数据） |
| 问卷映射 | 前端 8 题 → 后端 20+ 字段：未采集字段使用固定中性值，并在 `notes` 中逐条写明假设（年龄 25–34、中等直发、无掉发、饮食均衡、warning_signs 固定 none 等） |

## 4. mock 模式回归说明

- `src/services/index.ts` 默认 `mock`，`api` 指向 `mockAdapter`，页面里所有 remote-only UI 都由 `isRemoteMode` 门控。
- storage key `fxm:frontend:v2`、`store` 结构（新增 `photos` 数组，`photo`/`resetDemoData` 语义保留）、页面路由与选择器（`.photo-textbtn--skip`、`.quiz-foot__next`、`.buybar__fav`、`.ing-search`、`product-card`）均未改动。
- `scripts/verify-fav.mjs` 与 `scripts/verify-extra.mjs` **不在本轮 worktree 内**（主仓库中为未跟踪文件，未提交），本轮没有复制或修改它们；同目录的 `verify-flow.mjs`、`verify-mp.mjs` 保持原样可直接运行（需先 `cli auto --auto-port 9420`）。
- 新增的 `onShow` 登录态监听（`src/composables/useRemoteAuthWatch.ts`）在 mock 模式下不注册任何回调。

## 4.1 自查修正（构建后回看发现并已修）

- 门禁卡片放进组件后，微信小程序默认样式隔离会丢掉全局 `.btn` / `.display`：`PageGate` 改为自带按钮与字体样式。
- 首页/商品页在 `loadError` 时不再同时显示「空状态」和错误卡片。
- 远端拍照「重选」只移除当前角度（`removePhotoByView`），不再连带清空另一角度。
- 历史页在 remote 模式把个人中心报告 id 带到报告页（`/report?id=...`）；报告页读不到该 id 时回退最近一份。
- 分析完成跳转不再把 analysis id 当 report id（改由 `fxm:lastAnalysisId` 取真实报告）。
- 顾问页在 remote 模式用 `api.getReport()` 的云端报告作上下文，读不到就不显示上下文卡片。
- remote 模式不再提示「+30 蜜豆已到账」（蜜豆由服务端结算，前端不编造）。
- remote 未登录时清空 `store.favorites`，避免把 mock 种子收藏显示成账号收藏。

## 5. 本轮未覆盖 / 交接事项

1. **真机联调**：remote 模式未在微信开发者工具或真机跑通（本轮无后端、无 AppID）。
2. **等待 Agent A**：`/home/overview`、`/questionnaire` 目前按契约做了接口调用 + 降级；A 合并后无需改前端即可生效。
3. **等待 Agent B**：`/advisor/messages` 已按冻结契约对接，B 上线后 `disclaimer` 标记与商品卡跳转会自然生效。
4. **成分库接口**：后端目前没有 `/ingredients`，页面按「暂不可用」处理；若后续提供，只需实现 `httpAdapter.listIngredients`。
5. **洗护清单勾选**：服务端无接口，仅本机保存；如要云端同步需后端新增接口。
6. **手机号绑定两步验证码 UI**：未实现，当前引导到 Web 个人中心。
7. **商品匹配分**：需后端提供「按当前用户画像算分」的列表接口（如 `/recommendations`），否则小程序端不展示匹配度。
