# 统一 API 说明（第六阶段集成）

> 统一入口：`D:\新建文件夹 (2)\integration\hairbee-v1\services\api\app\main.py`（`create_app`）
> 启动示例：`services/api/.venv/Scripts/python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8020`
> 权威来源：各阶段原始路由文件未改写，本文件只描述**统一入口下的实际对外契约**。

## 1. 模块选择（`HAIRBEE_MODULES`）

| 值 | 挂载内容 | 说明 |
|---|---|---|
| `all`（默认） | 全部模块 | 统一入口 |
| `foundation` | 第一阶段 | 认证 / RBAC / 用户资料 / 管理后台 / 健康检查 |
| `ai` | 第三阶段 | 18 个 AI 接口 + 五个智能体调度 |
| `recommendation` | 第四阶段 | 商品库 / 知识库 / 推荐引擎 / 反馈 / 管理端 |
| `user_center` | 第五阶段 | 个人中心 |
| 逗号组合 | 对应模块 | 例：`foundation,user_center` |

单模块时 `create_app` **直接委托该阶段原始入口**（`main_foundation.py` / `main_ai.py` / `main_user_center.py`），因此各阶段既有测试语义完全不变。

## 2. 认证与鉴权

| 场景 | 权威实现 | 端点 | 令牌 |
|---|---|---|---|
| 统一入口用户认证 | 第一阶段（bcrypt + JWT 双令牌 + refresh 轮换） | `POST /api/v1/auth/register`、`/login`、`/refresh`、`/logout`、`/wechat`、`/demo` | `Authorization: Bearer <access_token>` |
| 当前用户资料 | 第一阶段 | `GET/PATCH/PUT/DELETE /api/v1/users/me`、`/users/me/preferences`、`/users/me/consents` | 同上 |
| 个人中心（第五阶段 36 接口） | 第五阶段业务代码原样挂载，**身份由第一阶段令牌桥接** | `/api/v1/user-center/*` | 第一阶段 access token |
| 兼容端点 | 第六阶段新增 | `GET /api/v1/auth/me` → `{"user": <第五阶段 UserPublic>}` | 第一阶段 access token |
| 管理后台 | 第一阶段（独立管理员体系） | `/api/v1/admin/auth/*`、`/api/v1/admin/dashboard/overview`、`/api/v1/admin/users*` | 管理员令牌（`utype=admin`） |
| 第四阶段管理端 | 第四阶段 | `/api/v1/admin/recommendation/*` | `X-Admin-Token: $RECO_ADMIN_TOKEN` |

桥接语义（`app/integration/auth_bridge.py`）：校验第一阶段 access token → 同步查 `users` 确认 `status=active` → 以 `users.id` 作为 `uc_users.id` **幂等开通**个人中心档案（积分账户 / 必需授权 / 邀请码 / 新客券 / 100 蜜豆见面礼 / 欢迎通知）→ 返回第五阶段 `AuthContext`。**统一入口不挂载第五阶段 `auth_router`**；第五阶段自身认证（PBKDF2 + `uc_tokens`，含手机号登录、邀请码注册）完整保留在独立入口 `app/main_user_center.py`。

**统一模式账号规则（冲突 C-18）**：第一阶段 `classify_account` 只接受**手机号**（`^1[3-9]\d{9}$`）或**邮箱**（`^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$`），因此第五阶段前端在 `VITE_AUTH_MODE=foundation` 时：
- 注册/登录的「用户名」输入框改为「邮箱或手机号」，前端校验同步切换；
- 隐藏第五阶段专属的「一键填入演示账号」与「邀请码」输入（第一阶段账号体系无这两项；邀请码在统一入口下被忽略）；
- 账号统一小写归一（`account = username.trim().toLowerCase()`）；
- `uc_users.username` 取第一阶段 `users.user_no`（第一阶段无 username 概念，语义差异已在文档标注）。

## 3. 响应信封

- **成功响应不做统一包装**（各阶段业务契约差异属于业务语义，强行统一会破坏已验证功能）：
  - 第一 / 四阶段：`{"code": 0, "message", "data", "request_id"}`
  - 第三阶段：直接返回业务对象（如 `AnalysisSnapshot`、`ReportOut`）
  - 第五阶段：`{"message", ...业务字段}`
- **错误响应统一为双形态**（`app/integration/envelope.py`，只做加法）：
  ```json
  {
    "code": 40400, "message": "资源不存在", "data": null, "request_id": "…",
    "detail": { "…": "…" },
    "error": { "code": "NOT_FOUND", "message": "资源不存在", "details": {}, "request_id": "…" }
  }
  ```
  因此第一/四阶段前端读 `code/message/data`，第三/五阶段前端读 `error.code/error.message` 均可继续工作。
- 每个响应都带 `X-Request-ID` / `X-Request-Id`（入参可传 `X-Request-ID` 透传）。
- 数值码 → 字符串码映射见 `FOUNDATION_CODE_MAP`（40100 AUTH_REQUIRED、40101 TOKEN_EXPIRED、40102 TOKEN_INVALID、40300 FORBIDDEN、40310 DEMO_ONLY、40320 ACCOUNT_DISABLED、40400 NOT_FOUND、40900 CONFLICT、42200 VALIDATION_ERROR、42900 RATE_LIMITED、50000 INTERNAL_ERROR、50300 SERVICE_UNAVAILABLE、50310 PROVIDER_NOT_CONFIGURED）。

## 4. 路由清单（按模块）

### 4.1 第一阶段（`/api/v1`）
- `GET /meta/config`；`GET /demo/overview`
- `POST /auth/register|login|refresh|logout|wechat|demo`
- `GET|PATCH|PUT|DELETE /users/me`；`GET|PUT /users/me/preferences`；`GET|POST /users/me/consents`
- `POST /admin/auth/login|refresh|logout`；`GET /admin/auth/me`；`GET /admin/dashboard/overview`；`GET /admin/users`；`GET /admin/users/{user_id}`
- `GET /health/live`、`GET /health/ready`（数据库 / pgvector / Redis 就绪检查）

### 4.2 第三阶段（`/api/v1`，18 个）
`GET /health`；`GET /ai/status`、`/ai/stats`、`/ai/calls`；
`POST /analyses`、`GET /analyses/{analysis_id}`；
`POST /analyses/{analysis_id}/photos`、`DELETE /analyses/{analysis_id}/photos/{photo_id}`、`GET /analyses/{analysis_id}/photos/{photo_id}/file`；
`PUT /analyses/{analysis_id}/questionnaire`；`POST /analyses/{analysis_id}/start`、`POST /analyses/{analysis_id}/retry`；
`GET /analyses/{analysis_id}/report`、`GET /reports/{report_id}`、`GET /analyses/{analysis_id}/report/export`；
`GET /analyses/{analysis_id}/runs`、`/events`、`/ai-calls`。
（第三阶段接口为**匿名会话**语义，无鉴权；归属由第六阶段桥接层在 `/user-center/analyses/*` 上补齐。）

### 4.3 第四阶段（`/api/v1`）
`GET /recommendation/meta/status`、`/recommendation/meta/dimensions`；
`POST /recommendations`(201)、`GET /recommendations`、`GET /recommendations/{id}`；
`GET /products`、`POST /products/compare`、`GET /products/{product_id}`；
`POST /feedback`(201)、`GET /feedback`；
`GET /knowledge/bases`、`GET /knowledge/search`；
管理端：`/admin/recommendation/*`（需 `X-Admin-Token`）。

### 4.4 第五阶段（`/api/v1/user-center`，36 个）
`/overview`、`/profile`；`/phone/send-code`、`/phone/bind`；
`/favorites`、`/favorites/{id}`；`/reports`、`/reports/{id}`、`/reports/compare`、`/hair-trends`；
`/points`、`/coupons`、`/coupons/{template_id}/claim`；
`/plans`、`/plans/{id}`；`/checkins`、`/checkins/today`、`/checkins/calendar`、`/checkins/rewards`、`/checkins/rewards/claim`；
`/membership`、`/membership/subscribe`；`/invites`、`/invites/claim`；
`/notifications`、`/notifications/{id}/read`、`/notifications/read-all`；
`/feedback`；`/privacy/consents`、`/privacy/consents/{type}`、`/privacy/data-summary`、`/privacy/data-deletion`；
`/account/delete`；`/integrations/status`、`/integrations/wechat/bind`。

### 4.5 第六阶段新增（登录用户 ↔ AI 分析桥接，`/api/v1/user-center/analyses`）
| 方法 | 路径 | 说明 |
|---|---|---|
| POST | `/user-center/analyses` | 创建分析任务并绑定到当前登录用户（201） |
| GET | `/user-center/analyses` | 我的分析任务列表（`limit` 1–100） |
| GET | `/user-center/analyses/{analysis_id}` | 任务快照（越权返回 404） |
| POST | `/user-center/analyses/{analysis_id}/photos` | 上传照片（`view_type` query + `file` form） |
| DELETE | `/user-center/analyses/{analysis_id}/photos/{photo_id}` | 删除照片 |
| PUT | `/user-center/analyses/{analysis_id}/questionnaire` | 提交问卷 |
| POST | `/user-center/analyses/{analysis_id}/start` | 启动调度（202） |
| GET | `/user-center/analyses/{analysis_id}/report` | 报告 + 个人中心投影（`{report, personal_center, projection}`） |

归属校验：任务创建时写入 `integration_analysis_links(analysis_id, user_id)`；非本人访问一律 404（不泄露任务存在性）。

### 4.6 前端静态资源
- `/` → 第二阶段前端（`apps/web/dist`，视觉权威；数据源由 `VITE_API_MODE=mock|remote` 决定，**默认 mock，未接入统一认证**）
- `/user-center` → 第五阶段前端统一模式产物（`apps/web-user-center/dist-unified`，`VITE_AUTH_MODE=foundation`）
- 未知 `api/*` 路径一律走统一错误信封（404），不会回落到 `index.html`

## 5. 前端接入约定

| 前端 | 认证方式 | 令牌键 | 说明 |
|---|---|---|---|
| `apps/web-user-center`（第五阶段，22 页） | `VITE_AUTH_MODE=foundation` 时用第一阶段 `/auth/register|login|logout` + `/auth/me`；默认 `user_center` 用第五阶段原认证 | `hairbee_uc_token`（统一模式下存第一阶段 access token） | `src/api/foundationAuth.ts` 为新增适配层，`stores/auth.ts` 与 22 个页面零改动 |
| `apps/web`（第二阶段，12 页） | 无（本地状态） | `fxm:frontend:v2` | 未接入统一认证，见 `REMAINING_TASKS.md` |
| `apps/client`（第一阶段 uni-app 42 页）、`apps/ai-web`（第三阶段联调前端） | 原样保留 | `uni.setStorageSync` | 未接线 |

## 6. 诚实性约束（统一入口强制）

- 未配置真实模型密钥（`DEEPSEEK_API_KEY` / `VISION_API_KEY` / `EMBEDDING_API_KEY` / `RECO_EMBEDDING_API_KEY`）时，分析任务进入 `blocked_config` 并明确列出待接入服务，**绝不伪造模型输出**；
- 微信 / 支付 / 邀请奖励 / 短信未接入时固定返回 503；
- 报告投影（`report_bridge.py`）是**确定性规则推导**，不是模型输出；缺失字段写入 `projection.assumptions` 供审计。

## 7. 并发新增（非本阶段产出）

`app/ops/*` 与 `/api/v1/ops/*`（OPC 运营中心）、`apps/admin` 的运营页面、`/admin` 静态挂载，均由**另一条并行工作流（第七阶段）**在集成目录中新增，不属于第六阶段交付范围，本文件不做契约承诺。
