# API 接口文档（API）

## 1. 通用约定

- 业务接口统一前缀：`/api/v1`；在线 Swagger：`/docs`；OpenAPI JSON：`/openapi.json`。
- 除健康检查外，所有接口均位于 `/api/v1` 下。
- 认证方式：请求头 `Authorization: Bearer <access_token>`；管理员令牌与用户令牌分开签发，JWT `type` 与主体类型严格校验，用户令牌不能访问 `/admin/*`。
- 请求与响应编码：UTF-8 JSON。
- 追踪标识：请求可携带 `X-Request-ID`，未携带时服务端自动生成；响应头 `X-Request-ID` 与响应体 `request_id` 一致。

### 统一响应信封

成功：
```json
{ "code": 0, "message": "ok", "data": {}, "request_id": "a1b2c3..." }
```

失败（HTTP 状态码同时返回对应的 4xx/5xx）：
```json
{ "code": 40102, "message": "令牌无效或已失效", "data": null, "request_id": "a1b2c3...", "details": null }
```
`details` 仅在参数校验失败或开发需要补充字段定位时出现，绝不包含堆栈。

### 通用业务错误码

| HTTP 状态 | 业务 code | 含义 |
|---|---|---|
| 401 | 40100 | 未认证 / 账号密码错误 / 微信授权失败 |
| 401 | 40101 | 令牌已过期（提示重新登录） |
| 401 | 40102 | 令牌无效、签名错误或刷新令牌已被吊销/重放 |
| 403 | 40300 | 权限不足（如无对应 RBAC 权限点） |
| 403 | 40310 | 演示模式已关闭，或正式账号访问演示专属接口 |
| 403 | 40320 | 账号被停用或已注销 |
| 404 | 40400 | 资源不存在 |
| 409 | 40900 | 冲突（如手机号/邮箱已注册） |
| 422 | 42200 | 参数校验失败（含未勾选隐私政策、密码强度不足、注销确认文字不符） |
| 429 | 42900 | 触发限流（响应头附 `Retry-After`） |
| 500 | 50000 | 内部服务异常（对外仅返回通用文案） |
| 503 | 50300 | 外部服务暂时不可用（如微信 code2session 网络异常） |
| 503 | 50310 | 第三方服务未配置（如微信 AppID/Secret 未配置） |

---

## 2. 健康检查（根路径，不带 `/api/v1`）

| 接口地址 | 方法 | 输入参数 | 输出 data / 响应结构 | 异常状态 | 认证 |
|---|---|---|---|---|---|
| `/health/live` | GET | 无 | `{"status":"ok"}` | 500 | 无需认证 |
| `/health/ready` | GET | 无 | `{"status":"ok","checks":{"database":{"ok":true,"engine":"PostgreSQL"},"pgvector":{"ok":true,"version":"0.6.2"},"redis":{"ok":true,"message":"PONG"}}}`；任一依赖不可用返回 503 | 503（DB/Redis 异常） | 无需认证 |

---

## 3. 系统与演示模式（`/api/v1`）

| 接口地址 | 方法 | 输入参数 | 输出 data 结构 | 异常状态 | 认证 |
|---|---|---|---|---|---|
| `/api/v1/meta/config` | GET | 无 | `MetaConfig`：`app_name, version, app_env, mode("demo"\|"production"), timezone, features{demo_mode, wechat_login, ai_analysis=false, knowledge_base=false, recommendation=false, care_plan=false, membership_payment=false}` | 500 | 无需认证 |
| `/api/v1/demo/overview` | GET | Header Bearer Token | `DemoOverview`：`is_demo=true, data_label="演示数据", notice, demonstration_only=true, profile, report, recommendations[], care_plan, stats`（来自 `data/demo/demo_snapshot.json`） | 401（未登录）；403/40310（非演示账号或演示模式关闭） | 演示用户 Bearer Token |

---

## 4. 用户认证（`/api/v1/auth`）

令牌对象 `TokenPair`：`access_token, refresh_token, token_type="bearer", expires_in`（秒）, `refresh_expires_in`（秒）。
`UserOut`：`id, user_no, nickname, email, phone, avatar_url, status, is_demo, membership_level, last_login_at`。
`AuthResult`：`{token: TokenPair, user: UserOut, is_demo: bool}`。

| 接口地址 | 方法 | 输入参数（JSON Body） | 输出 data 结构 | 异常状态 | 认证 |
|---|---|---|---|---|---|
| `/api/v1/auth/register` | POST | `account`（手机号或邮箱，4–120 字符）、`password`（8–64 位，需含字母与数字）、`nickname`（1–30）、`consent_privacy`（必须为 true） | `AuthResult`（注册成功直接返回令牌对并落库刷新令牌哈希） | 409/40900 已注册；422/42200 格式或密码强度或隐私勾选错误；429/42900 限流（默认 5 次/分） | 无需认证 |
| `/api/v1/auth/login` | POST | `account`、`password` | `AuthResult`（演示账号从密码入口登录会被拒绝，引导使用演示入口） | 401/40100 账号或密码错误；403/40310 演示账号走密码入口；403/40320 账号停用；429 限流（默认 10 次/分） | 无需认证 |
| `/api/v1/auth/demo` | POST | 无 Body | `AuthResult`（`is_demo=true`，`user.user_no=HXDEMO0001`） | 403/40310 `DEMO_MODE=false` | 无需认证 |
| `/api/v1/auth/refresh` | POST | `refresh_token` | `AuthResult`（新令牌对；旧 `jti` 立即标记 `revoked_at` 并记录 `replaced_by_jti`） | 401/40101 过期；401/40102 无效或重复使用旧令牌 | 无需认证（用刷新令牌） |
| `/api/v1/auth/logout` | POST | `{refresh_token?: string, all_devices?: bool}` | `{revoked: number, all_devices: bool}`（撤销指定 refresh token；`all_devices=true` 或令牌缺省时撤销当前用户全部 refresh token） | 401/40100 访问令牌无效 | 用户 Bearer Token |
| `/api/v1/auth/wechat` | POST | `code`（wx.login 返回，1–128 字符）、`nickname?`、`avatar_url?` | `AuthResult`（首次登录自动创建正式用户并绑定 `user_identities(provider='wechat')`） | 503/50310 未配置 `WECHAT_APP_ID`/`WECHAT_APP_SECRET`；401/40100 code 无效；503/50300 微信接口网络异常；429 限流 | 无需认证 |

---

## 5. 当前用户资料、偏好与授权（`/api/v1/users`，全部需要用户 Bearer Token）

`MeOut`：`{user: dict, profile: {gender,birth_year,city,bio} | null, preference: PreferenceOut | null}`。
`PreferenceOut`：`fragrance_preference, fragrance_free, brand_preferences[], excluded_brands[], excluded_ingredients[], budget_min, budget_max, other_needs, updated_at`。

| 接口地址 | 方法 | 输入参数 | 输出 data 结构 | 异常状态 | 认证 |
|---|---|---|---|---|---|
| `/api/v1/users/me` | GET | 无 | `MeOut`（刷新 profile/preference 关联后返回） | 401/40101、401/40102 | 用户 Bearer |
| `/api/v1/users/me` | PATCH、PUT | `nickname?, avatar_url?, gender?, birth_year?(1900–2026), city?, bio?`（至少传一个非空字段，空对象返回 422；PUT 为小程序兼容别名） | `MeOut`（更新后的完整资料） | 422/42200 字段超长、年份越界或空更新；401 | 用户 Bearer |
| `/api/v1/users/me/preferences` | GET | 无 | `PreferenceOut`（无记录时返回默认值对象） | 401 | 用户 Bearer |
| `/api/v1/users/me/preferences` | PUT | `fragrance_preference?, fragrance_free?, brand_preferences?(≤20), excluded_brands?(≤20), excluded_ingredients?(≤50), budget_min?(0–100000 分), budget_max?(0–100000 分), other_needs?` | `PreferenceOut`（预算下限大于上限时校验拒绝） | 422/42200 预算区间或列表长度不合法；401 | 用户 Bearer |
| `/api/v1/users/me/consents` | GET | 无 | `ConsentOut[]`：`id, consent_type, version, granted, granted_at, revoked_at, source, created_at` | 401 | 用户 Bearer |
| `/api/v1/users/me/consents` | POST | `consent_type`（见 DATABASE.md 7 种枚举）、`version`（默认 "1.0"）、`granted`（bool）、`source`（默认 "client"） | `ConsentOut`（按 `(user_id, consent_type, version)` upsert；撤回时写 `revoked_at` 并记审计日志） | 422/42200 非法 consent_type；401 | 用户 Bearer |
| `/api/v1/users/me` | DELETE | JSON Body：`confirm_text`（必须等于 `"确认注销"`）、`password?`（有密码账号必须提供正确密码）、`reason?` | `MessageResult`：`{message:"账号已注销，登录凭证已全部失效", action:"relogin"}`（软删除 `status='deleted'`，撤销全部 refresh token） | 422/42200 确认文字不符或密码错误；401 | 用户 Bearer |

---

## 6. 管理后台（`/api/v1/admin`）

除登录和刷新外均需要管理员 Bearer Token。权限点由 `require_permission(...)` 强制校验。

| 接口地址 | 方法 | 输入参数 | 输出 data 结构 | 异常状态 | 认证 |
|---|---|---|---|---|---|
| `/api/v1/admin/auth/login` | POST | `username`（2–50）、`password`（1–72） | `AdminAuthResult`：`{token: TokenPair, admin: AdminOut}`（`AdminOut` 含 `id, username, email, display_name, role_code, role_name, permissions[]`） | 403/40320 管理员密码错误或账号不可用（当前防枚举实现统一返回 40320）；429/42900 限流（8 次/分） | 无需认证 |
| `/api/v1/admin/auth/refresh` | POST | `refresh_token` | `TokenPair`（管理员刷新令牌轮换） | 401/40101、401/40102 | 无需认证（用刷新令牌） |
| `/api/v1/admin/auth/me` | GET | 无 | `AdminOut`（含权限列表） | 401、403 | 管理员 Bearer |
| `/api/v1/admin/auth/logout` | POST | 无 Body（服务端撤销该管理员当前有效 refresh token 并写审计） | `MessageResult` `{message, action:"relogin"}` | 401 | 管理员 Bearer |
| `/api/v1/admin/dashboard/overview` | GET | Query：`range_days`（1–30，默认 7） | `DashboardOverview`：`generated_at, timezone="Asia/Shanghai", range_days, stats{total_users, formal_users, demo_users, today_new_users, today_active_users, total_admins, active_consents, total_audit_logs}, registration_trend[{date,new_users,logins}], recent_users[{id,user_no,nickname,account_masked,is_demo,created_at}], module_status[{key,name,status("online"\|"phase2"),note}], system{pgvector_version, ...}` | 401；403/40300 缺 `dashboard:view` 权限 | 管理员 + `dashboard:view` |
| `/api/v1/admin/users` | GET | Query：`page`(≥1，默认1)、`page_size`(1–100，默认20)、`keyword?`(≤60，匹配小蜜号/昵称/账号)、`status?`(active/disabled/deleted)、`user_type?`(formal/demo) | `PageData[AdminUserItem]`：`{items:[{id,user_no,nickname,account,status,is_demo,membership_level,last_login_at,created_at}], page, page_size, total, has_more}`；`account` 已做手机号/邮箱掩码脱敏 | 422 分页参数越界；401；403 缺 `users:view` | 管理员 + `users:view` |
| `/api/v1/admin/users/{user_id}` | GET | Path：`user_id`（UUID） | `AdminUserDetail`：在 `AdminUserItem` 基础上含脱敏后的 `email`、`phone` 与 `consents[]` 授权记录 | 404/40400 用户不存在；422 UUID 格式错误；403 | 管理员 + `users:view` |

---

## 7. 前端调用与尚未开放接口说明

- 用户端 API 封装位置：`apps/client/src/api/{auth,user,meta}.ts`；管理后台封装：`apps/admin/src/api/{auth,dashboard,users}.ts`。
- 请求层 401 处理：清理本地访问/刷新令牌并跳转登录页（不在请求拦截器中无限重放）；5xx 由调用方提示稍后重试；网络失败显示「网络连接不可用」友好文案。
- **第一阶段未开放的业务接口**（属于后续阶段，未伪造完成）：图片上传/分析任务、发质报告 CRUD、商品/成分检索、推荐列表与反馈、AI 对话、21 天养护打卡、蜜豆/优惠券/会员支付、短信验证码发送与手机号绑定。
  - 其中「手机号绑定」前端已完成 11 位手机号格式校验，但明确弹窗告知短信服务未接入、不写入虚假绑定结果；「上传与质量检查」在本地进行尺寸/清晰度等客户端检查并将照片保存在本地草稿中，进度页明确提示 AI 分析在后续阶段开放。
