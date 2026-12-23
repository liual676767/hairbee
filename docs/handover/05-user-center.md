# 第五阶段（05-user-center）个人中心交接文档

> 维护范围：本文件仅由第五阶段任务维护。  
> 完整 API 字段规范见 [`docs/api/05-user-center-api.md`](../api/05-user-center-api.md)。  
> 测试时间：2026-12-23（Asia/Shanghai）。所有测试结果均来自本工作区真实命令执行，未宣称整个项目开发完成。

## 1. 已完成功能

### 1.1 认证、身份与权限校验（真实数据库）

- **注册 / 登录 / 退出 / 当前用户**：`POST /auth/register`、`POST /auth/login`、`POST /auth/logout`、`GET /auth/me`，均挂载在 `/api/v1` 下。
- 密码使用标准库 PBKDF2-HMAC-SHA256（260,000 次迭代 + 16 字节随机盐）哈希存储；不存明文密码。
- 访问令牌为 HS256 JWT，同时落库 `uc_tokens` 会话表；退出登录立即吊销当前会话。生产环境若使用默认密钥、少于 32 位或 `change-me` 占位密钥会拒绝启动。
- **所有个人中心业务接口（含查询、写入、删除、注销）均要求 `Authorization: Bearer <token>`**。后端测试对全部 40 个业务/认证受保护路由逐个发起未授权请求，均返回 401。
- **资源级权限校验**：按 ID 读取、修改、删除均带 `user_id` 归属条件；跨用户访问收藏、报告、对比、计划、通知均返回 404，避免泄露资源是否存在。修改密码确认（账号注销需密码 + 固定确认词）。
- 前端未登录访问任意受保护路由会跳转 `/login?redirect=...`；登录/注册后回到原目标页。401 响应自动清理本地令牌并跳转登录。

### 1.2 个人中心全部业务功能（22 个 uc_ 表，全部数字实时读取数据库）

| 业务功能 | 实现说明 | 关键业务约束 |
|---|---|---|
| 个人资料管理 | 头像（6 套渐变图标头像标识）、昵称、性别、出生日期、发质类型、头皮类型、个人简介；支持「恢复原值」与持久化回显 | 昵称 1–20、简介 ≤200、出生日期 1900-01-01 至今天；服务端字段校验 |
| 手机号绑定适配 | 两步流程「发送验证码 → 验证码绑定/换绑」；`SmsAdapter` 适配层；数据库只存验证码 HMAC 摘要、过期时间、尝试次数与消费时间；绑定后可用手机号登录 | 11 位大陆手机号正则；手机号全局唯一；60 秒重发限流；5 分钟有效；5 次错误上限；成功立即消费；生产/未接入短信厂商明确返回 503 未配置 |
| 我的收藏 | 列表、按类型筛选（全部/贴士/好物/文章）、弹窗从 6 项精选内容添加、取消收藏；空状态与添加引导 | `(user_id, item_type, item_id)` 唯一约束，重复收藏 409 |
| 我的报告 | 列表、综合分与 6 项指标进度条、报告详情（摘要、6 项分数、护理建议、上一份报告对比入口）、空状态 | 数据读取自 `uc_reports` 表；按 `user_id` 隔离；详见第 10 节与第三/四阶段报告数据的桥接说明 |
| 蜜豆积分 | 账户余额、累计获得、累计使用、流水（最近 100 条）、规则说明；注册自动发 100 蜜豆见面礼 | 每次入账必带全局唯一 `idempotency_key`；`balance_after` 与余额同步写入同一事务 |
| 优惠券 | 我的卡包、领券中心、可用/已过期状态实时计算、领取券实时扣减库存、新用户注册自动发 `WELCOME15`、券模板库存管理 | `(user_id, template_id)` 唯一防重复领取；原子 SQL `UPDATE ... WHERE stock > 0` 防超领；点击「去使用」展示支付未配置，不做假核销 |
| 21 天养护计划 | 选择目标与名称创建计划；自动生成 21 天任务（第 1–7 天清洁、8–14 天舒缓、15–21 天强韧）；今日任务卡、21 格总览、按天查看详情弹窗、历史计划列表 | 同时只允许 1 个进行中计划（`ACTIVE_PLAN_EXISTS`）；超期计划读取时自动收尾为 `completed/ended`；今天已计划外打卡自动关联第 1 天 |
| 每日打卡 | 今日状态、备注（≤200 字）、打卡按钮、成功回显蜜豆与连续天数；每日打卡自动 +5 蜜豆 | `(user_id, checkin_date)` 唯一约束 + 积分幂等键 `checkin:{user_id}:{date}` 双保险，同日重复打卡 409 且不加分 |
| 打卡日历 | 月视图（周一开头）、前后月切换、回到本月、当日已打卡/计划第几天/未来状态、点击任意日期查看详情（含打卡备注） | 每次翻月实时查询 `uc_checkins`；月统计 `checked_days`、`total_points` 实时聚合 |
| 连续打卡奖励 | 3 / 7 / 14 / 21 天四档（+10 / +20 / +40 / +80 蜜豆），卡片展示进度、已领/可领/未达成状态与领取时间，支持立即领取 | `uc_streak_reward_claims(user_id, milestone)` 唯一约束 + 积分幂等键 `streak:{user_id}:{milestone}` + 领取前连续天数校验；已用双线程并发测试证明只成功一次 |
| 历史报告对比 | 默认最近两份、下拉选择基准/目标报告、交换基准与目标、逐项 6 指标与综合分对比、提升/下降/持平标签、关键发现与天数间隔 | 同一份报告报错；少于 2 份报告给出明确提示；他人报告 ID 参与对比返回 404 |
| 发质趋势分析 | 综合评分 + 6 项指标切换，SVG 折线/面积趋势图、累计变化、首末变化幅度、平均值、最佳/最低值及历次记录跳转 | 实时按报告日期升序聚合 `uc_reports`；无报告或未知指标分别有明确空态与 400 |
| 会员权益 | 当前会员方案/剩余天数/到期时间/自动续费状态、3 档方案（免费/养护会员 ¥29/30 天/尊享会员 ¥79/90 天）与权益清单 | 会员状态实时读库；未接入支付时点击购买/续费/升级调用后端并返回 503 `PAYMENT_NOT_CONFIGURED`，不修改会员记录 |
| 邀请记录 | 专属邀请码、复制邀请码、复制带 `/login?invite=CODE` 的邀请文案、邀请人数与已注册人数、真实邀请记录列表 | 好友注册填写邀请码后真实写入 `uc_invite_records` 并通知邀请人；记录中的奖励状态固定为 `unconfigured` |
| 通知提醒 | 全部/未读筛选、未读数角标、单条点击已读并弹窗展示详情、带内部链接的通知可跳转对应页面、全部标记已读 | 实时 SQL 统计 `unread_count`；他人通知 ID 操作返回 404；标记已读幂等；注册、领券、计划、反馈、领奖、邀请等事件真实生成通知 |
| 意见反馈 | 5 类反馈（功能建议/报告问题/打卡与积分/账号与隐私/其他）、内容与选填联系方式、状态标签（处理中/已回复/已关闭）、官方回复展示 | 内容 10–1000 字；提交成功写 `uc_feedback` 并生成确认通知 |
| 隐私授权管理 | 隐私政策、用户协议（必需）+ 敏感个人信息、营销消息、匿名统计（可选）5 项授权开关，显示版本号与授权/撤回时间 | 可选授权实时 upsert；撤回必需协议由服务端拒绝 409 `REQUIRED_CONSENT`；政策版本更新时需重新确认（`needs_reconsent`） |
| 数据删除 | 5 类数据数量实时预览（报告/收藏/打卡与计划/通知/反馈）、单选/多选/全选、确认弹窗（含取消分支）、删除结果回执 | 立即物理删除指定用户所选数据，同时保留未勾选数据以及积分流水/优惠券；写入 `uc_data_deletion_requests` 回执记录 |
| 账号注销 | 数据清零统计预览、3 项后果勾选、密码 + 「确认注销」双重输入、最终确认弹窗（含取消、错误密码分支）、注销成功结果页 | 删除 `uc_users` 与全部子表数据、令牌立即失效、旧账号无法登录；被邀请人记录对邀请人匿名化为「已注销用户」；审计表只保留随机请求号与计数，不存用户身份标识 |
| 外部服务未配置状态 | 首页「外部服务状态」卡、微信绑定入口、优惠券支付提示、会员购买按钮、邀请奖励领取按钮均明确展示未配置 | `configured=false`、`status="unconfigured"`、稳定错误码 `WECHAT_NOT_CONFIGURED` / `PAYMENT_NOT_CONFIGURED` / `INVITE_REWARD_NOT_CONFIGURED`；写操作返回 503，不伪造成功 |

### 1.3 前端页面与交互

- 独立可运行移动端 Web 工程：`hairbee/apps/web`（Vue 3.5 + TypeScript + Vite + vue-router），22 个页面组件，暖蜜糖色视觉体系、移动端 480px 壳层、底部 4 项主导航、底部抽屉弹窗、骨架屏、空状态、错误重试与 Toast。
- 前端所有统计数字与列表均通过 `/api/v1/user-center/*` 实时请求，不缓存业务统计到本地硬编码；写操作后重新拉取对应接口刷新页面状态。
- `apps/web/dist` 已构建，由 FastAPI 同一服务托管，直接访问 `http://127.0.0.1:8000/` 即可使用（前端路由 history fallback 已配置）。

---

## 2. 新增文件清单

以下路径均相对于工作区根目录 `D:/新建文件夹 (2)/spaces/2026_12_23_18-57-46`。本任务未创建任何覆盖其他任务文件的副本。

### 2.1 后端模块（`hairbee/services/api/`）

**共享入口（本任务新建，整合说明见第 3 节）**
- `hairbee/services/api/app/main.py`：FastAPI 入口工厂 `create_app`、CORS、统一异常响应（`{error:{code,message,details}}`）、挂载 `/api/v1/auth` 与 `/api/v1/user-center`、SPA 静态资源与路由回退、惰性 ASGI `app` 与 `python -m app.main` 启动支持。

**独立业务包 `hairbee/services/api/app/user_center/`（24 个 Python 文件）**
- `__init__.py`：包说明。
- `config.py`：`UC_*` 环境变量配置、生产密钥强度校验。
- `db.py`：`UCDatabase`（支持 PostgreSQL + pgvector 扩展幂等启用，也支持显式隔离 SQLite 测试/演示；WAL、外键、busy_timeout）。
- `models.py`：22 张 `uc_` 表模型与约束/索引（复用 `app.models.Base`，不修改其他表）。
- `security.py`：PBKDF2 密码哈希、HS256 JWT 签发与验证、验证码 HMAC、随机邀请码。
- `timeutil.py`：UTC 存储与 `Asia/Shanghai` 业务日期工具。
- `constants.py`：6 项报告指标、奖励档位、计划目标、21 天任务模板、隐私授权与反馈字典。
- `schemas.py`：全部写接口 Pydantic 输入模型（`extra="forbid"`）。
- `errors.py`：`UCError` 业务异常。
- `deps.py`：`get_session`、`require_auth`、`AuthContext`。
- `auth_service.py`：注册、登录、令牌签发/校验、退出、手机号脱敏、邀请码生成。
- `profile_service.py`：资料更新、手机验证码发送与绑定/换绑。
- `content_service.py`：收藏 CRUD、报告列表/详情/对比、发质趋势。
- `points_service.py`：积分账户、幂等入账与流水序列化。
- `care_service.py`：21 天计划、每日打卡、连续天数计算、月历、连续奖励查询与领取。
- `commerce_service.py`：积分查询、优惠券领取与列表、会员权益与未配置购买、邀请记录与未配置奖励领取。
- `support_service.py`：通知列表/已读/全读、意见反馈提交与列表。
- `privacy_service.py`：授权查询/更新、数据删除统计与执行、账号注销与审计。
- `overview_service.py`：首页全部实时统计聚合。
- `integrations.py`：微信、支付、邀请奖励未配置状态与短信适配器状态汇总。
- `sms.py`：短信适配器接口与本地开发实现。
- `notify.py`：站内通知写入辅助。
- `router.py`：全部路由定义与依赖注入。
- `seed_service.py`：参考数据（券模板、会员方案）与幂等演示数据初始化。

**测试、迁移、运行与依赖文件**
- `hairbee/services/api/tests/test_user_center.py`：24 个后端自动化测试。
- `hairbee/services/api/migrations/uc/0005_user_center.sql`：由 SQLAlchemy PostgreSQL 方言离线生成的 22 张 `uc_` 表及索引增量 DDL（全部 `IF NOT EXISTS`，无 DROP/ALTER/TRUNCATE）。
- `hairbee/services/api/scripts/run_user_center.py`：本地一键启动脚本，默认隔离 SQLite 数据库，不触碰共享 PostgreSQL。
- `hairbee/services/api/requirements-user-center.txt`：后端依赖版本清单（与当前 `.venv` 一致）。
- `hairbee/services/api/.env.user-center.example`：环境变量示例文件。

### 2.2 前端工程 `hairbee/apps/web/`

- 根配置：`package.json`、`package-lock.json`、`index.html`、`tsconfig.json`、`vite.config.ts`、`playwright.config.ts`。
- 核心源码：`src/main.ts`、`src/App.vue`、`src/router.ts`、`src/types.ts`、`src/styles.css`。
- API 与状态：`src/api/http.ts`、`src/api/index.ts`、`src/stores/auth.ts`、`src/stores/ui.ts`、`src/utils/format.ts`。
- 公共组件（8 个）：`src/components/` 下 `AppIcon.vue`、`AppModal.vue`、`BottomNav.vue`、`ErrorBlock.vue`、`LoadingBlock.vue`、`PageHeader.vue`、`ToastHost.vue`、`UnconfiguredModal.vue`。
- 页面组件（22 个，`src/views/`）：`LoginView.vue`、`HomeView.vue`、`ProfileView.vue`、`PhoneView.vue`、`FavoritesView.vue`、`ReportsView.vue`、`ReportDetailView.vue`、`CompareView.vue`、`TrendsView.vue`、`PointsView.vue`、`CouponsView.vue`、`PlanView.vue`、`CheckinView.vue`、`CalendarView.vue`、`RewardsView.vue`、`MembershipView.vue`、`InvitesView.vue`、`NotificationsView.vue`、`FeedbackView.vue`、`PrivacyView.vue`、`DataDeletionView.vue`、`AccountDeleteView.vue`。
- 测试文件：`src/api/http.spec.ts`（4 个单元测试）、`src/utils/format.spec.ts`（4 个单元测试）、`tests/e2e/user-center.spec.ts`（9 个串行浏览器全流程测试）、`tests/e2e/serve.mjs`（独立 8137 端口测试服务，自动使用全新测试库）。

### 2.3 文档与生成产物

- 文档（源码交付）：`docs/handover/05-user-center.md`、`docs/api/05-user-center-api.md`。
- 构建产物：`hairbee/apps/web/dist/`（`npm run build` 生成，FastAPI 直接托管）。
- 截图证据：`hairbee/apps/web/tests/e2e/artifacts/*.png`（登录页、首页移动端视口及 19 个子页面完整页截图）。
- 运行数据文件（本机演示/测试数据库，非代码）：`hairbee/data/user_center_demo.db`（当前 8000 端口演示服务使用）、`hairbee/data/e2e_user_center.db`（浏览器验收测试临时库，每次 E2E 自动重建）。

---

## 3. 修改文件清单（共享文件修改记录）

**覆盖或修改其他并行任务已生成的业务文件：0 个。**  
没有修改 `app/config.py`、`app/models.py`、`app/db.py`、`app/ai/*`、`app/recommendation/*`、`app/api/*`、根目录 `package.json`、根目录 `src/` 或 `docs/handover/04-recommendation.md` 等其他任务文件。

| 文件 | 类型 | 修改内容 | 修改原因 | 影响范围 |
|---|---|---|---|---|
| `hairbee/services/api/app/main.py` | **新建共享入口文件**（创建前该路径不存在） | 仅挂载第五阶段 `auth_router`、`uc_router` 与前端静态资源；提供 `create_app(database=..., seed_demo=...)` 工厂 | 需要一个可独立运行、可执行浏览器验收的服务入口 | 仅影响 `hairbee/services/api/app/main.py`；第六阶段合并时需把本文件中的两个 router 挂载合并进统一 FastAPI 应用，不要直接整文件覆盖其他阶段的统一入口 |
| `app/models.py` 中的 `Base` | **只读复用，未修改文件** | `uc_models.py` 使用 `Base.metadata` 注册 `uc_` 表；外键只指向 `uc_users`、`uc_coupon_templates` 等本模块表 | 让 SQLAlchemy 元数据统一管理表，同时做到表名与结构零冲突 | 仅在显式调用 `UCDatabase.init_schema()` 时增量执行 `CREATE TABLE IF NOT EXISTS` |

其他共享文件改动：无。未执行 `git add` / `git commit` / `git checkout` / `git branch -m`，保持根仓库第二阶段分支 `feature/02-frontend` 与其 `.gitignore` 约定原样不变。

---

## 4. 数据库变更清单

### 4.1 新增表（22 张，全部以 `uc_` 开头，共 22 个 CREATE TABLE）

| 表名 | 用途与关键字段 | 约束 / 索引 | 外键 |
|---|---|---|---|
| `uc_users` | 账号与资料：`username`、`password_hash`、`nickname`、`avatar`、`gender`、`birthday`、`hair_type`、`scalp_type`、`bio`、`phone`、`phone_verified_at`、`status` | PK `id`；`username` UNIQUE；`phone` UNIQUE | 无 |
| `uc_tokens` | 登录会话：`user_id`、`expires_at`、`revoked_at`、`user_agent` | PK `id`（JWT `jti`）；索引 `user_id` | `user_id → uc_users.id (CASCADE)` |
| `uc_verification_codes` | 手机验证码：`phone`、`purpose`、`code_hash`（HMAC）、`expires_at`、`consumed_at`、`attempts` | 复合索引 `(user_id, purpose, created_at)` | `user_id → uc_users.id (CASCADE)` |
| `uc_favorites` | 收藏：`item_type`、`item_id`、`title`、`subtitle`、`meta` | UNIQUE `(user_id, item_type, item_id)`；索引 `user_id` | `user_id → uc_users.id (CASCADE)` |
| `uc_reports` | 个人中心报告快照：`title`、`source`、`source_ref`、`report_date`、`overall_score`、`metrics` (JSON)、`summary`、`recommendations` (JSON) | 复合索引 `(user_id, report_date)` | `user_id → uc_users.id (CASCADE)` |
| `uc_point_accounts` | 积分账户：`balance`、`total_earned`、`total_spent`、`updated_at` | PK `user_id` | `user_id → uc_users.id (CASCADE)` |
| `uc_point_ledger` | 积分流水：`amount`、`balance_after`、`entry_type`、`title`、`ref_type`、`ref_id`、`idempotency_key` | `idempotency_key` **UNIQUE**；索引 `(user_id, created_at)` 与 `user_id` | `user_id → uc_users.id (CASCADE)` |
| `uc_coupon_templates` | 券模板：`code`、`title`、`amount_cents`、`min_spend_cents`、`valid_days`、`stock`、`claimed_count`、`status`、`sort_order` | `code` UNIQUE | 无 |
| `uc_user_coupons` | 用户卡券：`template_id`、`status`（unused/used/expired）、`source`、`claimed_at`、`expires_at`、`used_at` | UNIQUE `(user_id, template_id)`；索引 `(user_id, status)` | `user_id CASCADE`；`template_id → uc_coupon_templates.id (RESTRICT)` |
| `uc_membership_plans` | 会员方案：`code`、`name`、`tier`、`price_cents`、`duration_days`、`benefits` (JSON)、`badge`、`sort_order` | PK `code` | 无 |
| `uc_memberships` | 用户会员：`plan_code`、`status`、`started_at`、`expires_at`、`auto_renew`、`source` | PK `user_id` | `user_id CASCADE`；`plan_code → uc_membership_plans.code (RESTRICT)` |
| `uc_care_plans` | 21 天计划主表：`title`、`goal`、`start_date`、`duration_days`、`status`（active/completed/ended）、`completed_at` | 索引 `(user_id, status)` | `user_id CASCADE` |
| `uc_care_tasks` | 每日任务明细：`day_number`（1–21）、`title`、`description`、`category`、`points` | UNIQUE `(plan_id, day_number)` | `plan_id → uc_care_plans.id (CASCADE)` |
| `uc_checkins` | 每日打卡：`checkin_date`、`plan_id`、`day_number`、`note`、`points_awarded` | UNIQUE `(user_id, checkin_date)`；复合索引同列 | `user_id CASCADE`；`plan_id → uc_care_plans.id (SET NULL)` |
| `uc_streak_reward_claims` | 连续打卡奖励领取记录：`milestone`、`points`、`claimed_at` | UNIQUE `(user_id, milestone)` | `user_id CASCADE` |
| `uc_notifications` | 通知提醒：`category`、`title`、`body`、`link`、`is_read`、`read_at` | 复合索引 `(user_id, created_at)` | `user_id CASCADE` |
| `uc_feedback` | 意见反馈：`category`、`content`、`contact`、`status`、`reply`、`replied_at` | 索引 `user_id` | `user_id CASCADE` |
| `uc_privacy_consents` | 隐私授权：`consent_type`、`version`、`granted`、`granted_at`、`revoked_at` | UNIQUE `(user_id, consent_type)` | `user_id CASCADE` |
| `uc_data_deletion_requests` | 数据删除回执：`scopes` (JSON)、`deleted_counts` (JSON)、`status`、`completed_at` | 索引 `user_id` | `user_id CASCADE`（账号注销时一并清除） |
| `uc_account_deletion_audit` | 无身份标识的注销审计：`deleted_counts` (JSON)、`created_at` | PK `id`（随机 UUID，不保存 `user_id`） | 无外键（注销用户删除后仍保留匿名计数） |
| `uc_invite_codes` | 用户邀请码：`code` | PK `user_id`；`code` UNIQUE | `user_id CASCADE` |
| `uc_invite_records` | 邀请记录：`inviter_id`、`invitee_user_id`、`invitee_label`、`status`、`reward_status`、`reward_points` | `invitee_user_id` UNIQUE（一人一邀请关系）；索引 `(inviter_id, created_at)` | `inviter_id CASCADE`；`invitee_user_id → uc_users.id (SET NULL)` |

### 4.2 迁移与执行方式

- **迁移文件**：`hairbee/services/api/migrations/uc/0005_user_center.sql`（PostgreSQL 方言，全部 `CREATE TABLE IF NOT EXISTS` 与 `CREATE INDEX IF NOT EXISTS`）。已由自动化测试验证：不含 `DROP`、`TRUNCATE`、`ALTER TABLE`、`DELETE` 等破坏性语句，22 张表齐全，所有 `REFERENCES` 仅指向 `uc_` 表。
- **应用启动初始化**：`UCDatabase.init_schema()` 使用 `Base.metadata.create_all` 增量创建不存在的表；在 PostgreSQL 下尝试幂等执行 `CREATE EXTENSION IF NOT EXISTS vector`（失败仅记录 warning，因为个人中心表不使用向量列，pgvector 由基础任务统一管理）。
- **未执行的破坏性操作**：未删除已有表、未重置共享数据库、未修改既有表字段、未执行任何数据迁移覆盖。
- **字段类型**：全部使用跨数据库通用 SQLAlchemy 类型（`String`、`Integer`、`Boolean`、`Date`、`DateTime`、`JSON`、`Text`），无 PostgreSQL 专属枚举类型。

---

## 5. API 接口清单

完整请求/响应字段与示例见 `docs/api/05-user-center-api.md`。下表覆盖**全部 44 个接口**（43 个业务/认证接口 + 1 个健康检查）。

通用规则：
- 认证列「是」表示要求 `Authorization: Bearer <token>`，并且按当前 `user_id` 校验数据归属；「否」表示匿名可访问。
- 未认证统一 **401**（`AUTH_REQUIRED` / `TOKEN_INVALID` / `TOKEN_EXPIRED`）；参数不合法 **422**（`VALIDATION_ERROR`），以下「异常」列仅列额外业务异常。

| # | 方法 | 接口地址 | 认证 | 输入参数 | 输出结构（2xx） | 主要异常状态 / code |
|---|---|---|---|---|---|---|
| 1 | GET | `/api/v1/health` | 否 | 无 | `{ status, service, version }` | — |
| 2 | POST | `/api/v1/auth/register` | 否 | body `username,password,nickname?,invite_code?,agreed` | 201 `AuthPayload{access_token,token_type,expires_at,expires_in,user}` | 400 `CONSENT_REQUIRED/INVALID_INVITE_CODE`；409 `USERNAME_TAKEN` |
| 3 | POST | `/api/v1/auth/login` | 否 | body `username`（用户名或手机号）`,`password` | 200 `AuthPayload` | 401 `INVALID_CREDENTIALS`；403 `ACCOUNT_DISABLED` |
| 4 | POST | `/api/v1/auth/logout` | 是 | Header Token | `{message}`（吊销当前会话） | — |
| 5 | GET | `/api/v1/auth/me` | 是 | Header Token | `{user: UserPublic}` | — |
| 6 | GET | `/api/v1/user-center/overview` | 是 | 无 | `Overview`（user、stats 7 项、plan、checkin、membership、rewards、integrations） | — |
| 7 | GET | `/api/v1/user-center/profile` | 是 | 无 | `{user: UserPublic}` | — |
| 8 | PATCH | `/api/v1/user-center/profile` | 是 | body 可选 `nickname,avatar,gender,birthday,hair_type,scalp_type,bio` | `{message,user}` | 400 `INVALID_BIRTHDAY/INVALID_PROFILE_FIELD` |
| 9 | POST | `/api/v1/user-center/phone/send-code` | 是 | body `phone` | `{message,phone_masked,expires_in,resend_after,configured,provider,mode,dev_code}` | 400 `PHONE_UNCHANGED`；409 `PHONE_ALREADY_BOUND`；429 `SMS_RATE_LIMITED`；503 `SMS_PROVIDER_NOT_CONFIGURED` |
| 10 | POST | `/api/v1/user-center/phone/bind` | 是 | body `phone,code` | `{message,user}` | 400 `CODE_NOT_FOUND/CODE_EXPIRED/INVALID_VERIFICATION_CODE`；409 `PHONE_ALREADY_BOUND`；429 `CODE_ATTEMPTS_EXCEEDED` |
| 11 | GET | `/api/v1/user-center/favorites` | 是 | query `item_type?` | `{items: Favorite[],total}` | 400 `INVALID_FAVORITE_TYPE` |
| 12 | POST | `/api/v1/user-center/favorites` | 是 | body `item_type,item_id,title,subtitle?,meta?` | 201 `{message,favorite}` | 409 `ALREADY_FAVORITED` |
| 13 | DELETE | `/api/v1/user-center/favorites/{favorite_id}` | 是 | path `favorite_id` | `{message,deleted_id}` | 404 `FAVORITE_NOT_FOUND` |
| 14 | GET | `/api/v1/user-center/reports` | 是 | 无 | `{items: ReportSummary[],total}` | — |
| 15 | GET | `/api/v1/user-center/reports/compare` | 是 | query `base_id?,target_id?` | `{base,target,days_between,overall,metrics[6],insights[]}` | 400 `COMPARE_PARAMS_INCOMPLETE/NEED_TWO_REPORTS/SAME_REPORT`；404 `REPORT_NOT_FOUND` |
| 16 | GET | `/api/v1/user-center/reports/{report_id}` | 是 | path `report_id` | `{report: ReportDetail}` | 404 `REPORT_NOT_FOUND` |
| 17 | GET | `/api/v1/user-center/hair-trends` | 是 | query `metric?`（overall 或 6 项指标） | `TrendPayload`（points、delta、average、best、worst、direction、available_metrics） | 400 `INVALID_METRIC` |
| 18 | GET | `/api/v1/user-center/points` | 是 | 无 | `{balance,total_earned,total_spent,updated_at,entries[],rules[]}` | — |
| 19 | GET | `/api/v1/user-center/coupons` | 是 | 无 | `{my_coupons[],usable_count,available_templates[],payment}` | — |
| 20 | POST | `/api/v1/user-center/coupons/{template_id}/claim` | 是 | path `template_id` | 201 `{message,coupon}` | 404 `COUPON_NOT_FOUND`；409 `COUPON_ALREADY_CLAIMED/COUPON_SOLD_OUT` |
| 21 | GET | `/api/v1/user-center/plans` | 是 | 无 | `{today,active_plan: PlanDetail\|null,history[]}` | — |
| 22 | POST | `/api/v1/user-center/plans` | 是 | body `title,goal` | 201 `{message,plan: PlanDetail}`（含 21 天 `days`） | 409 `ACTIVE_PLAN_EXISTS` |
| 23 | GET | `/api/v1/user-center/plans/{plan_id}` | 是 | path `plan_id` | `{plan: PlanDetail}` | 404 `PLAN_NOT_FOUND` |
| 24 | GET | `/api/v1/user-center/checkins/today` | 是 | 无 | `{today,checked_in,checkin,current_streak,base_points,plan,rewards,claimable_milestones}` | — |
| 25 | POST | `/api/v1/user-center/checkins` | 是 | body `note?` | 201 `{message,today,checkin,points_awarded,points_balance,current_streak,newly_claimable_milestones,rewards,plan}` | 409 `ALREADY_CHECKED_IN` |
| 26 | GET | `/api/v1/user-center/checkins/calendar` | 是 | query `year?,month?` | `{year,month,today,first_weekday,days[],checked_days,total_points}` | 422 参数越界（service 内另有 400 `INVALID_MONTH`） |
| 27 | GET | `/api/v1/user-center/checkins/rewards` | 是 | 无 | `{current_streak,claimed_points_total,claimable_points_total,tiers[4],rule}` | — |
| 28 | POST | `/api/v1/user-center/checkins/rewards/claim` | 是 | body `milestone`（3/7/14/21） | 200 `{message,milestone,points_awarded,points_balance,rewards}` | 400 `INVALID_MILESTONE`；409 `STREAK_NOT_REACHED/REWARD_ALREADY_CLAIMED` |
| 29 | GET | `/api/v1/user-center/membership` | 是 | 无 | `{current,plans[],payment}` | — |
| 30 | POST | `/api/v1/user-center/membership/subscribe` | 是 | body `plan_code` | 未接入，不返回成功；固定 503 | 404 `MEMBERSHIP_PLAN_NOT_FOUND`；**503 `PAYMENT_NOT_CONFIGURED`** |
| 31 | GET | `/api/v1/user-center/invites` | 是 | 无 | `{invite_code,invite_count,registered_count,records[],reward}` | — |
| 32 | POST | `/api/v1/user-center/invites/claim` | 是 | 无 | 未接入，不发放奖励；固定 503 | **503 `INVITE_REWARD_NOT_CONFIGURED`** |
| 33 | GET | `/api/v1/user-center/notifications` | 是 | query `filter?=all\|unread` | `{items[],total,unread_count,filter}` | 400 `INVALID_FILTER` |
| 34 | POST | `/api/v1/user-center/notifications/read-all` | 是 | 无 | `{message,updated,unread_count:0}` | — |
| 35 | POST | `/api/v1/user-center/notifications/{notification_id}/read` | 是 | path `notification_id` | `{message,notification,unread_count}` | 404 `NOTIFICATION_NOT_FOUND` |
| 36 | GET | `/api/v1/user-center/feedback` | 是 | 无 | `{items[],total,categories[]}` | — |
| 37 | POST | `/api/v1/user-center/feedback` | 是 | body `category,content,contact?` | 201 `{message,feedback}` | 422（内容 <10 字等） |
| 38 | GET | `/api/v1/user-center/privacy/consents` | 是 | 无 | `{items[5],granted_count,required_granted}` | — |
| 39 | PUT | `/api/v1/user-center/privacy/consents/{consent_type}` | 是 | path `consent_type`；body `granted` | `{message,consent,summary}` | 404 `CONSENT_TYPE_NOT_FOUND`；409 `REQUIRED_CONSENT` |
| 40 | GET | `/api/v1/user-center/privacy/data-summary` | 是 | 无 | `{items[5],plans_count,all_count,note}` | — |
| 41 | POST | `/api/v1/user-center/privacy/data-deletion` | 是 | body `scopes[]` | `{message,request_id,scopes,deleted_counts,completed_at}` | 422（空数组或非法 scope） |
| 42 | POST | `/api/v1/user-center/account/delete` | 是 | body `password,confirmation` | `{message,request_id,deleted_counts,completed_at}`（令牌失效） | 400 `INVALID_PASSWORD/CONFIRMATION_MISMATCH` |
| 43 | GET | `/api/v1/user-center/integrations/status` | 是 | 无 | `{integrations:{wechat,payment,invite_reward,sms}}` | — |
| 44 | POST | `/api/v1/user-center/integrations/wechat/bind` | 是 | 无 | 未接入，固定 503 | **503 `WECHAT_NOT_CONFIGURED`** |

---

## 6. 新增依赖及版本

### 后端（本任务向 `.venv` 新增安装的三方包：0 个）

复用当前工作区已有 `.venv` 依赖，未执行 `pip install` 变更共享 Python 环境。为便于独立复现，提供 `services/api/requirements-user-center.txt`，版本如下：

| 包 | 版本 | 用途 |
|---|---|---|
| `fastapi` | `0.168.4` | API 路由与 OpenAPI |
| `uvicorn` | `0.58.0` | ASGI 服务 |
| `SQLAlchemy` | `2.1.10` | ORM 与增量 DDL（离线生成迁移也使用该方言） |
| `pydantic` | `2.14.4` | 请求参数校验 |
| `pydantic-settings` | `2.16.4` | 复用项目 `Settings` 读取全局配置 |
| `psycopg[binary]` | `3.3.10` | PostgreSQL 驱动（`postgresql+psycopg://`） |
| `httpx` | `0.29.0` | FastAPI `TestClient` 测试客户端 |
| `pytest` | `9.2.0` | 后端测试运行器 |

密码哈希与 JWT 使用 Python 标准库 `hashlib` / `hmac` / `secrets` / `base64` 实现，**未新增 PyJWT、passlib、bcrypt 等包**。

### 前端（仅安装在 `hairbee/apps/web/node_modules`，未改动根目录 `package.json`）

运行时 dependencies：
- `vue` `3.5.48`
- `vue-router` `4.6.4`

开发依赖 devDependencies（精确安装版本）：
- `@vitejs/plugin-vue` `6.0.4`
- `vite` `7.3.1`
- `typescript` `5.9.3`
- `vue-tsc` `3.2.7`
- `vitest` `4.0.18`
- `jsdom` `27.4.0`
- `@vue/test-utils` `2.4.6`（当前备用组件测试依赖，已安装未在现有单测中直接引用）
- `@playwright/test` `1.66.1`（驱动本机 Microsoft Edge，无需下载浏览器）

完整锁定版本见 `hairbee/apps/web/package-lock.json`。

---

## 7. 环境变量清单

配置类位于 `app/user_center/config.py`，全部使用 `UC_` 前缀，避免与其他任务冲突。示例见 `hairbee/services/api/.env.user-center.example`。

| 环境变量 | 默认值 | 说明 |
|---|---|---|
| `UC_DATABASE_URL` | 未设置时读取全局 `DATABASE_URL` | 个人中心独立数据库地址。生产/联调：`postgresql+psycopg://user:pass@host:5432/db`；本地隔离测试/演示可用 `sqlite:///...`。优先级高于全局 `DATABASE_URL` |
| `DATABASE_URL`（全局只读回退） | 项目 `Settings` 中的值（当前配置为 `postgresql+psycopg://hairbee:...@127.0.0.1:5432/hairbee`） | 仅当 `UC_DATABASE_URL` 未设置时使用；本任务未修改 `app/config.py` |
| `UC_ENV` | `development` | `production` / `prod` 时启用生产约束：禁用演示手机号回显、默认不初始化演示数据、强制校验 JWT 密钥 |
| `UC_JWT_SECRET` | 开发默认值（仅供 development） | HS256 签名密钥；生产必须配置至少 32 位高强度随机值，且不能为默认值或 `change-me*` |
| `UC_TOKEN_TTL_SECONDS` | `604800`（7 天） | 访问令牌有效期（秒，最小 60） |
| `UC_SMS_PROVIDER` | `local` | `local` 为开发适配器；设为其他未实现值（如 `aliyun`/`tencent`）会明确返回 503 `SMS_PROVIDER_NOT_CONFIGURED` |
| `UC_SMS_CODE_TTL_SECONDS` | `300` | 验证码有效期（秒） |
| `UC_SMS_RESEND_SECONDS` | `60` | 重发验证码冷却时间（秒） |
| `UC_SMS_MAX_ATTEMPTS` | `5` | 单个验证码最大错误尝试次数 |
| `UC_SEED_DEMO` | development 为 `1`，production 为 `0` | 是否写入演示账号与参考数据；设为 `0/false/no/off` 关闭演示数据（参考券与会员方案仍初始化） |
| `PORT` | `8000` | 仅在使用 `python -m app.main` 直接运行时读取；使用 `scripts/run_user_center.py` 或 uvicorn CLI 时用 `--port` 指定 |

前端环境变量：无必需项。请求路径固定为相对路径 `/api/v1`；通过 FastAPI 托管 `dist` 时同源访问；开发模式 `npm run dev`（5173 端口）由 `vite.config.ts` 把 `/api` 代理到 `http://127.0.0.1:8000`。

外部服务凭据（微信 AppID/AppSecret、支付商户号与密钥、邀请奖励通道凭据）：第五阶段未读取、未接入这些环境变量，不会因设置了变量就假装服务已接入。

---

## 8. 与其他模块的依赖关系

| 相关阶段 / 模块 | 依赖关系与当前边界 | 第六阶段合并动作 |
|---|---|---|
| **第一阶段 `01-foundation`**（数据库、PG/pgvector、Redis、统一鉴权） | 本模块表复用 `app.models.Base`；默认生产数据库读取 `DATABASE_URL` 并支持 `UC_DATABASE_URL` 独立指定。鉴权为第五阶段自带 `uc_users` + JWT + `uc_tokens`，未绑定第一阶段的 `users` 表或 Redis 会话；本模块当前不使用 Redis | 若第一阶段已有统一 `users` 与认证接口，需在 `deps.py` 的 `require_auth` 做一层适配（解析统一令牌拿到 `user_id`），并把业务外键从 `uc_users` 映射到统一用户 ID（服务层均已参数化 `user_id`）。PostgreSQL 迁移执行 `0005_user_center.sql` |
| **第二阶段 `02-frontend`**（根目录 `src/` 的 Vue3+Vite 前端） | 本任务未修改根目录前端。任务 2 在 `docs/handover/02-frontend.md` 第 5.2 节已记录向本模块 `/api/v1/user-center/*` 的路径映射建议，但两边令牌键、页面路由和局部 DTO 不同 | 见第 13 节「前端与 API 合并映射表」。建议保留根前端的统一壳与 `fxm:token`，将本模块视图/接口挂到统一用户中心路由；通知中存储的 `link` 需同步映射 |
| **第三阶段 `03-ai-agents`**（`analyses` / `reports` 分析报告） | 当前 `Analysis` 模型无 `user_id`（匿名分析会话），`reports` 表与本模块 `uc_reports` 分开。第五阶段「我的报告 / 对比 / 趋势」真实读写 `uc_reports`（演示账号预置 4 条真实数据库记录；新注册用户初始为 0 条报告，UI 展示空态） | 合并时建立「分析完成 → 用户报告快照」桥接：在分析完成且绑定 `user_id` 后向 `uc_reports` 幂等写入（建议后续迁移为 `(user_id, source_ref)` 加唯一约束），将第三阶段指标映射为本模块 6 项分数（0–100）或按最终指标口径调整 `REPORT_METRICS` |
| **第四阶段 `04-recommendation`**（商品、推荐与收藏 ID） | 本模块收藏是通用 `(item_type, item_id, title, subtitle)` 收藏表，支持 `tip/product/article`；与推荐商品 ID（UUID / `product_uid`）未做硬外键 | 合并时将商品收藏映射为 `item_type="product", item_id=<统一商品ID>`，或在 `httpAdapter` 中按商品 ID 查询现有收藏记录后调用 `POST/DELETE /user-center/favorites`。优惠券 `FULL99/FULL199` 的门槛仅用于展示，实际核销依赖支付/订单模块 |
| **外部服务（微信 / 支付 / 邀请奖励 / 短信）** | 前三项明确未配置；短信仅本地开发适配器 | 接入真实提供方时实现对应适配器并替换 `integrations.py` 的状态来源与 `sms.py` 的发送实现，不能删除未配置保护逻辑后伪造结果 |

---

## 9. 模拟数据所在位置

严格区分「数据库演示种子数据」「内容模板」和「外部服务未配置状态」。正式业务页面组件中**没有硬编码的用户数字或模拟接口响应**。

| 数据类别 | 文件位置 | 性质与隔离方式 |
|---|---|---|
| 演示用户与业务数据种子 | `hairbee/services/api/app/user_center/seed_service.py` | 真实写入数据库的行：`demo`（密码 `Hairbee@2026`，手机 `13800000001`，固定邀请码 `HAIRBEE8`）、`xiaoman`（密码同，`13800000002`）、4 份报告、5 天打卡与 1 个进行中计划、125 蜜豆初始流水、2 张卡券、`plus` 会员（`source="seed_demo"`）、邀请记录、通知、1 条已回复反馈与部分已开启授权。每次重启幂等检查，不重复插入。**正式上线/第六阶段生产环境应设置 `UC_SEED_DEMO=0`。** |
| 参考数据种子 | `seed_service.py` 中 `COUPON_SEED`、`MEMBERSHIP_SEED` | 真实写入 `uc_coupon_templates` 与 `uc_membership_plans` 的 3 张券模板、3 档会员方案；新用户注册礼由 `_grant_welcome_coupon` 在事务内扣库存发放 |
| 精选收藏内容目录（用于「添加收藏」弹窗） | `apps/web/src/views/FavoritesView.vue` 中的 `CATALOG` 数组（6 项护理贴士/好物/文章） | 内容模板（非用户数据）；用户点击「收藏」后才真实写入 `uc_favorites`，未收藏的不会计入收藏数 |
| 21 天任务内容模板 | `app/user_center/constants.py` 中 `PLAN_TASK_TEMPLATE` | 创建计划时展开写入 `uc_care_tasks` 21 行；之后计划进度、打卡与任务状态全部查询数据库 |
| 隐私政策/协议文案与版本元数据 | `constants.py` 中 `CONSENT_DEFS`；登录页弹窗摘要位于 `LoginView.vue` 的 `openDoc()` | 政策文本与当前版本号；用户是否授权持久化在 `uc_privacy_consents` |
| 外部服务未配置状态 | `app/user_center/integrations.py` | **不是模拟成功数据**，而是真实反映当前未接入状态：`configured=false, status="unconfigured"` |
| 自动化测试临时数据 | `services/api/tests/test_user_center.py`（pytest `tmp_path` 下独立 SQLite 文件）与 `apps/web/tests/e2e/serve.mjs`（`data/e2e_user_center.db`） | 仅测试进程使用；E2E 每次启动前删除并重建独立测试库，不污染演示数据库或共享数据库 |

---

## 10. 已知问题

1. **微信服务、支付服务、邀请奖励服务未接入**：按要求展示 `configured=false` / `status="unconfigured"`，对应写接口固定返回 503。这是明确设计状态，不是静默失败。
2. **真实短信通道未接入**：当前仅 `local` 开发短信适配器（验证码以 `dev_code` 返回给非生产前端，便于真实完成绑定流程测试）。若部署到生产且未接入短信厂商，发送验证码接口会明确返回 503 `SMS_PROVIDER_NOT_CONFIGURED`，而不是伪装已发短信。
3. **与第三/四阶段分析报告数据尚未自动连通**：由于第三阶段 `Analysis` 当前无 `user_id`（匿名任务），本模块「我的报告」读取独立的 `uc_reports` 表。种子演示账号有 4 份报告可直接验证对比/趋势；新注册用户初始报告为 0 份（对比页提示需 2 份、趋势页提示暂无数据）。第六阶段需实现第 8、13 节所述桥接器后，用户完成一次真实 AI 分析才会自动出现在「我的报告」。
4. **前端技术栈形态差异**：本模块交付的前端是 `Vue 3 + TypeScript + Vite` 的移动端 Web（H5）工程，路由使用 `vue-router`，**未使用 uni-app 的 `pages.json` / `uni.*` 运行时**。当前共享工作区第二阶段前端（根 `package.json`、`src/router.ts`）同样采用 Vue3 + Vite + vue-router，因此本阶段保持同构 H5 便于第六阶段合并；若最终产物必须编译微信小程序，需要将页面路由跳转与存储 API 迁移到 uni-app 适配层。
5. **运行与 Git 环境隔离约定**：工作区根 Git 仓库当前分支为 `feature/02-frontend`（第二阶段），已有该阶段提交 `4eb6d53`、`bbbdd40`。该分支的 `.gitignore` 明确写入 `hairbee/` 与 `worktrees/` 为「并行任务隔离目录」。因此本任务放在 `hairbee/` 下的源码与迁移文件属于按并行约定隔离的磁盘交付物，被当前 `.gitignore` 忽略；交接文档 `docs/handover/05-user-center.md` 与 `docs/api/05-user-center-api.md` 为未跟踪文件。本任务未修改 `.gitignore`、未切换分支、未向 `feature/02-frontend` 提交任何内容。
6. **PostgreSQL 实库联调未在本机完成**：共享 `127.0.0.1:5432` PostgreSQL 返回 `password authentication failed for user "hairbee"`，且工作区路径包含中文与空格，另一任务在该路径下执行 `initdb` 临时集群时报 `invalid byte sequence for encoding "UTF8"`。因此本模块自动化测试在开启外键的独立 SQLite 文件上完整跑通，并额外离线生成及校验了 PostgreSQL DDL；未对共享 PG 做任何重置或写库。
7. 前端全页截图中长截图工具会把 `position: fixed` 的底部导航绘制在视口初始位置（截图中部附近），这是浏览器 fullPage 截图对 fixed 元素的固有表现；已通过视口截图与坐标断言确认实际页面中导航固定在底部（`y=864, height=68` 于 430×932 视口）。

---

## 11. 尚未完成功能

以下为跨模块整合或外部提供方接入工作，按并行开发隔离要求留待第六阶段或外部服务配置完成后实施，本阶段未伪造完成：

- **微信绑定 / 微信登录**：等待微信开放平台或公众号凭据与回调域名配置；当前接口与按钮明确提示未配置。
- **会员购买、续费、优惠券下单核销**：等待订单与支付商户服务接入；当前不会生成订单、扣款或核销卡券。
- **邀请奖励发放 / 提现 / 积分奖励**：等待邀请奖励规则与发放服务接入；当前邀请关系真实记录，但奖励金额与发放积分均为 0 / 未配置。
- **真实短信网关接入（阿里云/腾讯云等）**：需实现对应 `SmsAdapter` 并配置凭据；绑定与校验主流程已完成。
- **第三阶段报告到 `uc_reports` 的用户级自动投影、第四阶段商品收藏 ID 对齐**：依赖跨模块用户身份与分析产物关联，留待第六阶段统一合并。
- **合并进第二阶段的统一用户前端工程与 uni-app 端编译适配**：保留独立工作成果，未覆盖根目录 `src/`。

---

## 12. 实际测试结果

### 12.1 后端自动化测试（`pytest`）

命令（工作目录 `hairbee/services/api`）：

```bash
../../.venv/Scripts/python.exe -m pytest tests/test_user_center.py -q --tb=short
```

**结果：`24 passed`，退出码 0（耗时约 15–22 秒）。**  
非失败警告：Starlette `TestClient` 对 `httpx` 的弃用提示、环境已安装的 `pytest-asyncio` 默认 loop scope 配置提示；不影响测试结果。

覆盖明细：
1. **全接口鉴权**：遍历 40 个受保护接口路径（含 GET/POST/PATCH/PUT/DELETE）不带令牌请求，全部返回 401。
2. **令牌安全**：伪造令牌、篡改签名、退出登录后旧令牌、注销后令牌均返回 401；生产默认/短 JWT 密钥拒绝启动。
3. **注册/登录**：密码强度、未同意协议、无效邀请码、重复用户名、手机号登录、错误密码、邀请码大小写不敏感与邀请记录生成。
4. **资料与手机**：资料更新/持久化/清空生日/非法值；手机重发限流、占用号码冲突、错误码次数递减、正确绑定、验证码一次性消费、手机号登录、生产未配置短信适配器返回 503。
5. **收藏**：新增、重复收藏 409、类型筛选、非法类型 400、跨用户删除 404、首页收藏数同步增减。
6. **报告与趋势**：列表顺序、详情 6 指标、默认与指定 ID 对比、同报告/单参数/少于两份错误、跨用户对比 404、6 项指标趋势与平均/极值计算、空报告趋势。
7. **计划与打卡**：同日先打卡后建计划自动关联第 1 天、同时只允许 1 个活动计划、同日重复打卡 409 且积分不变、21 格任务生成、日历翻月与非法月份、21 天连续打卡后计划状态 `completed` 且可开启新一期。
8. **积分与奖励防重**：
   - 顺序重复领取 3 天档：第一次 200（+10），第二次 409 `REWARD_ALREADY_CLAIMED`，余额、流水与领取表数量均只增加一次。
   - **真实并发领取**：`ThreadPoolExecutor(2)` + `threading.Barrier` 两个线程同时领取同一 7 天档，结果严格为 `["ok", "REWARD_ALREADY_CLAIMED"]` 排序等价组合，最终积分 `155`、奖励领取记录 1 条、奖励积分流水 1 条。
9. **优惠券与未配置服务**：新客券自动发放、领券中心领取、库存减 1、重复领取 409、库存不足分支逻辑、支付未配置不改变会员状态、邀请奖励未配置不发积分、微信绑定 503、首页 `integrations` 状态同步。
10. **通知与反馈**：单条已读、重复已读幂等、全读、未读筛选、跨用户标记已读 404、通知未读数实时反映；反馈字数与分类校验、提交后列表与确认通知生成、用户间反馈隔离。
11. **隐私、数据删除与账号注销**：必需协议不可撤回 409、可选授权开关持久化；数据删除按选择仅删除本用户目标数据（取消/子集/全量/保留积分券）；账号注销密码与确认词校验、全部子表数据清理、旧账号无法登录、邀请记录匿名化、注销审计无 `user_id` 字段。
12. **初始化与迁移安全**：种子幂等不重复写入；22 张 PostgreSQL 迁移表完整、无破坏性 SQL、无跨模块外键。

### 12.2 前端单元测试与类型检查 / 构建

命令（工作目录 `hairbee/apps/web`）：

```bash
npm test
npm run build
```

- **Vitest**：`Test Files 2 passed (2)`，`Tests 8 passed (8)`。覆盖 API 客户端 Token 注入、401 清理会话与回调、503 保留未配置 code/details 不登出、登录接口 401 不触发退出，以及金额/日期/跨月/评分色调工具函数。
- **`npm run build`**：`vue-tsc --noEmit` 严格类型检查通过，`vite build` 成功（22 个视图按路由分包），输出到 `apps/web/dist`。

### 12.3 真实浏览器 E2E（Microsoft Edge + Playwright）

运行方式：

```bash
# 自动启动独立服务（127.0.0.1:8137）并重建隔离数据库 data/e2e_user_center.db
npx playwright test
```

**最终结果：`9 passed (3.1m)`，0 failed，使用本机 Microsoft Edge（`channel: msedge`），视口 `430 × 932`（最终代码构建后完整重跑）。**

9 个用例与逐项覆盖内容：

| 用例 | 结果 | 逐项点击 / 断言内容 |
|---|---|---|
| 01 登录页与注册 | PASS | 未登录访问 `/reports` 自动跳登录；隐私政策与用户协议弹窗打开/两种关闭按钮；未勾选协议校验；填写注册 → 跳回原 `/reports` → 首页数字实时为 0/0/100/1、未读角标 1、免费用户卡 |
| 01b 演示登录 | PASS | 错误密码显示错误提示；「一键填入演示账号」按钮填入正确凭据 → 登录成功 → 报告数 4 |
| 02 全入口覆盖 | PASS | **逐项点击首页 39 处入口并校验目标 URL / 页面标题**：铃铛（含角标）、头像、昵称、会员条（4 处），计划卡 CTA、日历入口、连续奖励入口、趋势链接（4 处）；4 张统计卡；19 个菜单入口（计划、打卡、日历、奖励、对比、趋势、收藏、报告、积分、卡券、会员、资料、手机、邀请、通知、反馈、隐私、数据删除、注销）；4 处未配置入口（3 个外部服务卡 + 微信绑定，均弹出真实未配置说明并关闭弹窗）；4 个底部导航项（4+4+4+19+4+4=39） |
| 03 资料/手机/反馈/通知 | PASS | 头像 6 选 1、性别、日期、发质、头皮、简介修改并保存、恢复原值、刷新持久化；手机非法号提示、获取本地验证码、错误码尝试、填入验证码、绑定与脱敏号码回显、刷新持久化（手机号密码登录已由后端测试覆盖）；反馈过短错误、分类选择、提交、刷新持久化；通知单条点击已读、未读筛选、全部已读、切回全部 |
| 03b 隐私/空态/支付未配置 | PASS | 可选授权开启/刷新持久化/关闭、必需授权撤回被服务端拒绝并保持已开启；隐私页两个跳转入口；无报告时报告空态、对比页与「查看我的报告」按钮、趋势指标切换与空态按钮；免费会员页购买按钮 → 支付未配置弹窗、支付横幅弹窗、会员状态不变 |
| 04 打卡/计划/日历/奖励/积分/收藏 | PASS | 备注输入与打卡提交、状态与连续天数更新、刷新持久化、重复打卡按钮消失；创建计划（目标卡片切换联动名称、自定义名称、提交）、刷新按钮、21 格数量断言、点击第 1 天与第 2 天弹窗详情（含打卡备注与状态）、计划页打卡按钮、日历按钮；日历今日点击详情、上一月/下一月/回到本月、未来日期详情、「去打卡」「连续奖励」按钮；奖励未达档位按钮禁用；积分余额 105 与流水计数与两个跳转按钮；收藏空态添加、连加两项、分类筛选、逐项删除至空、空态内「去添加第一条收藏」按钮再次添加 |
| 05 演示账号全业务 | PASS | 报告列表/详情/6 指标/建议、详情去趋势、趋势切指标（综合 +13、头皮 +21、水润 +16）、历史记录跳转详情、详情对比；对比交换按钮、同报告错误、重选有效报告开始对比、跳趋势按钮；演示账号打卡（5→6 天）→ 奖励页领取 3 天档（+10）→ 按钮变已领取禁用、刷新仍已领取、跳日历/计划按钮；积分 140 与流水顺序；卡券切中心/领取 FULL199/库存与卡包变 3/「去使用」支付未配置弹窗；会员购买 pro 弹未配置且会员不变；邀请复制邀请码（剪贴板精确等于 HAIRBEE8）与复制邀请文案（含链接）与领取奖励未配置弹窗；通知已读、全读、未读空态、从通知弹窗「前往查看」跳报告页；反馈新增；退出登录「再想想」取消与「确认退出」成功、清 Token、再访问首页被重定向 |
| 06 数据删除 | PASS | 准备多类数据并核对实时预览数量（报告 0/收藏 1/打卡 1/通知 3/反馈 1）；勾选/取消勾选/按钮禁用；选择三类 → 删除 → 确认弹窗「取消」不删除；再次确认删除 → 回执包含 `favorites:1, feedback:1, plans:1` 且对应计数归 0、未选通知仍 3；全选删除剩余 → 全部类别归 0 且刷新保持；首页收藏 0、积分 105 保留、券 1 保留、可重新建计划 |
| 07 账号注销 | PASS | 未勾选确认、未输对确认词错误；进入最终确认弹窗后「再想想」取消；错误密码服务端 400 拒绝；正确密码最终确认 → 成功结果页 → 本地 Token 清空 → 返回登录页 → 旧账号密码登录失败；邀请人邀请记录中该用户变为「已注销用户」且「奖励未配置」，演示账号自身数据不受影响 |

补充检查：曾使用 Playwright 对演示账号连续访问全部 19 个个人中心子页面并截图（保存在 `hairbee/apps/web/tests/e2e/artifacts/`），全程 `pageerror` 与 `console.error` 数组为空。

---

## 13. 后续合并注意事项

### 13.1 后端路由与入口合并

1. **不要直接用本文件覆盖第六阶段统一入口**：`hairbee/services/api/app/main.py` 当前只挂了第五阶段路由。合并时请保留统一 FastAPI app，将以下导入与挂载合并进去（统一前缀 `/api/v1`）：
   ```python
   from app.user_center.router import auth_router as uc_auth_router, uc_router
   app.include_router(uc_auth_router, prefix="/api/v1")
   app.include_router(uc_router, prefix="/api/v1")
   ```
   并确保启动建表或执行 SQL 迁移前已导入 `app.user_center.models`（使其表注册进 `Base.metadata`）。
2. **统一 `/api/v1/auth` 冲突检查**：若第一阶段或其他任务也提供 `/api/v1/auth/login` 等路径，同一个 FastAPI app 中重复相同方法+路径会产生路由遮蔽。第六阶段必须选定唯一认证入口：保留本模块 `uc_users` 认证，或在 `app/user_center/deps.py` 的 `require_auth` 中改为调用统一鉴权并映射出 `UCUser`（服务层只使用 `ctx.user` 与 `ctx.user_id`，适配成本低）。
3. **数据库迁移顺序**：先在 PostgreSQL 执行 `services/api/migrations/uc/0005_user_center.sql`，或确认 `Base.metadata` 已包含 `uc_` 表后启动。外键只引用 `uc_` 表，可在任意业务表之后独立建表；不要删除旧表或重置数据库。若增加 `(user_id, source_ref)` 幂等约束，请新建 `0006` 迁移而不是修改已执行的 `0005`。
4. **统一异常包装**：本模块业务错误使用 `{"error":{code,message,details}}`。若统一响应包装为 `{code,data,message}` 或 HTTP `detail`，请在全局 exception handler 或 BFF 层做一致映射，并同步调整前端 `src/api/http.ts` 解析逻辑。

### 13.2 与第二阶段前端（根目录 `src/`）的接口与路由映射

任务 2 在 `docs/handover/02-frontend.md` 第 5.2 节已经列出了初步映射，本表补充**真实返回字段与已验证的 DTO 差异**：

| 任务 2 前端方法 / 暂定路径 | 本阶段真实接口（前缀均为 `/api/v1`） | 合并映射要点 |
|---|---|---|
| 登录/Token 存储 `fxm:token` | `POST /auth/login`、`POST /auth/register` | 响应字段是 `access_token`，User 字段为 `nickname` 等。本模块前端使用 `hairbee_uc_token`；合并后统一成一个 localStorage 键，建议沿用 `fxm:token` |
| `getProfileOverview` → `/profile/overview` | `GET /user-center/overview` | `user` 直接对应；`stats.points_balance → beans`；`stats.coupons_usable → coupons` 或卡券数量字段；`membership` 对应 `member`；未读数取 `stats.unread_notifications` |
| `getCheckinOverview` → `/checkins/today` | `GET /user-center/checkins/today` | 本模块返回 `checked_in,current_streak,checkin,plan,rewards`；若保留任务 2 `CheckinOverview`，需在适配器转换 |
| `checkIn` → `POST /checkins` | `POST /user-center/checkins`（body `{note:""}`） | 本模块返回 `points_awarded` 与 `points_balance`（可映射为 `rewardPoints`、`beans`）；重复打卡返回 **409 `ALREADY_CHECKED_IN`** |
| `updatePhone` → `POST /user/phone` | `POST /user-center/phone/send-code` + `POST /user-center/phone/bind` | **必须两步**：先请求验证码（开发环境回显 `dev_code`），再提交 `{phone, code}`；单步只传 `phone` 会被拒绝（400 `CODE_NOT_FOUND` 或 422） |
| `toggleFavorite` → `POST /favorites/{productId}/toggle` | `POST /user-center/favorites`、`DELETE /user-center/favorites/{favorite_id}`、`GET /user-center/favorites` | 取消收藏需要本表的 `favorite.id`，不是商品 `productId`；适配器需先查列表匹配 `item_id` 获取收藏 ID |
| `listReports` → `/reports` | `GET /user-center/reports` | 返回 `{items, total}`，没有 `stats` 字段；`items` 使用 `overall_score`（不是任务 2 的画像四维 DTO） |
| `getReport` → `/reports/{id}` | `GET /user-center/reports/{report_id}` | 返回 `{report: ReportDetail}`（`metrics` 为 6 项分数，`recommendations` 为标题+内容数组），需与第三阶段报告 UI 的 DTO 适配 |
| `claimCoupon` → `POST /coupons/{id}/claim` | `POST /user-center/coupons/{template_id}/claim` | 返回 `{message, coupon}`，**不返回 `beans`、也不消耗蜜豆**；本阶段优惠券通过库存领取而非积分兑换。若合并后采用积分换券，需另建明确规则，不能改字段名假装兼容 |

### 13.3 前端路由与组件合并注意事项

- 任务 2 根前端已有路由：`/home`、`/products`、`/product/:id`、`/ingredients`、`/detect/*`、`/report`、`/advisor`、`/profile`、`/checkin`、`/history`。
- 本模块独立路由：`/`、`/login`、`/profile`（资料编辑）、`/checkin`、`/plan`、`/reports`、`/compare`、`/trends` 等。
- **路径冲突点**：`/profile`（任务 2 是个人中心首页，本模块是个人资料编辑）与 `/checkin` 同名。建议合并方案：
  1. 任务 2 的 `/profile` 作为个人中心首页，接本模块 `GET /user-center/overview`（或嵌入 `HomeView.vue` 卡片模块）；
  2. 将本模块 22 个子页面统一挂在 `/user-center/*`（如 `/user-center/profile`、`/user-center/reports`、`/user-center/compare`）下，并保留 `/login` 登录页（或合并到任务 2 登录入口）；
  3. 后端写入 `uc_notifications.link` 的内部跳转地址（当前为 `/points`、`/reports`、`/plan`、`/rewards`、`/coupons`、`/trends`、`/feedback` 等）必须在路由合并时通过映射表转换，否则会出现点通知跳到不存在路由。
- 样式与图标：本模块使用 CSS 变量（`--primary`、`--bg`、`--ink` 等）与内置 `AppIcon.vue` 内联 SVG，不依赖任务 2 的 `lucide-vue-next`；合并时建议将 CSS 变量作用域限定到 `.uc-page` 容器，避免覆盖根前端全局同名变量（尤其 `--primary`）。
- **演示数据开关**：合并联调真实分析链路时设置 `UC_SEED_DEMO=0`，并准备干净数据库验证「新用户 0 报告 → 完成第三阶段分析 → 桥接生成报告 → 对比/趋势逐步出现」的链路。

### 13.4 生产安全提醒

- 生产环境必须配置 `UC_ENV=production`、随机高强度 `UC_JWT_SECRET`、`UC_SEED_DEMO=0`。
- 生产环境不要使用 `local` 短信适配器；在真实短信适配器接入前，接口会明确返回未配置，属于预期保护行为。
- 禁止对外暴露带敏感信息的日志；当前代码不记录密码、JWT 或验证码明文（只记录脱敏手机号段）。

---

## 14. 当前代码所在分支或工作目录

- **工作区根目录**：`D:/新建文件夹 (2)/spaces/2026_12_23_18-57-46`
- **本模块代码根目录**：`D:/新建文件夹 (2)/spaces/2026_12_23_18-57-46/hairbee`
- **Git 状态**：工作区根目录 Git 仓库当前检出分支为 `feature/02-frontend`（第二阶段分支，HEAD 为 `bbbdd40`，另有前端提交 `4eb6d53`）。根目录 `.gitignore` 明确将 `hairbee/`、`worktrees/` 作为并行任务隔离目录忽略；因此本模块 `hairbee/` 下的源码在磁盘完整保留但未纳入该分支 Git 索引。`docs/handover/05-user-center.md` 与 `docs/api/05-user-center-api.md` 为磁盘上的未跟踪交付文件。本任务未切换/重命名分支、未修改 `.gitignore`、未执行 `git add` 或 `git commit`。
- **本阶段交付分支标识（逻辑归属）**：`feature/05-user-center`（逻辑标识，未写入共享仓库 refs）。第六阶段直接从下述磁盘路径合并，或在独立 integration 分支/worktree 中拷贝第 2 节文件清单后提交（切勿直接把整个 `hairbee/` 当作本任务独占内容——其中还包含第三、四阶段的代码）。
- 本任务保留了完整源代码与测试文件；当前未启动生产部署。

---

## 15. 对应提交记录或可交付源码位置

- **提交记录**：无本任务 git commit。原因：当前检出的是第二阶段的 `feature/02-frontend` 分支，且 `.gitignore` 将并行任务目录 `hairbee/` 标记为不提交隔离区；本任务遵守该约定，没有强改 `.gitignore` 或向他人分支提交。按补充指令第 15 项「对应提交记录**或**可交付源码位置」，以磁盘源码位置 + 精确文件清单（第 2 节）交付。第六阶段若需入库，请在独立 integration 分支中**仅按第 2 节清单复制文件**，不要对整个 `hairbee/` 使用 `git add -f`（避免把第三阶段与第四阶段在 `hairbee/` 下的代码重复混入）。
- **可交付后端源码位置**：
  - 模块包：`D:/新建文件夹 (2)/spaces/2026_12_23_18-57-46/hairbee/services/api/app/user_center/`
  - 服务入口：`D:/新建文件夹 (2)/spaces/2026_12_23_18-57-46/hairbee/services/api/app/main.py`
  - 迁移 SQL：`D:/新建文件夹 (2)/spaces/2026_12_23_18-57-46/hairbee/services/api/migrations/uc/0005_user_center.sql`
  - 测试与脚本：`D:/新建文件夹 (2)/spaces/2026_12_23_18-57-46/hairbee/services/api/tests/test_user_center.py`、`D:/新建文件夹 (2)/spaces/2026_12_23_18-57-46/hairbee/services/api/scripts/run_user_center.py`
- **可交付前端源码与构建产物位置**：
  - 前端工程：`D:/新建文件夹 (2)/spaces/2026_12_23_18-57-46/hairbee/apps/web/`（不含 `node_modules` 即为完整源码）
  - 已构建产物：`D:/新建文件夹 (2)/spaces/2026_12_23_18-57-46/hairbee/apps/web/dist/`
- **文档位置**：
  - 本交接文档：`D:/新建文件夹 (2)/spaces/2026_12_23_18-57-46/docs/handover/05-user-center.md`
  - 完整 API 规范：`D:/新建文件夹 (2)/spaces/2026_12_23_18-57-46/docs/api/05-user-center-api.md`
- **本地复现与预览**（当前已在后台运行演示服务，未部署生产）：
  - 直接访问已运行演示服务：`http://127.0.0.1:8000/`（登录页可点「一键填入演示账号」；演示账号 `demo` / `Hairbee@2026`）。
  - 手动从源码重新构建并启动（默认隔离 SQLite `hairbee/data/user_center_demo.db`）：
    ```bash
    cd "D:/新建文件夹 (2)/spaces/2026_12_23_18-57-46/hairbee/apps/web"
    npm ci && npm run build
    cd ../..   # hairbee 目录
    .venv/Scripts/python.exe services/api/scripts/run_user_center.py --port 8000
    ```
  - 指定 PostgreSQL 联调：
    ```bash
    UC_DATABASE_URL="postgresql+psycopg://user:password@host:5432/hairbee" UC_SEED_DEMO=0 \
      .venv/Scripts/python.exe services/api/scripts/run_user_center.py --port 8000
    ```
