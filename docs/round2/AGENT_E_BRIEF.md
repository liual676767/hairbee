# Agent E 任务书 —— Web 前端接真实后端（登录 + remote 模式全面接线）

## 分支与所有权
- 分支：`feature/E-web-remote`（已存在，直接 checkout）
- **只许改**：`apps/web/**`
- **禁止碰**：services/**、apps/web-user-center/**、apps/miniprogram/**、apps/admin/**

## 现状
- `apps/web` 12 页高保真 H5（视觉权威），`package.json` scripts：dev(5188)/typecheck/qa:e2e(30用例)/qa:extra(13用例)/qa:capture。
- `src/services/index.ts`：`VITE_API_MODE ?? "mock"`，默认 mock；remote 走 `httpAdapter.ts`，但其中端点（`/home/overview`、`/questionnaire`、`POST /analysis`、`/profile/overview` 等）**大部分在后端不存在**——本轮 Agent A 将新增 `/home/overview` 和 `/questionnaire`，其余需你映射到真实端点。
- store 用 `fxm:frontend:v2`，无登录页，token 约定 `fxm:token`（httpAdapter 已按此键读取）。

## 本轮冻结的后端契约（apps/web 可对接）
- 认证：`POST /api/v1/auth/register`、`POST /api/v1/auth/login`（body {account, password}，account 为邮箱或手机号）→ `{code:0, data:{access_token, refresh_token, user{...}}}`；`GET /api/v1/auth/me` → `{user:{...}}`（第五阶段 UserPublic 形状）
- `GET /api/v1/home/overview` → HomeOverview 类型（apps/web/src/types/index.ts）；未登录返回 `demo_mode:true` 的演示结构（不伪造报告）
- `GET /api/v1/questionnaire` → `{questions:[8题]}`（DiagnosisQuestion）
- 分析链路：`POST /api/v1/user-center/analyses` → photos(multipart view_type+file) → `PUT .../questionnaire` → `POST .../start` → 轮询 `GET .../{id}` → `GET .../report`
- 推荐：`POST /api/v1/recommendations`（body 含 profile/answers 相关字段，user_key 绑定登录态）；`GET /api/v1/products?q=&category=&sort=`（sort: match|price-asc|price-desc 需前端自行排序，后端仅 page/page_size）
- 收藏：`GET/POST/DELETE /api/v1/user-center/favorites`（POST body {product_id}，DELETE 需 favorite_id）
- 打卡：`GET /api/v1/user-center/checkins/today`、`POST /api/v1/user-center/checkins`
- 券：`GET /api/v1/user-center/coupons`、`POST /api/v1/user-center/coupons/{template_id}/claim`
- 手机绑定：`POST /api/v1/user-center/phone/send-code` + `POST /api/v1/user-center/phone/bind`（两步，需验证码 UI）
- 顾问：`GET|POST /api/v1/advisor/messages`（X-Advisor-Session: uuid；reply 含 productIds/ingredientIds/disclaimer/link）
- 错误信封双形态（`error.code / message`），401 清 `fxm:token` 跳登录。

## 任务
1. **新增登录/注册**：新路由 `/login` + `LoginView.vue`（遵守 `docs/DESIGN_SYSTEM.md`，无 Emoji 图标），`POST /auth/login|register`，access_token 存 `fxm:token`，refresh_token 存 `fxm:refresh`；router 守卫：需登录页面（History/Checkin/Profile 等个人页）未登录跳 `/login`，浏览型（Home/Products/Ingredients/ProductDetail）不强制。加 `/logout` 处理（清 token 回首页）。
2. **httpAdapter 重写映射**（types.ts 的 ApiClient 接口签名不动，页面零改动或最小改动）：
   - getHomeOverview → `/home/overview`
   - getQuestionnaire → `/questionnaire`
   - listProducts/getProduct → `/products`、`/products/{id}`（product_uid 直接用；fitScore 由后端 recommendation 返回，列表页可先显示商品自身字段）
   - listIngredients → `/knowledge/search?kb=ingredients&q=`（映射 IngredientFaq，仅取可用字段，缺失字段置空——**不得编造**）
   - listReports/getReport → 经 `/user-center/analyses` 列表 + `/user-center/analyses/{id}/report`，映射到 AnalysisReport 形状（字段缺的显式留空并注明）
   - submitAnalysis → 新增 `startAnalysisFlow`：建任务→可选传照→PUT 问卷→start；`AnalyzingView` 轮询 `GET /user-center/analyses/{id}` 直到 done/failed/blocked_config，展示真实状态文案
   - getProfileOverview → `/user-center/overview`
   - getCheckinOverview/checkIn/toggleCareTask → `/user-center/checkins/*`（toggleCareTask 若无对应端点则本地状态+诚实标注"未同步"）
   - toggleFavorite → `POST/DELETE /user-center/favorites`
   - updatePhone → 弹层改两步：请求验证码 + 提交验证码
   - listMessages/sendAdvisorMessage → `/advisor/messages`（X-Advisor-Session uuid 存 sessionStorage）
   - claimCoupon → `POST /user-center/coupons/{id}/claim`
3. **mock 模式零回归**：默认仍 mock；`npm run typecheck` 0 错、`npm run qa:e2e` 30/30、`qa:extra` 13/13。
4. **remote 冒烟脚本**：`scripts/remote-smoke.mjs`——需已起统一入口(8020)时可用 Node fetch 跑：注册→登录→overview→questionnaire→products→打卡，输出 PASS/FAIL 到 console（可注释跳过，如需服务则 console.warn 提示）。不必真跑通（无服务时跳过），脚本存在且语法正确即可。

## 交付物
- 分支 `feature/E-web-remote` commits：`feat(e): ...`
- `docs/round2/E_REPORT.md`：改动文件清单、端点映射表（web方法→真实端点）、未覆盖项（如照片上传 UI 若未完成要注明）
- 验证输出：typecheck + qa:e2e 结果（npm scripts 在 apps/web 下执行；node_modules 需先 `npm install`）
