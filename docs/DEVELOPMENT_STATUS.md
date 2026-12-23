# 开发进度（DEVELOPMENT_STATUS）

> 最近更新：2026-12-23 20:28（北京时间）
> 当前任务：第一阶段 — 工程基座与全栈通信
> 开发分支：`feature/01-foundation`（独立 Git 仓库与工作目录）
> 总体状态：**第一阶段已完成并通过实测验证**（不代表整个发小蜜项目开发完成，第二至第六阶段按并行计划推进）。

---

## 1. 当前阶段已完成的功能

### 1.1 工程与基础设施

- 完整 Monorepo 目录结构（`apps/client`、`apps/admin`、`services/api`、`packages/{design-tokens,shared-types}`、`data/{demo,knowledge}`、`deploy`、`scripts`、`docs`）。
- 根目录与后端 `.env.example`、`.gitignore`（排除 `.env`、`.venv`、`node_modules`、构建产物、`tools/` 等）。
- 本地无 Docker 运行环境：PostgreSQL 16（pgserver 二进制，ASCII 路径 `%LOCALAPPDATA%/HairBee/pg`）+ pgvector `0.6.2`（端口 `55432`）与便携 Redis 5.0.14（端口 `56379`）真实启动运行。
- Docker Compose 配置（postgres/pgvector、redis、api、client、admin，健康检查与依赖顺序），以及 3 套 Nginx 配置（前端 H5 容器、管理端容器、服务器统一反代 `deploy/nginx/hairbee.conf`）。

### 1.2 服务端（FastAPI）

- 集中配置 `Settings`（pydantic-settings 读取 `.env`）、异步 SQLAlchemy 2 + asyncpg 连接池、Redis 客户端。
- 统一响应信封 `{code,message,data,request_id}`、类型化异常体系（14 个业务码）、422 参数错误统一封装、全局兜底异常（不泄露堆栈）、JSON 结构化日志与 `X-Request-ID` 上下文贯通。
- 限流：Redis 固定窗口（登录默认 10/分、注册 5/分、管理员登录 8/分），Redis 故障时降级放行并记告警。
- JWT 双令牌（Access 30 分钟 + Refresh 7 天），刷新令牌只存 SHA-256 哈希、支持 `jti` 轮换吊销、旧令牌重放拒绝、`all_devices` 退出；管理员与用户令牌严格隔离。
- RBAC：14 个权限点、3 个预置角色（super_admin / operator / reviewer）、`require_permission` 依赖注入。
- 认证接口：手机号/邮箱+密码注册登录（bcrypt）、演示一键登录（`DEMO_MODE` 控制）、微信 `code2session` 登录逻辑（未配置 AppID/Secret 返回明确 50310）、令牌刷新与登出。
- 用户中心基础接口：资料查询与更新（PATCH/PUT 兼容小程序）、洗护偏好读写、隐私/个性化推荐授权记录与撤回、注销账号（确认文本 + 密码校验 + 软删除 + 令牌吊销 + 注销记录）。
- 系统与演示接口：`/meta/config`（真实特性开关）、`/demo/overview`（仅演示账号可访问，读取 `data/demo/demo_snapshot.json` 并标注「演示数据」）。
- 管理后台接口：管理员登录/刷新/资料/登出、运营看板真实 SQL 统计（用户、正式/演示账号、今日新增与活跃、授权数、审计数、近 N 天注册与登录趋势、最近用户、模块状态、pgvector/Redis 状态）、用户分页搜索筛选（账号/手机/邮箱脱敏）与详情。
- Alembic 迁移 `04145425efcc`（含 `CREATE EXTENSION IF NOT EXISTS vector`）与 `3840f8f1b1ab`（刷新令牌多态主体支持管理员），幂等种子脚本 `scripts/seed.py`。

### 1.3 用户端（uni-app + Vue3 + TS + Pinia + SCSS）

- 统一设计令牌、SCSS 基础样式、`uni-icons` 字体图标（零 Emoji 图标）、原创小蜜蜂 IP 素材。
- 10 个通用组件：`HbPage`、`HbNavBar`（胶囊避让）、`HbTabBar`（五栏中间凸起圆形检测钮）、`HbButton`、`HbCard`、`HbTag`、`HbEmpty`、`HbModeBanner`、`HbSectionHead`、`HbBarChart`。
- **42 个页面全部注册且对应 `.vue` 文件存在**（Vitest 自动校验），五栏「首页/推荐/检测/报告/我的」互通，返回兜底不空转。
- 请求封装 `utils/request.ts`（自动 Bearer、超时、网络/超时/HTTP 错误分类、401 清理凭证、统一业务信封解析）与中文错误映射 `errors.ts`。
- 独立演示模式与正式模式双层隔离（本地运行偏好 + 服务端 `DEMO_MODE` 与 `is_demo` 校验），演示区域显著显示「演示数据」。
- 已接入真实接口的用户端流程：
  - 启动页 → 3 屏首次引导 → 隐私政策勾选确认（记录 `privacy_policy` 授权到后端）→ 登录/注册页（账号密码登录/注册 + 一键演示登录）→ 首页（问候、演示快照/模式展示）。
  - 「我的 → 个人资料」资料与洗护偏好读写（真实 `PUT /users/me`、`PUT /users/me/preferences`）；「隐私与授权管理」授权查询与撤回/开启（真实 `GET/POST /users/me/consents`）；「设置与安全」运行模式切换、退出登录、注销账号接口调用；「设置与安全 / 隐私管理」注销流程。
  - 拍照/选图本地选择、本地照片尺寸/质量检查标记、9 步发质问卷本地草稿持久化（标注 AI 分析在后续阶段开放，**不伪造分析结果**）。
- 平台适配层 `adapters/platform.ts`（登录、选图、分享、支付、订阅消息等平台差异入口）。

### 1.4 管理后台（Vue3 + TS + Vite + Element Plus + Pinia + Router + ECharts）

- 登录页（含错误提示与加载态）、左侧深色运营布局与未开放模块「后续阶段」标签、路由守卫。
- 运营看板：8 个真实指标卡、7/14/30 天切换 ECharts 趋势图、最近注册用户表、系统运行状态（PostgreSQL/pgvector/Redis 实测状态）、模块上线状态。
- 用户管理：分页、关键词/状态/类型筛选、脱敏列表与详情抽屉；系统信息页展示健康检查与配置信息。

### 1.5 文档

- 已建立并更新全部 10 份规范文档：`PROJECT_SPEC.md`、`ARCHITECTURE.md`、`DATABASE.md`、`API.md`、`AGENTS.md`、`DESIGN_SYSTEM.md`、`DEVELOPMENT_STATUS.md`、`TEST_REPORT.md`、`DEPLOYMENT.md`、`CHANGELOG.md`，以及并行交接文档 `docs/handover/01-foundation.md`、根 `README.md` 和 `tests/e2e/browser_smoke.py`。

---

## 2. 实际执行的命令与结果摘要

详细命令与输出见 [TEST_REPORT.md](TEST_REPORT.md)，核心如下：

- 数据库：Alembic `upgrade head` 成功，`current = 3840f8f1b1ab (head)`；在 `hairbee_foundation_test` 上实测 `downgrade base` → `upgrade head` 及含管理员刷新令牌场景的 `downgrade -1` → `upgrade head` 均通过。
- 后端测试：`.venv/Scripts/python.exe -m pytest -q` → **23 passed, 1 warning（72.24s）**。
- 前端测试与构建：`npm run test`（Vitest）→ **8 passed**；`npm run type-check` 通过；`npm run build:h5` 通过；`npm run build:mp-weixin` 通过且产物 `app.json` 含 **42** 页；管理后台 `npm run build`（含 `vue-tsc`）通过。
- 真实运行：`uvicorn` 监听 `8010`，H5 开发服务 `5173`，管理后台 `5174`，`/health/ready` 返回 PostgreSQL + pgvector 0.6.2 + Redis PONG 全部正常。
- 浏览器端到端：`services/api/.venv/Scripts/python.exe tests/e2e/browser_smoke.py` → **6 组断言全部 PASS，pageerror = 0**（引导→隐私→演示首页、五栏切换、资料保存真实 API、授权列表真实 API、7 宽度×5 Tab 横向溢出 0、后台登录→看板→用户→系统）。
- 实时接口冒烟：登录、刷新轮换、旧 refresh 重放返回 `401/40102`、错误令牌 `401/40102`、422 `42200` 等均实测符合预期。

---

## 3. 当前存在的问题（已知问题）

1. **共享数据库被外部任务清理的风险（已规避但需合并时关注）**：开发机本地 PostgreSQL 实例 `hairbee` 库曾被其他并行任务的清理脚本清空 `admin_users`/`roles`/`permissions`。本任务本地 `.env` 已改用独立库 `hairbee_foundation`，测试使用 `hairbee_foundation_test`。合并阶段务必统一迁移策略与测试库隔离规则。
2. **Docker 未实测**：本机未安装 Docker CLI/Docker Desktop，Compose 与 Dockerfile 只做了静态/YAML 校验，容器内构建未验证。
3. **微信开发者工具未实机运行**：`build:mp-weixin` 编译与 `app.json` 42 页面已验证，但未在微信开发者工具 GUI 中预览；`manifest.json` 的 `mp-weixin.appid` 为空，且小程序真机接口需 HTTPS 公网域名。
4. **H5 令牌存储**：用户端令牌通过 `uni.setStorageSync` 存储（H5 下映射为 localStorage），虽访问令牌仅 30 分钟且 refresh token 服务端轮换，但生产 H5 仍建议改为 HttpOnly Secure Cookie 或配合 CSP/XSS 加固。
5. **管理员密码错误返回码**：当前实现为防枚举统一返回 `403 / code=40320`（与「账号停用」共用 40320），测试已锁定该行为；后续若调整错误码需同步更新测试。
6. **管理员刷新令牌回滚策略**：迁移 `3840f8f1b1ab` 的 `downgrade` 会清除 `user_type != 'user'` 的刷新令牌（使管理员需重新登录），这是为保证外键恢复安全的刻意设计。
7. **测试告警**：pytest 有 1 条来自 FastAPI `TestClient` 底层的 `StarletteDeprecationWarning`（提示未来 `httpx2`），不影响测试结果。
8. **后续阶段页面为骨架/本地逻辑**：除第 1.3 节列出的已接后端流程外，商品、成分、报告详情、AI 进度、打卡、积分、优惠券、会员等页面当前为前端路由/交互骨架、本地状态或明确阶段提示，尚未连接真实后端业务表。

## 4. 需要用户配置的外部服务

| 服务 | 环境变量 | 用途 / 未配置表现 |
|---|---|---|
| 微信小程序后台 | `WECHAT_APP_ID`、`WECHAT_APP_SECRET`；`manifest.json` 中 `mp-weixin.appid` | 未配置时 `/auth/wechat` 返回 `503/50310`，前端引导使用账号密码或演示登录 |
| 短信验证码服务 | （第三阶段/正式账号绑定预留，当前未设变量） | 手机号绑定页目前仅做格式校验并明确提示未接入短信服务 |
| DeepSeek 文本模型 | `DEEPSEEK_API_KEY`、`AI_GATEWAY_BASE_URL`、`DEEPSEEK_TEXT_MODEL=deepseek-v4-flash` | 第三阶段 AI Gateway 使用；当前未发起任何付费模型调用 |
| 多模态视觉模型 | `VISION_API_BASE_URL`、`VISION_API_KEY`、`VISION_MODEL` | 独立配置，第三阶段拍照分析使用；未配置不会返回假结果 |
| Embedding 模型 | `EMBEDDING_API_BASE_URL`、`EMBEDDING_API_KEY`、`EMBEDDING_MODEL`、`EMBEDDING_DIMENSION` | 知识库向量检索；维度变更须走新迁移 |
| 对象存储（可选） | `STORAGE_BACKEND`（默认 local）、S3/OSS/COS/MinIO 密钥 | 正式环境私密照片存储，当前本地开发未启用照片上传后端 |
| HTTPS 域名与 SSL 证书 | Nginx 配置 | 小程序正式版与生产 H5 必需 |

## 5. 下一阶段开发任务（按并行协调分工）

- **第二阶段 `feature/02-frontend`**：基于 `Hb*` 组件与令牌深化 42 页视觉与交互细节（320–768 宽度、长文案、减少动效偏好）；接第三阶段 AI/第四阶段推荐/第五阶段用户接口时走 `src/api/` 封装与 Mock 适配层分离。
- **第三阶段 `feature/03-ai-agents`**：实现 `providers/`（AI Gateway、独立视觉适配器、独立 Embedding 适配器）、`knowledge/`（RAG + pgvector）、`agents/` 与 `workflows/`（显式状态机）、分析会话/报告/任务/模型日志迁移与接口；接入真实 DeepSeek（优先 V4 Flash 系列，以实际服务配置为准）与视觉模型。
- **第四阶段 `feature/04-recommendation`**：商品/成分/价格/规则/推荐结果表与接口（注意与当前数据库已存在的 `reco_*` 表合并归口，由第六阶段统一处理表前缀与 Alembic 迁移冲突）。
- **第五阶段 `feature/05-user-center`**：历史报告/趋势对比、21 天养护与打卡、蜜豆/券/会员（不接真实支付或明确测试模式）、邀请、通知订阅、帮助反馈、管理端运营模块。
- **第六阶段整合**：`alembic merge heads`、合并 `feature/01..05` 分支、统一 OpenAPI 契约与前端 Mock 切换、全链路 E2E 与微信开发者工具验收、执行一次生产前安全清单核查。
