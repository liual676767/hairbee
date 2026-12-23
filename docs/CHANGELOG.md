# 更新日志（CHANGELOG）

所有显著变更记录在此文件，时间均按北京时间（UTC+8）记录。

## [0.1.0] - 2026-12-23（第一阶段工程基座 · 分支 `feature/01-foundation`）

### 新增（Added）

- 项目 Monorepo 骨架、`packages/design-tokens`（蜜桃玫红/蜜桃橙/蜂蜜金令牌与 CSS/SCSS 变量）与 `packages/shared-types` 跨端类型定义。
- 统一环境变量模板（根 `.env.example`、`services/api/.env.example`）、`.gitignore`、锁定的 Python 依赖（`requirements.txt`、`requirements.lock.txt`、`requirements-dev.txt`）及前端 `package-lock.json`。
- 本地开发环境：PostgreSQL 16 + pgvector 0.6.2（端口 `55432`）、Redis（端口 `56379`）；无 Docker Windows 脚本 `scripts/local_services.py`。
- Docker 部署编排 `docker-compose.yml`、PostgreSQL 初始化 SQL、FastAPI/Client/Admin 三份 Dockerfile、容器内与服务器 Nginx 反代配置。
- FastAPI 基础设施：pydantic-settings 配置、异步 SQLAlchemy 连接池、Alembic 异步迁移环境、统一响应/异常封装、JSON 结构化日志与请求 ID、安全响应头与显式 CORS、Redis 限流。
- 认证与权限：bcrypt 密码哈希、JWT 双令牌与刷新令牌哈希落库轮换吊销、用户注册/登录/登出/刷新/演示登录/微信登录逻辑、RBAC（14 权限点 + 3 预置角色）与审计日志。
- 用户基础数据接口：`/users/me`（GET/PATCH/PUT/DELETE）、洗护偏好 GET/PUT、授权记录 GET/POST（支持个性化推荐授权开关与撤回）、`/meta/config`、`/demo/overview`。
- 管理后台接口与页面：登录/令牌/权限校验、真实统计运营看板（ECharts）、用户脱敏分页搜索与详情、系统运行状态页。
- 用户端 uni-app Vue3 工程：10 个 `Hb*` 通用组件、自定义五栏 `HbTabBar`（中间凸起检测圆钮）、平台适配层、统一 `uni.request` 封装与中文错误映射、Pinia 状态、演示/正式双模式切换。
- 42 个用户端页面路由注册与对应 `.vue` 页面；其中启动/引导/隐私/登录/首页/检测引导/上传本地质检/问卷草稿/个人中心/资料偏好/隐私授权/设置/注销流程具备本地或真实接口交互，其余页面为明确标注阶段的骨架与本地交互，不冒充 AI 结果。
- 测试：后端 pytest 23 项、前端 Vitest 8 项、可复跑的 Python Playwright 冒烟脚本 `tests/e2e/browser_smoke.py`。
- 文档：README、docs 下 10 份规范文档、`docs/handover/01-foundation.md` 交接文档与多张实测截图。

### 修复（Fixed）

- 修复管理员刷新令牌外键冲突（迁移 `3840f8f1b1ab`），并在其 `downgrade` 中清理非用户刷新令牌以支持安全回滚。
- 修复角色权限关联重复插入导致的 `role_permissions` 唯一键冲突。
- 修复 H5 `router.base="./"` 导致的 reLaunch URL 不变问题（改为 `/` 并使用自定义 `HbNavBar`）。
- 修复引导页 swiper 高度溢出、首页 Hero 标题挤压插画、检测草稿跨会话污染与部分确认弹窗英文 `Cancel` 按钮问题。
- 隔离测试数据库（`hairbee_foundation_test`）与本地开发数据库（`hairbee_foundation`），避免共享 `hairbee` 库被并行任务测试清理时互相影响。
- Docker Compose `api` 服务不再强依赖未提交到 Git 的 `services/api/.env` 文件。

### 配置约定（Model Configuration）

- 预留 `DEEPSEEK_TEXT_MODEL=deepseek-v4-flash`（第三阶段接入，模型 ID 以实际服务商配置为准），视觉与 Embedding 模型独立配置变量，第一阶段未产生任何真实模型调用或费用。
