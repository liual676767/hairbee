# 交接文档：第一阶段工程基座（01-foundation）

> 对应任务：第一阶段（工程基座）
> 分支：`feature/01-foundation`
> 本文档仅由第一阶段任务维护。第二至第五阶段的交接文档（02~05）不在本任务范围内，未创建、未覆盖。

---

## 1. 已完成功能

1. **项目骨架与配置**：Monorepo 目录（client/admin/api/packages/data/deploy/scripts/docs）；根与后端 `.env.example`、`.gitignore`；Docker Compose（postgres+pgvector、redis、api、client、admin）与 Nginx/Dockerfile 配置；Windows 本地无 Docker 启动/初始化/测试脚本（`scripts/`）。
2. **数据库与缓存**：SQLAlchemy 2 异步连接池（asyncpg）、Alembic 迁移（`04145425efcc` 启用 `vector` 扩展并建 12 个 ORM 实体表 + `role_permissions` 关联表；`3840f8f1b1ab` 刷新令牌多态主体）、幂等种子脚本（14 权限、3 角色、引导管理员、演示账号）。本机已真实运行 PostgreSQL 16（pgvector 0.6.2，端口 55432）与 Redis（端口 56379）。
3. **认证与安全**：bcrypt 密码哈希；JWT 双令牌（Access 30 分钟 / Refresh 7 天），refresh token 仅存 SHA-256 哈希、数据库行锁轮换、`jti` 吊销与重放拒绝；RBAC 权限依赖 `require_permission`；用户与管理员令牌严格隔离；Redis 固定窗口限流（故障降级放行）。
4. **统一工程规范**：响应信封 `{code,message,data,request_id}`、14 个业务错误码、422 参数错误统一格式化、全局兜底异常不泄露堆栈、JSON 结构化日志、`X-Request-ID` 请求头与上下文贯通、安全响应头、显式 `CORS_ORIGINS`。
5. **真实后端 API（24 个业务路由 + 2 个健康检查）**：认证 6 个、用户资料/偏好/授权/注销 7 个（`me` 支持 PATCH 与 PUT）、系统与演示 2 个、管理后台 7 个、健康检查 2 个（详见第 5 节）。
6. **用户端工程基座**：uni-app Vue3 + TS + Pinia + SCSS；设计令牌、`uni-icons`（无 Emoji）、原创小蜜蜂 IP 素材；10 个 `Hb*` 通用组件；自定义五栏底部导航（首页/推荐/检测/报告/我的，中间凸起圆形检测按钮，`reLaunch` 切换 + 底部安全区占位）；42 个页面路由全部注册且页面文件存在；统一 `uni.request` 封装（自动令牌、超时、错误分类、401 清理跳转、中文错误提示）；平台适配层；独立演示模式/正式模式切换与显著「演示数据」标识。
7. **已接真实后端接口的前端流程**：引导→隐私同意（写授权）→登录/注册/演示登录→首页（拉取演示快照/用户资料）；个人资料与洗护偏好保存；隐私授权查询/开启/撤回；设置页运行模式切换、退出登录、账号注销；本地选图与本地质量检查标记、9 步问卷本地草稿（明确提示 AI 分析未开放）。
8. **管理后台基座**：Element Plus + Pinia + Router（hash 模式）+ ECharts；登录页、运营看板（真实 SQL 统计、7/14/30 天趋势、最近用户、模块状态、pgvector/Redis 状态）、用户管理（分页/筛选/脱敏/详情抽屉）、系统信息页。
9. **测试与文档**：pytest 23 项全通过、Vitest 8 项全通过、可复跑 Playwright 脚本 `tests/e2e/browser_smoke.py` 6 组断言全通过；10 份 docs 规范文档 + README + 本交接文档齐备。

## 2. 新增文件清单

本任务为全新项目从零创建（初始工作区为空目录），所有纳入 Git 的源代码/配置/文档均为本任务新增。完整文件列表由脚本在提交前生成并附在本节末尾代码块中，核心分组如下：

- 根配置与部署：`.env.example`、`.gitignore`、`docker-compose.yml`、`README.md`；`deploy/postgres/init/01-init-vector.sql`、`deploy/nginx/hairbee.conf`；`scripts/` 下 `local_services.py`、`setup-dev.ps1`、`start-dev.ps1`、`start-dev.bat`、`init-db.ps1`、`test-api.ps1`、`generate_brand_assets.py`。
- 共享包：`packages/design-tokens/{package.json,tokens.json,tokens.css}`；`packages/shared-types/{package.json,src/index.ts}`。
- 演示数据：`data/demo/demo_snapshot.json`。
- 服务端：`services/api/` 下 `Dockerfile`、`.dockerignore`、`.env.example`、`alembic.ini`、`pytest.ini`、`requirements*.txt`、`app/`（main.py、core/*、models/*、schemas/*、services/*、api/deps.py、api/v1/*、utils/timeutil.py 及 `agents/workflows/knowledge/recommendation/providers/tasks` 空包初始化文件）、`migrations/`（env.py、script.py.mako、2 个版本文件）、`scripts/seed.py`、`tests/`（conftest.py 与 5 个测试文件）、`uploads/.gitkeep`。
- 用户端：`apps/client/` 工程配置（package.json、package-lock.json、vite.config.ts、vitest.config.ts、tsconfig.json、index.html、Dockerfile、nginx.conf、.dockerignore、.env.development/.demo/.production）、`public` 外 `src/` 下 `main.ts`、`App.vue`、`manifest.json`、`pages.json`、`uni.scss`、`env.d.ts`、`styles/*`、`components/*`（10 个组件）、`stores/*`（3 个 store）、`api/*`（3 个模块）、`utils/*`（含 `__tests__` 2 个 Vitest 文件）、`adapters/platform.ts`、`router/navigation.ts`、`config/env.ts`、`constants/*`、`types/index.ts`、`static/brand/` 2 张 PNG、`pages/` 下 **42 个 `.vue` 页面文件**。
- 管理后台：`apps/admin/` 工程配置与 Dockerfile/nginx.conf，`src/` 下入口、路由、store、api（3 个）、utils（2 个）、layout、4 个 views、`styles/`、`types.ts`、`public/brand/` 2 张 PNG。
- 测试与文档：`tests/e2e/browser_smoke.py`、`docs/` 下 10 份规范文档、本交接文档及 `docs/screenshots/*.png` 实测截图。

#### 完整新增文件清单（Git 跟踪文件逐项列出，共 243 个）

```text
.env.example
.gitignore
README.md
apps/admin/.dockerignore
apps/admin/.env.development
apps/admin/.env.production
apps/admin/Dockerfile
apps/admin/index.html
apps/admin/nginx.conf
apps/admin/package-lock.json
apps/admin/package.json
apps/admin/public/brand/bee-avatar.png
apps/admin/public/brand/bee.png
apps/admin/src/App.vue
apps/admin/src/api/auth.ts
apps/admin/src/api/dashboard.ts
apps/admin/src/api/users.ts
apps/admin/src/env.d.ts
apps/admin/src/layout/AdminLayout.vue
apps/admin/src/main.ts
apps/admin/src/router/index.ts
apps/admin/src/stores/auth.ts
apps/admin/src/styles/index.scss
apps/admin/src/styles/tokens.css
apps/admin/src/types.ts
apps/admin/src/utils/auth.ts
apps/admin/src/utils/request.ts
apps/admin/src/views/Dashboard.vue
apps/admin/src/views/Login.vue
apps/admin/src/views/System.vue
apps/admin/src/views/Users.vue
apps/admin/tsconfig.json
apps/admin/vite.config.ts
apps/client/.dockerignore
apps/client/.env.demo
apps/client/.env.development
apps/client/.env.production
apps/client/Dockerfile
apps/client/index.html
apps/client/nginx.conf
apps/client/package-lock.json
apps/client/package.json
apps/client/src/App.vue
apps/client/src/adapters/platform.ts
apps/client/src/api/auth.ts
apps/client/src/api/meta.ts
apps/client/src/api/user.ts
apps/client/src/components/HbBarChart.vue
apps/client/src/components/HbButton.vue
apps/client/src/components/HbCard.vue
apps/client/src/components/HbEmpty.vue
apps/client/src/components/HbModeBanner.vue
apps/client/src/components/HbNavBar.vue
apps/client/src/components/HbPage.vue
apps/client/src/components/HbSectionHead.vue
apps/client/src/components/HbTabBar.vue
apps/client/src/components/HbTag.vue
apps/client/src/config/env.ts
apps/client/src/constants/ingredients.ts
apps/client/src/constants/questionnaire.ts
apps/client/src/env.d.ts
apps/client/src/main.ts
apps/client/src/manifest.json
apps/client/src/pages.json
apps/client/src/pages/advisor/index.vue
apps/client/src/pages/auth/bind-phone.vue
apps/client/src/pages/auth/login.vue
apps/client/src/pages/care/calendar.vue
apps/client/src/pages/care/checkin.vue
apps/client/src/pages/care/plan.vue
apps/client/src/pages/detect/index.vue
apps/client/src/pages/detect/progress.vue
apps/client/src/pages/detect/questionnaire.vue
apps/client/src/pages/detect/upload-quality.vue
apps/client/src/pages/home/index.vue
apps/client/src/pages/ingredients/detail.vue
apps/client/src/pages/ingredients/index.vue
apps/client/src/pages/launch/index.vue
apps/client/src/pages/legal/privacy-consent.vue
apps/client/src/pages/mine/about.vue
apps/client/src/pages/mine/coupons.vue
apps/client/src/pages/mine/delete-account.vue
apps/client/src/pages/mine/favorites.vue
apps/client/src/pages/mine/index.vue
apps/client/src/pages/mine/invite.vue
apps/client/src/pages/mine/membership.vue
apps/client/src/pages/mine/notifications.vue
apps/client/src/pages/mine/points.vue
apps/client/src/pages/mine/privacy.vue
apps/client/src/pages/mine/profile.vue
apps/client/src/pages/mine/settings.vue
apps/client/src/pages/mine/subscribe.vue
apps/client/src/pages/onboarding/index.vue
apps/client/src/pages/products/category.vue
apps/client/src/pages/products/compare.vue
apps/client/src/pages/products/detail.vue
apps/client/src/pages/products/search.vue
apps/client/src/pages/recommend/index.vue
apps/client/src/pages/report/compare.vue
apps/client/src/pages/report/deep-care.vue
apps/client/src/pages/report/history.vue
apps/client/src/pages/report/index.vue
apps/client/src/pages/report/poster.vue
apps/client/src/pages/report/trend.vue
apps/client/src/pages/support/feedback.vue
apps/client/src/pages/support/help.vue
apps/client/src/router/navigation.ts
apps/client/src/static/brand/bee-avatar.png
apps/client/src/static/brand/bee.png
apps/client/src/stores/app.ts
apps/client/src/stores/detect.ts
apps/client/src/stores/user.ts
apps/client/src/styles/base.scss
apps/client/src/styles/index.scss
apps/client/src/styles/tokens.scss
apps/client/src/types/index.ts
apps/client/src/uni.scss
apps/client/src/utils/__tests__/format.spec.ts
apps/client/src/utils/__tests__/routes.spec.ts
apps/client/src/utils/authToken.ts
apps/client/src/utils/errors.ts
apps/client/src/utils/format.ts
apps/client/src/utils/request.ts
apps/client/src/utils/session.ts
apps/client/src/utils/storage.ts
apps/client/tsconfig.json
apps/client/vite.config.ts
apps/client/vitest.config.ts
data/demo/demo_snapshot.json
data/knowledge/.gitkeep
deploy/nginx/hairbee.conf
deploy/postgres/init/01-init-vector.sql
docker-compose.yml
docs/AGENTS.md
docs/API.md
docs/ARCHITECTURE.md
docs/CHANGELOG.md
docs/DATABASE.md
docs/DEPLOYMENT.md
docs/DESIGN_SYSTEM.md
docs/DEVELOPMENT_STATUS.md
docs/PROJECT_SPEC.md
docs/TEST_REPORT.md
docs/screenshots/02-onboarding.png
docs/screenshots/02b-onboarding-slide3.png
docs/screenshots/03-privacy-consent.png
docs/screenshots/04-login.png
docs/screenshots/06-home.png
docs/screenshots/07-detect.png
docs/screenshots/08-upload-quality.png
docs/screenshots/08b-upload-checked.png
docs/screenshots/09-questionnaire.png
docs/screenshots/09a-questionnaire-extra.png
docs/screenshots/09b-questionnaire-submit.png
docs/screenshots/11-report.png
docs/screenshots/13-recommend.png
docs/screenshots/25-mine.png
docs/screenshots/26-profile.png
docs/screenshots/40-privacy-auth.png
docs/screenshots/admin-01-login.png
docs/screenshots/admin-02-dashboard.png
docs/screenshots/admin-03-users.png
docs/screenshots/admin-04-system.png
docs/screenshots/e2e-admin-dashboard.png
docs/screenshots/e2e-home.png
packages/design-tokens/package.json
packages/design-tokens/tokens.css
packages/design-tokens/tokens.json
packages/shared-types/package.json
packages/shared-types/src/index.ts
scripts/generate_brand_assets.py
scripts/init-db.ps1
scripts/local_services.py
scripts/setup-dev.ps1
scripts/start-dev.bat
scripts/start-dev.ps1
scripts/test-api.ps1
services/api/.dockerignore
services/api/.env.example
services/api/Dockerfile
services/api/alembic.ini
services/api/app/__init__.py
services/api/app/agents/__init__.py
services/api/app/api/__init__.py
services/api/app/api/deps.py
services/api/app/api/v1/__init__.py
services/api/app/api/v1/endpoints/__init__.py
services/api/app/api/v1/endpoints/admin.py
services/api/app/api/v1/endpoints/auth.py
services/api/app/api/v1/endpoints/meta.py
services/api/app/api/v1/endpoints/users.py
services/api/app/api/v1/router.py
services/api/app/core/__init__.py
services/api/app/core/config.py
services/api/app/core/database.py
services/api/app/core/exceptions.py
services/api/app/core/logging.py
services/api/app/core/middleware.py
services/api/app/core/rate_limit.py
services/api/app/core/redis_client.py
services/api/app/core/response.py
services/api/app/core/security.py
services/api/app/knowledge/__init__.py
services/api/app/main.py
services/api/app/models/__init__.py
services/api/app/models/account.py
services/api/app/providers/__init__.py
services/api/app/recommendation/__init__.py
services/api/app/schemas/__init__.py
services/api/app/schemas/admin.py
services/api/app/schemas/auth.py
services/api/app/schemas/common.py
services/api/app/schemas/meta.py
services/api/app/schemas/user.py
services/api/app/services/__init__.py
services/api/app/services/admin_service.py
services/api/app/services/auth_service.py
services/api/app/services/demo_service.py
services/api/app/services/seed_service.py
services/api/app/services/user_service.py
services/api/app/tasks/__init__.py
services/api/app/utils/__init__.py
services/api/app/utils/timeutil.py
services/api/app/workflows/__init__.py
services/api/migrations/env.py
services/api/migrations/script.py.mako
services/api/migrations/versions/.gitkeep
services/api/migrations/versions/04145425efcc_phase1_core_account_auth_tables.py
services/api/migrations/versions/3840f8f1b1ab_refresh_token_polymorphic_subject.py
services/api/pytest.ini
services/api/requirements-dev.txt
services/api/requirements.lock.txt
services/api/requirements.txt
services/api/scripts/seed.py
services/api/tests/conftest.py
services/api/tests/test_admin.py
services/api/tests/test_auth.py
services/api/tests/test_health.py
services/api/tests/test_security.py
services/api/tests/test_users.py
services/api/uploads/.gitkeep
tests/e2e/browser_smoke.py
docs/handover/01-foundation.md
```


## 3. 修改文件清单

项目从零初始化，所有文件均为首次创建。在开发过程中对本任务自建文件做过如下关键迭代修改（无其他并行任务文件被本任务修改或删除）：

- `docker-compose.yml`：移除对未提交 `services/api/.env` 的强制 `env_file` 依赖，改为 `environment` 默认值插值并补充 AI 模型与 CORS 环境变量。
- `services/api/app/core/config.py`：`DEEPSEEK_TEXT_MODEL` 默认值设为 `deepseek-v4-flash`（可由环境变量覆盖，模型 ID 以实际服务配置为准）。
- `services/api/migrations/versions/3840f8f1b1ab_*.py`：`downgrade` 增加清理非用户刷新令牌逻辑，避免恢复外键时报 FK 冲突。
- `services/api/tests/conftest.py`：测试库改为专用 `hairbee_foundation_test`（自动建库与启用 `vector`），清理范围限定为本模块表与 `hairbee:rl:*` Redis 键。
- `services/api/app/api/v1/endpoints/users.py`：资料更新同时支持 `PATCH` 与 `PUT`（小程序端兼容）。
- `apps/client/src/manifest.json`、`launch/index.vue`、`pages/onboarding/index.vue`、`pages/home/index.vue`、`pages/report/index.vue`、`stores/detect.ts`、多个含确认弹窗页面：H5 路由、布局、草稿隔离与中文按钮文案修正。
- `services/api/app/core/redis_client.py`：补全 Redis 连接编码与 decode 参数一致性；`admin.py` 端点：清理未用导入并统一限流与刷新结构。

## 4. 数据库变更清单

所有迁移均为新增/非破坏性变更，未删除任何已有表：

- 启用扩展：`CREATE EXTENSION IF NOT EXISTS vector`（迁移 `04145425efcc` 与 Docker 初始化 SQL）。
- 新建 13 张物理业务表：`users`、`user_profiles`、`user_identities`、`user_preferences`、`user_consents`、`admin_users`、`roles`、`permissions`、`role_permissions`、`refresh_tokens`、`deletion_requests`、`audit_logs`、`system_settings`。
- 迁移版本：
  - `04145425efcc_phase1_core_account_auth_tables.py`（初始建表 + `vector` 扩展）。
  - `3840f8f1b1ab_refresh_token_polymorphic_subject.py`（删除 `refresh_tokens.user_id` → `users.id` 外键约束 `fk_refresh_tokens_user_id_users`；`downgrade` 会先删除 `user_type <> 'user'` 的刷新令牌再恢复该外键）。
- **本任务未修改数据库中已存在的 `reco_*` 表（13 张）**。它们属于第四阶段推荐模块，拥有独立迁移表 `reco_schema_migrations`。

## 5. API 接口清单

统一前缀 `/api/v1`（除健康检查外）。统一响应 `{code,message,data,request_id}`。完整字段、请求示例与异常码见 `docs/API.md` 与在线 `/docs`。

| 方法 | 路径 | 输入 | 输出 data | 主要异常码 | 认证 |
|---|---|---|---|---|---|
| GET | `/health/live`（根路径） | 无 | `{status:"ok"}` | 500 | 无 |
| GET | `/health/ready`（根路径） | 无 | `{status, checks:{database,pgvector,redis}}` | 503 | 无 |
| GET | `/api/v1/meta/config` | 无 | `MetaConfig`（mode、features 开关） | 500 | 无 |
| POST | `/api/v1/auth/register` | `account,password,nickname,consent_privacy` | `AuthResult{token,user,is_demo}` | 40900/42200/42900 | 无（限流 5/分） |
| POST | `/api/v1/auth/login` | `account,password` | `AuthResult` | 40100/40310/40320/42900 | 无（限流 10/分） |
| POST | `/api/v1/auth/demo` | 无 | `AuthResult`（演示账号） | 40310 | 无（`DEMO_MODE=true`） |
| POST | `/api/v1/auth/refresh` | `refresh_token` | `AuthResult` | 40101/40102 | 无（refresh token） |
| POST | `/api/v1/auth/logout` | `refresh_token?,all_devices?` | `{revoked,all_devices}` | 40100 | 用户 Token |
| POST | `/api/v1/auth/wechat` | `code,nickname?,avatar_url?` | `AuthResult` | 50310（未配置）/40100/50300 | 无（限流） |
| GET | `/api/v1/users/me` | 无 | `MeOut{user,profile,preference}` | 40101/40102 | 用户 Token |
| PATCH / PUT | `/api/v1/users/me` | `nickname?,avatar_url?,gender?,birth_year?,city?,bio?` | `MeOut` | 42200/401 | 用户 Token |
| GET | `/api/v1/users/me/preferences` | 无 | `PreferenceOut` | 401 | 用户 Token |
| PUT | `/api/v1/users/me/preferences` | 香型/无香/品牌/禁忌成分/预算(分)/其他需求 | `PreferenceOut` | 42200/401 | 用户 Token |
| GET | `/api/v1/users/me/consents` | 无 | `ConsentOut[]` | 401 | 用户 Token |
| POST | `/api/v1/users/me/consents` | `consent_type,version?,granted,source?` | `ConsentOut` | 42200/401 | 用户 Token |
| DELETE | `/api/v1/users/me` | JSON：`confirm_text`("确认注销"),`password?`,`reason?` | `{message,action:"relogin"}` | 42200/401 | 用户 Token |
| GET | `/api/v1/demo/overview` | 无 | `DemoOverview`（`data_label="演示数据"`） | 40310（非演示账号）/401 | 演示用户 Token |
| POST | `/api/v1/admin/auth/login` | `username,password` | `AdminAuthResult{token,admin}` | 40320（密码错误或停用，当前实现）/42900 | 无（限流 8/分） |
| POST | `/api/v1/admin/auth/refresh` | `refresh_token` | `TokenPair` | 40101/40102 | 无（refresh token） |
| GET | `/api/v1/admin/auth/me` | 无 | `AdminOut`（含 permissions） | 401/403 | 管理员 Token |
| POST | `/api/v1/admin/auth/logout` | 无 | `MessageResult` | 401 | 管理员 Token |
| GET | `/api/v1/admin/dashboard/overview` | Query `range_days=7`（1–30） | `DashboardOverview`（真实 SQL 统计） | 401/40300 | `dashboard:view` |
| GET | `/api/v1/admin/users` | Query `page,page_size,keyword?,status?,user_type?` | `PageData[AdminUserItem]`（脱敏） | 42200/40300 | `users:view` |
| GET | `/api/v1/admin/users/{user_id}` | Path `user_id` UUID | `AdminUserDetail`（脱敏 + consents） | 40400/40300 | `users:view` |

> 尚未实现的后端业务接口（第三至第五阶段）：照片上传与分析任务、发质报告、商品/成分检索、推荐、AI 对话、养护打卡、积分/券/会员/支付、短信发送与手机号绑定。前端这些页面目前未把这些接口伪装成真实接口。

## 6. 新增依赖及版本

### 后端（Python 3.12，已锁定于 `requirements.txt` / `requirements-dev.txt` / `requirements.lock.txt`）

- 运行：fastapi==0.168.4、uvicorn[standard]==0.58.0、sqlalchemy[asyncio]==2.1.10、asyncpg==0.32.0、psycopg[binary]==3.3.10、alembic==1.20.1、pydantic==2.14.4、pydantic-settings==2.16.4、pyjwt==2.15.1、bcrypt==5.1.0、redis==8.2.1、python-multipart==0.0.37、email-validator==2.4.0、pgvector==0.5.1、httpx==0.29.0、greenlet==3.5.6、tzdata==2026.6、python-dotenv==1.2.4。
- 开发/测试：pytest==9.2.0、pytest-asyncio==1.5.0、psutil==7.2.2、pgserver==0.1.4；另在本机虚拟环境安装过 pillow（用于品牌素材生成脚本，运行服务不依赖）与 playwright（浏览器 E2E 脚本依赖，已安装 chromium）。

### 用户端 `apps/client/package.json`

- dependencies：@dcloudio/uni-app / uni-components / uni-h5 / uni-mp-weixin 均为 `3.0.0-5030920261208003`、@dcloudio/uni-ui `1.5.12`、pinia `2.1.7`、vue `3.4.21`。
- devDependencies：@dcloudio/vite-plugin-uni `3.0.0-5030920261208003`、@dcloudio/types `3.4.31`、@types/node `20.14.10`、sass `1.77.8`、typescript `5.4.5`、vite `5.2.8`、vue-tsc `2.0.29`、vitest `2.1.9`（本次补充安装）。

### 管理后台 `apps/admin/package.json`

- dependencies：vue `3.5.13`、vue-router `4.5.0`、pinia `2.2.6`、element-plus `2.14.10`、@element-plus/icons-vue `2.3.1`、axios `1.7.9`、echarts `5.6.0`。
- devDependencies：vite `5.4.11`、@vitejs/plugin-vue `5.2.1`、typescript `5.6.3`、vue-tsc `2.1.10`、sass `1.77.8`、@types/node `20.14.10`。

## 7. 环境变量清单

后端 `services/api/.env`（完整模板见 `services/api/.env.example` 与根 `.env.example`）：

- 应用：`APP_NAME`、`APP_VERSION`、`APP_ENV`、`DEBUG`、`API_V1_PREFIX`、`TIMEZONE`、`LOG_LEVEL`、`LOG_JSON`、`CORS_ORIGINS`。
- 安全/JWT：`SECRET_KEY`（生产必须改强随机）、`JWT_ALGORITHM`、`JWT_ISSUER`、`ACCESS_TOKEN_EXPIRE_MINUTES`、`REFRESH_TOKEN_EXPIRE_DAYS`。
- 数据库/缓存：`DATABASE_URL`（本机 `.env` 使用 `postgresql+asyncpg://hairbee:hairbee_dev@127.0.0.1:55432/hairbee_foundation`；`.env.example` 默认 `hairbee`）、`DATABASE_ECHO`、`REDIS_URL`（本机 `redis://127.0.0.1:56379/0`）。
- 演示与引导：`DEMO_MODE`、`DEMO_USER_ACCOUNT`、`DEMO_USER_PASSWORD`、`DEMO_DATA_DIR`、`AUTO_BOOTSTRAP_ADMIN`、`ADMIN_BOOTSTRAP_USERNAME`、`ADMIN_BOOTSTRAP_EMAIL`、`ADMIN_BOOTSTRAP_PASSWORD`。
- 限流：`RATE_LIMIT_ENABLED`、`RATE_LIMIT_LOGIN_PER_MINUTE`、`RATE_LIMIT_REGISTER_PER_MINUTE`、`RATE_LIMIT_DEFAULT_PER_MINUTE`。
- 存储/上传预留：`UPLOAD_DIR`、`STORAGE_BACKEND`。
- 微信：`WECHAT_APP_ID`、`WECHAT_APP_SECRET`（未配置时微信登录接口返回 50310）。
- AI 预留：`AI_GATEWAY_BASE_URL`、`DEEPSEEK_API_KEY`、`DEEPSEEK_TEXT_MODEL`（默认 `deepseek-v4-flash`）、`VISION_API_BASE_URL`、`VISION_API_KEY`、`VISION_MODEL`、`EMBEDDING_API_BASE_URL`、`EMBEDDING_API_KEY`、`EMBEDDING_MODEL`、`EMBEDDING_DIMENSION`（默认 1024）。

前端环境变量（`apps/client/.env.development` / `.env.demo` / `.env.production`、`apps/admin/.env.development` / `.env.production`）：

- 用户端：`VITE_API_BASE_URL`（开发 `http://127.0.0.1:8010/api/v1` 或代理 `/api/v1`）、`VITE_APP_MODE`（demo/production）、`VITE_ENABLE_DEMO_MODE`（true/false）。前端严禁任何 API Key。
- 管理端：`VITE_API_BASE_URL`（开发留空走 Vite proxy `/api` → `http://127.0.0.1:8010`）。
- 根 `.env`（Docker Compose 变量插值）：`POSTGRES_DB/USER/PASSWORD/PORT`、`REDIS_PORT`、`API_PORT`、`CLIENT_PORT`、`ADMIN_PORT`、`DEMO_MODE`、`APP_ENV`、`SECRET_KEY`、引导管理员与演示账号变量、`CORS_ORIGINS`、AI 与微信变量。

## 8. 与其他模块的依赖关系

1. **数据库共享实例依赖**：第一阶段与第四阶段推荐任务（`reco_*` 表）在本机共用同一个 PostgreSQL 服务（`127.0.0.1:55432`）与 Redis 服务（`56379`）。本任务只建/读自己的 13 张表（加 `alembic_version`），从未触碰 `reco_*` 或 `reco_schema_migrations`。
2. **Alembic 依赖冲突风险**：若第二至第五阶段任务都从 `3840f8f1b1ab` 派生新迁移，`upgrade head` 会出现多 head。第六阶段必须执行 `alembic merge heads`（或在各自模块分支上 rebase 迁移父链），不可删除他人迁移文件。且共享库存在其他模块表时，`--autogenerate` 会生成 `drop_table('reco_*')` 等误删操作，提交前必须人工剔除或在 `migrations/env.py` 增加 `include_object` 过滤。
3. **用户外键依赖**：后续模块的用户附属表建议引用 `users.id`（外键 `ON DELETE CASCADE` 或按业务 `RESTRICT`）；查询正式业务统计请过滤 `users.is_demo = false`，不要删除演示账号。注销逻辑当前为软删除（`status='deleted'`），后续模块读取用户时需检查 `status`。
4. **权限点依赖**：后台新页面/接口请复用 `app/services/seed_service.py` 的 `PERMISSIONS` 与 `require_permission`（已有 `products:view/manage`、`knowledge:*`、`agents:manage`、`recommendation:manage`、`content:manage`、`membership:manage`、`commerce:manage`、`settings:manage`、`audit:view`），避免重复定义不同编码。新增权限点需幂等加入种子并写新迁移或种子补插。
5. **前端契约依赖**：前端业务页面调用后端必须走 `apps/client/src/utils/request.ts`（不要另写裸 `fetch`/`uni.request` 绕过统一令牌与错误处理）；管理后台走 `apps/admin/src/utils/request.ts`。`FeatureFlags` 中 `ai_analysis` 等开关在第三阶段接口上线时由后端 `/meta/config` 同步改为 `true`（需修改 `app/api/v1/endpoints/meta.py` 硬编码的 False）。
6. **存储目录依赖**：`packages/design-tokens/tokens.json` 是颜色/字体/间距的唯一源；修改颜色需同步 `apps/client/src/styles/tokens.scss` 与 `apps/admin/src/styles/tokens.css`。`components/Hb*` 若改名或改 Props 会影响全部 42 页，第二阶段深化时优先保持 Props 向后兼容或在分支内一次性改完并跑 `npm run type-check` + Vitest。

## 9. 模拟数据所在位置

- **演示报告/推荐/养护快照（独立演示数据）**：`data/demo/demo_snapshot.json`（JSON 内含明确的演示说明字段），由后端 `app/services/demo_service.py` 读取，通过 `GET /api/v1/demo/overview` 提供，且**仅当 `DEMO_MODE=true` 且当前登录用户 `is_demo=true`** 时返回；响应固定带 `data_label="演示数据"`。前端首页、推荐页、报告页等通过 `stores/app.ts` 拉取并渲染 `<HbTag>演示数据</HbTag>` / `<HbModeBanner>` 标识。
- **演示账号种子**：`app/services/seed_service.py` 中 `user_no="HXDEMO0001"`、`is_demo=True` 的独立数据库用户（账号 `demo@hairbee.local`，密码由 `DEMO_USER_PASSWORD` 配置；密码入口拒绝登录该账号，只允许 `/auth/demo` 进入）。
- **前端本地常量/示例（非正式业务数据）**：
  - 问卷题目与选项：`apps/client/src/constants/questionnaire.ts`（业务问卷结构基线）。
  - 成分科普示例词条：`apps/client/src/constants/ingredients.ts`（用于成分查询/详情路由骨架演示，非商品功效宣称）。
  - 各骨架页（商品分类/详情/对比、积分、优惠券、会员等）中用于展示卡片样式的**本地静态占位示例**仅存在于对应 `.vue` 文件内，未写入正式数据库、未冒充真实商品或用户数据；第二阶段及对应业务任务接入真实 API 时应替换这些本地数组（并保留加载/空/错误三态）。
  - 前端 Mock 适配层约定：后续接入尚未联调接口时，Mock 数据须放入 `src/mocks/` 或独立适配层模块并加 `VITE_USE_MOCK` 开关，不要直接写死在正式业务组件中（第一阶段骨架页中的静态展示数组合并时应逐步抽离）。

## 10. 已知问题

1. 共享开发库 `hairbee` 曾被外部任务测试清空 `admin_users`/`roles`/`permissions` → 本任务本地 `.env` 已切到 `hairbee_foundation`（独立库），`.env.example` 保留标准默认库名 `hairbee`。若他人复用本工作区 `.env` 请注意该本地库名。
2. 本机未安装 Docker，Dockerfile / `docker-compose.yml` 容器构建与启动未实测（YAML 语法已校验通过）。
3. 未在微信开发者工具 GUI 中实机预览小程序；`manifest.json` 的 `mp-weixin.appid` 为空；`dist/build/mp-weixin/app.json` 42 页编译已验证。
4. H5 端令牌使用 `uni.setStorageSync`（映射 localStorage），生产 H5 建议改为 HttpOnly Cookie 并配置 CSP；管理后台同样将管理员令牌存于本地存储，上线前建议加固。
5. 管理员登录密码错误返回 HTTP 403 + `code=40320`（与账号停用同码，测试已锁定），后续若改为 40100 需同步修改 `tests/test_admin.py` 与前端提示。
6. 迁移 `3840f8f1b1ab` 的 `downgrade` 会清除管理员 refresh token（回滚后管理员需重新登录）。
7. `pages.json` 未声明原生 `tabBar`（使用自定义 `HbTabBar` + `reLaunch`），五个 tab 页之间切换会重建页面实例，不会保留原生 tab 的页面栈状态（问卷草稿已用本地存储持久化，不受影响）；小程序端无法直接用 `wx.switchTab`，统一走 `goTab`/`uni.reLaunch`。
8. 后端 pytest 输出 1 条 StarletteDeprecationWarning（TestClient 底层 httpx 弃用提示）；Vitest 运行时打印 Vite CJS Node API 弃用提示，均不影响通过结果。
9. 部分骨架页面（商品/积分/券等）目前含有前端本地静态展示数组（已在第 9 节标明位置），业务任务接入时应替换为 API + Mock 适配层数据。

## 11. 尚未完成功能

- 后端：文件上传与私有存储签名 URL、图片质量检测服务、AI Gateway/视觉/Embedding 适配器、RAG 检索、多 Agent 工作流、异步任务队列（Celery/ARQ 等尚未引入依赖）、分析会话与报告、商品/成分/价格库、推荐算法与反馈、21 天养护/打卡/积分/券/会员/订单（总指令要求不接真实支付或明确模拟模式）、邀请、通知/订阅消息发送、反馈工单、管理端除认证/看板/用户外的运营模块 CRUD。
- 账号：短信验证码发送与手机号绑定接口（前端绑定页当前仅本地格式校验并明确提示未接入短信服务）、微信 AppID/Secret 真实联调。
- 前端：42 页中除第 1 节第 7 条列出的真实接口流程外的深度业务交互与接口联调（属于第二、四、五阶段范围）；自动化 E2E 仅覆盖主链路，未覆盖 42 页逐页全按钮点击；小程序端未做微信开发者工具/真机回归。
- 部署与运维：Docker 容器实测、HTTPS 证书部署、CI 流水线、生产监控告警与备份恢复演练。

## 12. 实际测试结果

全部在本机真实执行，详细输出与未验证清单见 `docs/TEST_REPORT.md`：

- `alembic upgrade head`：`04145425efcc` → `3840f8f1b1ab (head)` 成功。
- 迁移回滚演练（在隔离库 `hairbee_foundation_test` 上）：`downgrade base` → `upgrade head` 成功；插入 `user_type='admin'` 的 refresh token 后 `downgrade -1` → `upgrade head` 成功。
- 后端 `pytest -q`：**23 passed, 1 warning in 72.24s**（独立测试库 `hairbee_foundation_test`）。
- 前端 Vitest `npm run test`：**2 个测试文件、8 个测试全部 passed**。
- 类型检查与构建：用户端 `npm run type-check` 通过；`npm run build:h5` 通过；`npm run build:mp-weixin` 通过且产物 `app.json` 含 42 页；管理后台 `npm run build`（`vue-tsc --noEmit && vite build`）通过。
- 运行进程与健康检查：`uvicorn` 8010、`uni` H5 dev 5173、`admin` dev 5174 全部在跑；`GET http://127.0.0.1:8010/health/ready` 返回 `status=ok`、PostgreSQL ok、pgvector `0.6.2`、Redis `PONG`。
- 接口冒烟（直接请求 8010）：注册/登录/演示登录/`me` 读取与更新/偏好读取/授权列表/演示快照/刷新轮换/旧 refresh 重放 `401(40102)`/伪造令牌 `401(40102)`/非法注册参数 `422(42200)`/后台登录/看板/用户列表全部符合预期。
- 浏览器 E2E（`services/api/.venv/Scripts/python.exe tests/e2e/browser_smoke.py`）：6 组断言全部 PASS（新访客引导→隐私→演示登录→首页含「演示数据」、五栏切换、资料保存后端成功提示、授权列表读取、7 宽度×5 Tab 共 35 次横向溢出为 0、后台登录→看板→用户管理→系统信息），`pageerror = 0`。

## 13. 后续合并注意事项

1. **禁止删除其他模块表与迁移**：合并前 `git diff` 检查所有 Alembic 文件与 `migrations/env.py`，删除任何自动生成的针对 `reco_*` 或其他模块表的 `drop_table` / `alter_column`。多 head 用 `alembic merge heads` 合并。
2. **共享文件冲突处理**：高概率冲突文件包括 `app/models/__init__.py`（新模型导入）、`app/api/v1/router.py`（新路由 include）、`app/core/config.py`（新配置字段）、`app/schemas/`、前端 `src/pages.json`（已含全部 42 页，其他分支新增页面或改 style 时基于这份合并，不要回退成少量页面）、`src/router/navigation.ts`、`src/utils/request.ts`、`src/stores/*`、`src/components/Hb*`、根 `docker-compose.yml` 与两份 `.env.example`。合并时保留并集，不整体覆盖。
3. **管理员看板硬编码特性开关**：`app/api/v1/endpoints/meta.py` 的 `FeatureFlags` 目前 `ai_analysis/knowledge_base/recommendation/care_plan/membership_payment` 写死为 `False`；对应模块上线后应在第三阶段由模型配置/模块就绪状态驱动，或在第六阶段统一改为按配置计算。
4. **权限种子合并**：`seed_service.py` 的 `PERMISSIONS` 与 `ROLE_DEFINITIONS` 已被管理后台 RBAC 使用，其他模块扩展角色权限时追加而非重排编码；`seed_service.py` 依赖显式关联表插入逻辑，不要改回直接 append ORM relationship 造成唯一键冲突。
5. **前端页面替换边界**：第一阶段为满足「42 页面路由注册与全部按钮可用」在 42 个 `.vue` 中提供了基线页面，其中部分骨架页包含本地静态展示数组（见第 9 节）。第二、四、五阶段在其分支替换为正式业务组件时，请保留 `<HbPage>` 的安全区/导航结构、`request.ts` 调用方式与「演示数据」标识逻辑。
6. **Mock 数据清理**：联调阶段若其他任务使用 Mock 适配层，第六阶段合并前需全局检索 Mock 开关与硬编码 URL，确认正式模式（`VITE_APP_MODE=production`、`DEMO_MODE=false`）下无 Mock 残留。

## 14. 当前代码所在分支或工作目录

- **工作目录**：`D:\新建文件夹 (2)\2026-12-23-18-54-50\hairbee`（本任务独立工作区，未复制到其他目录）。
- **Git 仓库**：在该目录内初始化（`git init -b feature/01-foundation`），本地仓库配置 `user.name=HairBee Dev`、`user.email=dev@hairbee.local`（仅 repo 级配置）。
- **当前分支**：`feature/01-foundation`。未创建也未合并 `feature/02-*` 至 `feature/05-*` 分支，未执行 `git merge` / `git rebase` 到其他分支，未向任何远程仓库推送，未部署生产环境。
- **本地 `.env` 与数据隔离**：真实 `.env` 已被 `.gitignore` 排除（未提交）；本任务本地后端 `.env` 连接专用开发库 `hairbee_foundation`，测试连接专用测试库 `hairbee_foundation_test`。

## 15. 对应提交记录或可交付源码位置

- 可交付完整源码位置（含全部测试与文档）：`D:\新建文件夹 (2)\2026-12-23-18-54-50\hairbee`（Git 分支 `feature/01-foundation`，提交记录可通过 `git log --oneline` 查看；提交哈希见本节下方补充）。
- 其他任务可按 `git clone "D:/新建文件夹 (2)/2026-12-23-18-54-50/hairbee" -b feature/01-foundation` 获取本任务分支的干净源码（不含 `.env`、虚拟环境与 `node_modules`）。
- 提交记录补充：首次完整交付提交 `ed2ded564565e954bd9def5bff0e47ef21d5f10f`（分支 `feature/01-foundation`，包含全部源码、测试与上述文档）；本行哈希记录由紧随其后的交接文档提交补充。
