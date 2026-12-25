# Agent C 任务书 —— 小程序接入真实后端（http 适配层 + AI 链路）

## 分支与所有权
- 分支：`feature/C-miniprogram`（从 HEAD 31d74eb 切出，已存在）
- **只许改**：`apps/miniprogram/**`（其中 `verification/`、`scripts/` 也在内）
- **禁止碰**：services/**、apps/web/**、所有后端代码

## 现状
- `apps/miniprogram` 是 H5 演示版移植的 uni-app 微信小程序，12 页（home/products/report/profile/detect×3/product-detail/ingredients/advisor/checkin/history），全部走 `src/services/mockAdapter.ts`（本地 mock），`src/services/index.ts` 写死 `api = mockAdapter`，`package.json` 说明 "不接后端"。
- 无登录页；store 用 storage key `fxm:frontend:v2`。
- `scripts/verify-fav.mjs`、`verify-extra.mjs` 是未跟踪的 automator 验证脚本（前一轮遗留，未 git add）。
- 后端统一入口与本轮新契约（见下）。

## 已冻结的后端契约（对接目标，不得自己造后端）
- `POST /api/v1/auth/register` {email或phone, password} → {access_token, refresh_token, user}（字段名以实际后端为准：`POST /auth/login` 同结构；微信 `POST /auth/wechat` {code} 未配置 AppID 时返回 503/50310 → 前端显式降级到账号密码或游客）
- `GET /api/v1/questionnaire` → `{questions:[8题]}`（Agent A 本轮新增，字段：id/label/options[{value,label,effects}]，effects 供前端域逻辑复用）
- 登录用户分析链路（Bearer）：
  1. `POST /api/v1/user-center/analyses` → 201 {analysis_id,...}
  2. `POST /api/v1/user-center/analyses/{id}/photos` (multipart, query view_type，字段 file) 
  3. `PUT /api/v1/user-center/analyses/{id}/questionnaire` body=问卷answers
  4. `POST /api/v1/user-center/analyses/{id}/start` → 202
  5. 轮询 `GET /api/v1/user-center/analyses/{id}`（status: queued→image_check→vision→retrieval→report→done/failed/blocked_config）
  6. `GET /api/v1/user-center/analyses/{id}/report` → {report, personal_center, projection}
- 顾问：`GET|POST /api/v1/advisor/messages`（POST body {text}，请求头可带 `X-Advisor-Session` uuid；响应含 reply{text,productIds?,ingredientIds?,disclaimer?,link?}）
- 推荐：`POST /api/v1/recommendations`（登录态）；`GET /api/v1/products?q=&category=&sort=`
- 打卡：`GET /api/v1/user-center/checkins/today`、`POST /api/v1/user-center/checkins`
- 错误信封：错误统一 `{code:40400,...,error:{code,message}}` 双形态；`401` 清 token 跳登录；`503/50310` 等为明确服务未接入提示。

## 任务
1. **新增 `src/services/httpAdapter.ts`**：
   - `uni.request` 基座，BASE_URL 读 `import.meta.env.VITE_API_BASE_URL || "http://127.0.0.1:8020/api/v1"`；Bearer 从 storage `fxm:token` 注入；401 清 token 并跳报错 toast；响应解析双形态信封；网络/超时错误映射中文（参考 apps/web 的 `httpAdapter.ts` 与 `types.ts` 做 uni 移植，只读参考）。
   - `submitAnalysis` 用 multipart：uni.uploadFile（照片）+ JSON问卷两个请求，封装成与 mockAdapter 相同的 `ApiClient` 接口（`src/services/types.ts`）。
2. **`src/services/index.ts` 改为按 `VITE_API_MODE` 切换**（默认 `mock` 保持演示可用；`remote` 走 httpAdapter）。`package.json` 的 description 同步改掉 "不接后端" 说法。
3. **检测页接真实链路**：`pages/detect/*` 的提交按钮在 remote 模式走 `/user-center/analyses` 序列；mock 模式保留现有行为。轮询间隔 2s、上限 10 分钟，`blocked_config`/`failed` 显示原始状态文案。
4. **登录与登录态**：remote 模式下 profile 页顶部加"未登录→去登录"入口（不新建页面也行，可用弹层），走 `POST /auth/login`，token 存 `fxm:token`；微信登录按钮调 `/auth/wechat`，503/50310 时 toast"未配置微信登录，请使用账号密码"。mock 模式完全不变。
5. **顾问页**：remote 模式接 `POST /advisor/messages`（X-Advisor-Session 用 uuid），回复含 productIds 时复用现有商品卡跳转；disclaimer:true 显示"规则回复（AI 未接入）"小标。
6. **不破坏现有验证脚本**：`scripts/verify-fav.mjs`、`verify-extra.mjs` 保持可运行（mock 模式）。
7. `npm run build:mp-weixin` 必须通过（devDependencies 已装好，node_modules 在）。

## 交付物
- 分支 `feature/C-miniprogram` commits：`feat(c): ...`
- 新文件 `src/services/httpAdapter.ts` + `verification/round2-notes.md`（列出已接端点、降级行为、VITE_API_MODE 用法）
- 不要求真机/开发者工具实测（无环境），但 build 必须通过，且注明"remote 模式仅代码层完成，未真机验证"的诚实标注
