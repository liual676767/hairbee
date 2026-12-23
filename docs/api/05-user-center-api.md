# 发小蜜第五阶段「个人中心」API 接口规范

- **统一前缀**：`/api/v1`
- **在线文档**：服务启动后访问 `/api/docs`（Swagger UI）、`/api/redoc` 或 `/api/openapi.json`
- **编码**：UTF-8，JSON；所有响应中的时间均为 ISO-8601 UTC（如 `2026-12-23T11:30:00Z`），业务打卡日期按 `Asia/Shanghai` 计算

## 1. 认证、权限与通用错误

- 除 `POST /api/v1/auth/register`、`POST /api/v1/auth/login` 和 `GET /api/v1/health` 外，下文所有业务接口都要求请求头：
  `Authorization: Bearer <access_token>`。
- 令牌采用 HS256 JWT（密钥来自服务端环境变量 `UC_JWT_SECRET`），同时在数据库 `uc_tokens` 落库会话 ID。退出登录、注销账号或令牌到期后，令牌立即失效。
- **数据归属校验**：所有写接口与按 ID 读取接口都同时匹配 `资源 ID + 当前用户 ID`。他人资源统一返回 **404**（而不是暴露资源存在的 403），避免跨用户越权探测。
- 请求体使用 Pydantic `extra="forbid"`，未声明字段会被拒绝（422）。

### 通用错误结构

```json
{
  "error": {
    "code": "STABLE_ERROR_CODE",
    "message": "中文错误说明",
    "details": {}
  }
}
```

| 通用状态 | 错误码 | 说明 |
|---|---|---|
| 401 | `AUTH_REQUIRED` | 未携带 Bearer 令牌（响应含 `WWW-Authenticate: Bearer`） |
| 401 | `TOKEN_INVALID` / `TOKEN_EXPIRED` | 令牌签名错误、已被吊销、已退出或已过期 |
| 401 / 403 | `ACCOUNT_DISABLED` | 账号已注销或被禁用（登录时为 403，请求接口时为 401） |
| 422 | `VALIDATION_ERROR` | 参数类型、格式、长度、取值或枚举不合法，`details.issues` 列出字段 |

---

## 2. 认证接口（前缀 `/api/v1/auth`）

认证成功输出（注册 201、登录 200）：

```json
{
  "access_token": "<JWT>",
  "token_type": "bearer",
  "expires_at": "2026-12-30T...Z",
  "expires_in": 604800,
  "user": {
    "id": "uuid", "username": "demo", "nickname": "小蜜友", "avatar": "honey",
    "gender": "female", "gender_label": "女", "birthday": "2004-06-15",
    "hair_type": "fine", "hair_type_label": "细软", "scalp_type": "oily", "scalp_type_label": "油性",
    "bio": "...", "phone_masked": "138****0001", "phone_bound": true,
    "phone_bound_at": "...Z", "status": "active", "created_at": "...Z"
  }
}
```

| 方法 | 地址 | 认证 | 输入 | 输出（200/201） | 业务异常状态 / code |
|---|---|---|---|---|---|
| POST | `/api/v1/auth/register` | 否 | body：`username`（字母开头 3–20 位字母数字下划线）、`password`（8–64 位含字母数字）、`nickname?`、`invite_code?`、`agreed: true` | `AuthPayload`（自动登录）；新账号自动 +100 见面礼、发 1 张 WELCOME15 券、生成邀请码与必需授权 | 400 `CONSENT_REQUIRED` / `INVALID_INVITE_CODE`；409 `USERNAME_TAKEN`；422 |
| POST | `/api/v1/auth/login` | 否 | body：`username`（用户名或已绑定手机号）、`password` | `AuthPayload` | 401 `INVALID_CREDENTIALS`；403 `ACCOUNT_DISABLED`；422 |
| POST | `/api/v1/auth/logout` | **是** | 无 body（使用 Header 中令牌） | `{ "message": "已退出登录" }`（吊销 `uc_tokens` 当前会话） | 401 |
| GET | `/api/v1/auth/me` | **是** | 无 | `{ "user": UserPublic }` | 401 |

---

## 3. 首页聚合、个人资料与手机号（前缀 `/api/v1/user-center`）

以下所有接口认证要求均为 **是**（Bearer Token），且仅读写当前登录用户数据。

| 方法 | 地址 | 输入 | 输出结构 | 异常状态 / code |
|---|---|---|---|---|
| GET | `/overview` | 无 | `{ server_date, user: UserPublic, stats: { favorites, reports, points_balance, coupons_usable, unread_notifications, invited_count, checkin_days }, plan: PlanSummary\|null, checkin: { checked_in_today, today_checkin, current_streak, base_points, claimable_milestones, claimable_points_total }, membership: { active, plan_code, plan_name, expires_at, days_remaining }, rewards, integrations }`；所有数字实时 SQL 聚合 | 401 |
| GET | `/profile` | 无 | `{ user: UserPublic }`（手机号只返回脱敏号） | 401 |
| PATCH | `/profile` | body 可选字段（至少传需改项）：`nickname`（1–20）、`avatar`（`sprout/sun/honey/wave/leaf/star`）、`gender`（`female/male/other/secret`）、`birthday`（1900-01-01 至今天或 `null`）、`hair_type`（`""/fine/medium/coarse/wavy/curly`）、`scalp_type`（`""/oily/dry/normal/sensitive`）、`bio`（≤200） | `{ message, user: UserPublic }` | 400 `INVALID_BIRTHDAY` / `INVALID_PROFILE_FIELD`；422 |
| POST | `/phone/send-code` | body：`phone`（`^1[3-9]\d{9}$`） | `{ message, phone_masked, expires_in, resend_after, configured, provider, mode, dev_code }`；开发 local 适配器回显 `dev_code`，真实未接入短信厂商返回 503 | 400 `PHONE_UNCHANGED`；409 `PHONE_ALREADY_BOUND`；429 `SMS_RATE_LIMITED`；503 `SMS_PROVIDER_NOT_CONFIGURED`；422 |
| POST | `/phone/bind` | body：`phone`、`code`（6 位数字） | `{ message, user: UserPublic }`（手机号写库，旧号自动解绑） | 400 `CODE_NOT_FOUND` / `CODE_EXPIRED` / `INVALID_VERIFICATION_CODE`（含剩余次数）；409 `PHONE_ALREADY_BOUND`；429 `CODE_ATTEMPTS_EXCEEDED`；422 |

### 手机号适配器规则

- `UC_SMS_PROVIDER=local` 且 `UC_ENV!=production`：生成 6 位随机码，数据库只存 HMAC 摘要 `uc_verification_codes.code_hash`；60 秒内不可重发，5 分钟有效，错误最多 5 次，成功即消费。
- 生产环境或未接入的短信厂商：明确返回 503 `SMS_PROVIDER_NOT_CONFIGURED`，不伪造短信发送成功。

---

## 4. 我的收藏、我的报告、历史对比与趋势

| 方法 | 地址（均在 `/api/v1/user-center` 下） | 输入 | 输出结构 | 异常状态 / code |
|---|---|---|---|---|
| GET | `/favorites` | query：`item_type?`（`tip/product/article`） | `{ items: Favorite[], total }` | 400 `INVALID_FAVORITE_TYPE` |
| POST | `/favorites` | body：`item_type`、`item_id`（小写字母数字 `-_`）、`title`、`subtitle?`、`meta?` | 201 `{ message, favorite: Favorite }` | 409 `ALREADY_FAVORITED`（`user_id+item_type+item_id` 唯一约束）；422 |
| DELETE | `/favorites/{favorite_id}` | path：`favorite_id` | `{ message, deleted_id }` | 404 `FAVORITE_NOT_FOUND`（含他人资源） |
| GET | `/reports` | 无 | `{ items: ReportSummary[], total }`（按报告日期倒序；每项含 `id,title,source,report_date,overall_score,summary,metric_items,created_at`） | 401 |
| GET | `/reports/compare` | query：可选 `base_id` 与 `target_id`（须同时提供；不传则默认取最新两份） | `{ base: ReportSummary, target: ReportSummary, days_between, overall: { base, target, delta, direction, direction_label, summary }, metrics: [{ key,label,base,target,delta,direction,direction_label }], insights: string[] }` | 400 `COMPARE_PARAMS_INCOMPLETE` / `NEED_TWO_REPORTS` / `SAME_REPORT`；404 `REPORT_NOT_FOUND` |
| GET | `/reports/{report_id}` | path：`report_id` | `{ report: ReportDetail }`（在 Summary 基础上增加 `metrics` 对象与 `recommendations` 列表） | 404 `REPORT_NOT_FOUND` |
| GET | `/hair-trends` | query：`metric?`（默认 `overall`，可选 6 项 `moisture/elasticity/density/scalp_health/shine/frizz_control`） | `{ metric, metric_label, points: [{ report_id,date,value,overall_score }], report_count, first, latest, delta, change_percent, average, best, worst, direction, direction_label, available_metrics }` | 400 `INVALID_METRIC` |

`direction` 规则：报告指标均为分值越高越好；`delta > 0` 为 `improved`/`up`（提升），`delta < 0` 为 `declined`/`down`（下降），相等为 `stable`/`flat`。

---

## 5. 蜜豆积分、优惠券、21 天计划、打卡与奖励

### 5.1 积分与优惠券

| 方法 | 地址 | 输入 | 输出结构 | 异常状态 / code |
|---|---|---|---|---|
| GET | `/points` | 无 | `{ balance, total_earned, total_spent, updated_at, entries: [{ id,amount,balance_after,entry_type,title,ref_type,ref_id,created_at }], rules }`（最近 100 条流水） | 401 |
| GET | `/coupons` | 无 | `{ my_coupons: UserCoupon[], usable_count, available_templates: CouponTemplate[], payment: IntegrationStatus }`；过期券实时计算为 `expired` | 401 |
| POST | `/coupons/{template_id}/claim` | path：`template_id`；body 可选 | 201 `{ message, coupon: UserCoupon }`；原子扣减库存 `stock-1, claimed_count+1` | 404 `COUPON_NOT_FOUND`；409 `COUPON_ALREADY_CLAIMED` / `COUPON_SOLD_OUT` |

> 优惠券「去使用」只展示支付未配置状态，不调用任何核销接口，不伪造下单。

### 5.2 21 天养护计划

| 方法 | 地址 | 输入 | 输出结构 | 异常状态 / code |
|---|---|---|---|---|
| GET | `/plans` | 无 | `{ today, active_plan: PlanDetail\|null, history: PlanSummary[] }`（读取时自动把超过 21 天周期但未完成的计划收尾为 `completed` 或 `ended`） | 401 |
| POST | `/plans` | body：`title`（1–30）、`goal`（`oil_control/anti_dandruff/hair_loss_care/repair_damage/scalp_soothing/hairline`） | 201 `{ message, plan: PlanDetail }`；自动生成 21 个任务，今天若已计划外打卡自动计入第 1 天 | 409 `ACTIVE_PLAN_EXISTS`；422 |
| GET | `/plans/{plan_id}` | path：`plan_id` | `{ plan: PlanDetail }`（含 `days` 21 项，每项含 `state: done/today/missed/upcoming`） | 404 `PLAN_NOT_FOUND` |

### 5.3 每日打卡、日历与连续奖励

| 方法 | 地址 | 输入 | 输出结构 | 异常状态 / code |
|---|---|---|---|---|
| GET | `/checkins/today` | 无 | `{ today, checked_in, checkin, current_streak, base_points, plan, rewards, claimable_milestones }` | 401 |
| POST | `/checkins` | body：`note?`（≤200 字） | 201 `{ message, today, checkin, points_awarded: 5, points_balance, current_streak, newly_claimable_milestones, rewards, plan }` | 409 `ALREADY_CHECKED_IN`（同日唯一约束 + 积分幂等键双保险）；422 |
| GET | `/checkins/calendar` | query：`year?`（2000–2100，默认今年）、`month?`（1–12，默认本月） | `{ year, month, today, first_weekday, days: [{ date,day,checked,is_today,is_future,checkin_id,plan_day,points,note }], checked_days, total_points }` | 400/422 `INVALID_MONTH` / `VALIDATION_ERROR` |
| GET | `/checkins/rewards` | 无 | `{ current_streak, claimed_points_total, claimable_points_total, tiers: [{ milestone,points,status,status_label,claimed_at,progress,remaining }], rule }` | 401 |
| POST | `/checkins/rewards/claim` | body：`milestone`（`3/7/14/21`） | 200 `{ message, milestone, points_awarded, points_balance, rewards }`（对应 +10/+20/+40/+80 蜜豆） | 400 `INVALID_MILESTONE`；409 `STREAK_NOT_REACHED` / `REWARD_ALREADY_CLAIMED` |

**积分防重机制**：
1. `uc_checkins` 对 `(user_id, checkin_date)` 建唯一约束，同日重复打卡直接 409。
2. 每次入账都有唯一 `idempotency_key`（打卡 `checkin:{user_id}:{date}`，连续奖励 `streak:{user_id}:{milestone}`，`uc_point_ledger` 全局唯一）。
3. 连续奖励另有 `uc_streak_reward_claims` 的 `(user_id, milestone)` 唯一约束；两个并发请求只会一个事务提交成功，另一个回滚并返回 409 `REWARD_ALREADY_CLAIMED`，已通过真实线程并发测试验证。

---

## 6. 会员权益、邀请记录与未配置服务

| 方法 | 地址 | 认证 | 输入 | 输出 / 异常 |
|---|---|---|---|---|
| GET | `/user-center/membership` | 是 | 无 | `{ current: { active, plan_code, plan_name, tier, starts_at, expires_at, days_remaining, auto_renew, source }, plans: [{ code,name,tier,price_cents,original_price_cents,duration_days,benefits,badge,is_free,is_current }], payment: IntegrationStatus }`；401 |
| POST | `/user-center/membership/subscribe` | 是 | body：`plan_code`（存在的付费方案） | 方案无效 404 `MEMBERSHIP_PLAN_NOT_FOUND`；方案有效固定 **503** `PAYMENT_NOT_CONFIGURED`（`details: { service:"payment", configured:false, status:"unconfigured" }`），不写 `uc_memberships`；422 |
| GET | `/user-center/invites` | 是 | 无 | `{ invite_code, invite_count, registered_count, records: [{ id,invitee_label,status,status_label,reward_status:"unconfigured",reward_status_label,reward_points:0,created_at }], reward: IntegrationStatus }`；401 |
| POST | `/user-center/invites/claim` | 是 | 无 | 固定 **503** `INVITE_REWARD_NOT_CONFIGURED`；不发放积分、不生成奖励流水；401 |
| GET | `/user-center/integrations/status` | 是 | 无 | `{ integrations: { wechat, payment, invite_reward, sms } }`；前三项 `configured=false, status="unconfigured"`；`sms` 返回实际短信适配器状态；401 |
| POST | `/user-center/integrations/wechat/bind` | 是 | 无 | 固定 **503** `WECHAT_NOT_CONFIGURED`（`details.configured=false`）；401 |

`IntegrationStatus` 结构：`{ key, name, configured, status, code, message }`。未配置状态不依赖伪造环境变量，明确反映本阶段未接入真实提供方的事实。

---

## 7. 通知提醒与意见反馈

| 方法 | 地址（均在 `/api/v1/user-center` 下） | 输入 | 输出结构 | 异常状态 / code |
|---|---|---|---|---|
| GET | `/notifications` | query：`filter?`（`all/unread`，默认 `all`） | `{ items: NotificationItem[], total, unread_count, filter }`；NotificationItem：`{ id,category,title,body,link,is_read,read_at,created_at }` | 400 `INVALID_FILTER` |
| POST | `/notifications/read-all` | 无 | `{ message, updated, unread_count: 0 }` | 401 |
| POST | `/notifications/{notification_id}/read` | path：`notification_id` | `{ message, notification, unread_count }`（幂等，已读重复请求仍 200） | 404 `NOTIFICATION_NOT_FOUND`（含他人通知） |
| GET | `/feedback` | 无 | `{ items: FeedbackItem[], total, categories: [{ value,label }] }`；FeedbackItem：`{ id,category,category_label,content,contact,status,status_label,reply,replied_at,created_at }` | 401 |
| POST | `/feedback` | body：`category`（`suggestion/report/checkin/account/other`）、`content`（10–1000 字）、`contact?`（≤60） | 201 `{ message, feedback }`，同时向本人写入「意见反馈已提交」站内通知 | 422 |

---

## 8. 隐私授权、数据删除与账号注销

| 方法 | 地址（均在 `/api/v1/user-center` 下） | 输入 | 输出结构 | 异常状态 / code |
|---|---|---|---|---|
| GET | `/privacy/consents` | 无 | `{ items: ConsentItem[], granted_count, required_granted }`；ConsentItem：`{ type,title,description,required,current_version,version,granted,needs_reconsent,granted_at,revoked_at,updated_at }` | 401 |
| PUT | `/privacy/consents/{consent_type}` | path：`consent_type`（`privacy_policy/terms_of_service/sensitive_personal_info/marketing_messages/analytics_cookies`）；body：`granted: boolean` | `{ message, consent, summary }`（服务端采用当前政策版本号） | 404 `CONSENT_TYPE_NOT_FOUND`；409 `REQUIRED_CONSENT`（必需协议不可撤回）；422 |
| GET | `/privacy/data-summary` | 无 | `{ items: [{ key,label,count,description }], plans_count, all_count, note }`（key 为 `reports/favorites/checkins/notifications/feedback`） | 401 |
| POST | `/privacy/data-deletion` | body：`scopes: string[]`（上述 5 类子集或 `["all"]`，非空） | `{ message, request_id, scopes, deleted_counts, completed_at }`；立即物理删除指定类别并写入 `uc_data_deletion_requests` | 422（空数组或非法类别）；401 |
| POST | `/account/delete` | body：`password`、`confirmation`（必须为 `"确认注销"`） | `{ message, request_id, deleted_counts, completed_at }`；删除 `uc_users` 及该用户全部数据、撤销全部令牌，写无用户标识的 `uc_account_deletion_audit` | 400 `INVALID_PASSWORD` / `CONFIRMATION_MISMATCH`；401；422 |

数据删除与账号注销边界：
- `POST /privacy/data-deletion` 只删除所选个人数据（勾选 `checkins` 时同时删除关联计划与任务）；蜜豆积分流水、已领奖励、优惠券、会员与账号保留。
- `POST /account/delete` 删除所有业务数据与账号本身；若注销者是某位邀请人的被邀请人，该邀请人的对应记录保留但 `invitee_user_id` 置空、`invitee_label` 改为 `"已注销用户"`。
