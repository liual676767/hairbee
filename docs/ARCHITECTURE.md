# 系统架构设计（ARCHITECTURE）

## 1. 总体架构

采用「前后端分离 + 模块化单体后端」架构，按业务能力分包，后续可在 AI Gateway 或异步任务压力下独立拆出 Worker 进程。

```text
微信小程序 / H5 / PC演示（uni-app Vue3 TS Pinia）
        │  HTTPS / HTTP，统一 /api/v1，Bearer Token，X-Request-ID
        ▼
Nginx / 前端 Vite 代理 ───────────────► 管理后台（Vue3 + Element Plus + ECharts）
        │
        ▼
FastAPI 应用层（main.py）
  ├─ 中间件：CORS（显式来源）、请求上下文/耗时日志、统一安全响应头、GZip
  ├─ 路由层 api/v1/endpoints：参数解析与响应序列化，不写业务规则
  ├─ 服务层 services：认证、用户、管理员、演示快照、种子数据（承载事务与业务规则）
  ├─ 核心层 core：Settings 集中配置、asyncpg 连接池、Redis、JWT/bcrypt、限流、异常体系、JSON 日志
  ├─ 模型层 models：SQLAlchemy 2 声明式 ORM（Mapped 类型标注）
  └─ 预留包：agents / workflows / knowledge / recommendation / providers / tasks（第三阶段起填充）
        │
        ├──► PostgreSQL 16 + pgvector（持久化、后续向量检索）
        └──► Redis（登录/注册限流计数、后续缓存与任务状态）
```

## 2. 关键工程决策

1. **分层与依赖注入**：控制器通过 `DbSession`、`CurrentUser`、`CurrentAdmin`、`require_permission(...)` 获取依赖；服务层只接收 `AsyncSession` 与普通参数，不依赖 HTTP Request/Response 对象，便于单元测试与复用。
2. **异步数据库**：使用 `sqlalchemy.ext.asyncio` + `asyncpg`，连接池默认池大小 10、溢出 10、`pool_pre_ping=True`；Alembic 迁移在异步引擎连接内执行 `run_sync`。
3. **多态刷新令牌主体**：`refresh_tokens.user_id` 不加单一外键（因为主体可以是 `users.id` 或 `admin_users.id`），配合 `user_type`（`user`/`admin`）区分主体，由服务层校验主体存在与状态。该调整已由迁移 `3840f8f1b1ab` 落地。
4. **双令牌认证**：访问令牌 JWT（默认 30 分钟，`type=access`），刷新令牌 JWT（默认 7 天，`type=refresh`，含 `jti`）。数据库只保存 `SHA-256` 哈希；刷新时行级锁 `with_for_update()` 校验并立即轮换，旧令牌重放返回 `401 / 40102`。
5. **统一响应与异常**：成功返回 `{"code":0,"message":"...","data":...,"request_id":"..."}`；错误保持相同信封并通过 HTTP 状态码 + 业务 `code` 双重表达。422 参数校验错误也转换为统一结构（`code=42200`）。绝不向客户端返回堆栈。
6. **请求 ID 与结构化日志**：中间件接收或生成 `X-Request-ID`，写入 `contextvars` 贯穿日志，响应头 `X-Request-ID` 与响应体 `request_id` 同时返回；日志默认 JSON 格式，包含时间、级别、模块、请求路径、状态码、耗时和请求 ID，不记录密码或令牌。
7. **限流**：基于 Redis 固定窗口计数（键含 `rate_limit:{scope}:{ip}` 与 TTL），Redis 不可用时降级放行并记录警告，避免缓存故障扩大为全站不可用。
8. **时间规范**：存储统一 UTC `TIMESTAMPTZ`，业务计算与展示通过 `app/utils/timeutil.py`（后端）与 `Intl.DateTimeFormat('Asia/Shanghai')`（前端）转换为北京时间。

## 3. 用户端架构

- **设计令牌**：`packages/design-tokens/tokens.json` 为唯一源，`tokens.scss` 与 `apps/admin/src/styles/tokens.css` 与之同步。
- **通用组件**：`HbPage`（状态栏占位、导航栏、安全区、底部 tab 占位）、`HbNavBar`（处理微信胶囊避让与返回）、`HbTabBar`（五栏，中间凸起圆形检测按钮，reLaunch 切换避免栈溢出）、`HbButton`、`HbCard`、`HbTag`、`HbEmpty`、`HbModeBanner`、`HbSectionHead`、`HbBarChart`（纯 view 兼容微信小程序，不依赖 DOM canvas）。
- **为什么使用自定义 `HbTabBar` 而非原生 `tabBar`**：原生 `tabBar` 难以实现中间凸起品牌扫描圆钮和完全一致的 H5 安全区表现；当前 `pages.json` 不声明 `tabBar`，五个主页面通过 `<HbPage tab="...">` 渲染统一自定义导航并用 `uni.reLaunch` 切换。页面底部预留 `hb-tab-spacer` + `env(safe-area-inset-bottom)`，避免遮挡。
- **请求封装**：`src/utils/request.ts` 基于 `uni.request`（兼容小程序），自动拼接 `VITE_API_BASE_URL`（以 `/api/v1` 结尾），附加 `Authorization`，默认超时 15s；网络错误、超时、401/403/429/5xx 映射为 `ApiError`（区分 `network`/`timeout`/`http`），401 时清理失效凭证并跳转登录，业务错误经 `describeError` 转中文提示。
- **平台适配层**：`src/adapters/platform.ts` 集中封装登录、选图、分享、支付、订阅消息等平台差异入口，业务组件不直接写平台专有判断。
- **状态管理**：`stores/app.ts`（运行模式、隐私同意、引导标记、演示快照）、`stores/user.ts`（用户、资料、偏好、令牌）、`stores/detect.ts`（照片草稿、本地质量检查标记、9 步问卷答案本地草稿持久化）。

## 4. 管理后台架构

- Vue Router `createWebHashHistory`（避免静态服务器额外 rewrite 要求），路由守卫检查登录令牌。
- Pinia `stores/auth.ts` 维护管理员信息与权限；Axios 实例封装 `/api/v1` 请求、Bearer 注入、401 自动跳转登录与 Element Plus 中文错误提示。
- `AdminLayout` 左侧深色侧边栏（`#25211F`），页面包括登录、运营看板（ECharts 近 14 天注册趋势、真实统计卡片、模块状态）、用户管理（分页、筛选、脱敏列表、详情抽屉）、系统信息（`/health/ready` 与模块状态展示）。
- 看板数据全部来自 `GET /api/v1/admin/dashboard/overview` 的真实 SQL `COUNT` 与日期聚合，未接入业务模块在 `module_status` 中如实返回 `status="phase2"`（前端展示为「后续阶段开放」标签）并在页面标注「未上线」，不伪造业务数据。

## 5. 部署拓扑

- 开发：本机进程直连 `127.0.0.1:55432`（PostgreSQL）与 `127.0.0.1:56379`（Redis），前端通过 Vite proxy `/api` → `http://127.0.0.1:8010`。
- Docker Compose：`client`（80）和 `admin`（80）分别对外映射 `5173`、`5174`，内部 Nginx 将 `/api/` 反向代理到 `api:8000`，数据库与 Redis 不暴露公网。
- 生产参考：`deploy/nginx/hairbee.conf` 提供 HTTPS、安全响应头、API 反代与静态缓存示例。
