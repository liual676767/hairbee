## HairBee v0.3.0-rc.2 · 未发布的测试候选

🟡 部分完成。新增账户养护笔记、顾问会话目录及存储、新照片到期清理与失败重试。修复问卷版本关联写入和注销清理。仅使用隔离库和测试素材。真实模型、商品审核、云端部署与正式验收尚未完成。详见 [RC2 验收](docs/phase3/30-rc2.md)。

## HairBee v0.3.0-rc.1 · 第三阶段测试候选

🟡 部分完成。Pages 继续使用原演示版本。独立候选包含账户会话校验、照片与问卷授权、模型预算、任务与计划同步、运营指标和部署保护。没有完成真实模型、商品审核或正式上线。详见 [阶段审计](docs/phase3/00-current-state-audit.md)、[接口矩阵](docs/phase3/01-api-integration-matrix.md)、[部署与恢复](docs/phase3/04-production-deployment.md)。

本地使用隔离 PostgreSQL + pgvector 和 Redis，按 services/api/requirements.txt 安装依赖，配置数据库连接后运行 python scripts/integration_init_db.py。apps/web 运行 npm ci，设置 VITE_API_MODE=remote 并 npm run build。返回 services/api 启动 python -m uvicorn app.main:app --host 127.0.0.1。无图问卷需 MIN_PHOTOS=0 且 REQUIRED_PHOTO_VIEWS 为空。禁止使用测试库运行生产或把密钥写入客户端。

## HairBee v0.2.0 · 第二阶段

[手机演示](https://liual676767.github.io/hairbee/) 使用浏览器本地演示数据。请用测试图片，演示结果不代表模型诊断或真实商品背书。后台与数据库独立部署。

进入 apps/web，执行 npm ci、npm run typecheck、npm run build 和 npm run preview。默认使用相对资源路径和 hash 路由。安装 Edge 后可执行 node scripts/release-mobile.mjs 回归六种手机尺寸，结束后预览自动关闭。

[分支与集成验收记录](apps/web/PHASE2-ACCEPTANCE.md)记录发布前快照。生产模式使用 VITE_API_MODE=remote，接口前缀 /api/v1。真实 AI、短信、商品库和用户数据需单独配置和验收。

# 发小蜜 HairBee

> 懂你的发质，选对每一次洗护。
> 首届宁夏智能体创新应用大赛 · 面向个人的 OPC 轻创孵化赛道参赛项目。

## 🌐 在线体验（GitHub Pages 静态演示版）

**访问地址：<https://liual676767.github.io/hairbee/>**

- 由 GitHub Actions 自动构建并发布 `apps/web`（发小蜜用户端 H5，Vue 3 + Vite）。
- 静态演示版使用浏览器端内置的 mock 适配层（`VITE_API_MODE=mock`），**无需任何本地或云端服务器**，打开即可完整体验：首页、拍照检测（可跳过照片）、8 题发质问卷、分析过程与发质报告、产品推荐/详情、成分速查、AI 顾问对话、历史报告、21 天养护打卡、收藏与个人中心演示数据。
- 数据保存在浏览器本地（localStorage），仅用于演示，不代表真实 AI 分析；**真实的 AI 图像分析、DeepSeek 调用、PostgreSQL/pgvector、Redis 队列、管理后台与智能体监控需要部署服务端**（见 `docs/`），不属于 GitHub Pages 能力范围。
- 部署工作流：`.github/workflows/deploy-pages.yml`（`main` 分支 `apps/web/**` 变更自动触发，也可手动 `workflow_dispatch`）。

---

本仓库当前处于 **第一阶段（工程基座与全栈通信）**，开发分支：`feature/01-foundation`。
第一阶段交付完整的工程骨架、统一设计令牌与组件库、42 个用户端页面路由与五栏导航、JWT 认证与权限、Alembic 数据库迁移、PostgreSQL + pgvector + Redis 接入、独立演示模式、Vue3 管理后台基座，以及 Windows / Docker 启动与部署配置。

> 如实说明边界：AI 视觉分析、RAG 知识库、推荐算法、养护计划、积分/会员/支付等属于第二至第五阶段，当前未标记为已完成，对应页面明确提示阶段边界或仅加载带“演示数据”标识的预置快照，绝不冒充真实 AI 分析结果。

---

## 1. 仓库结构

```text
hairbee/
├── apps/
│   ├── web/                   # 用户端 H5 体验版（Vue3 + Vite，mock / remote 双适配）：GitHub Pages 静态演示的构建源
│   ├── client/                # uni-app + Vue3 + TS + Pinia 用户端（H5 / 微信小程序）
│   ├── admin/                 # Vue3 + TS + Vite + Element Plus + ECharts 管理后台
│   ├── web-admin/             # OPC 智能运营中心（Vue3 + Element Plus + ECharts + Pinia）
│   ├── web-user-center/       # 用户中心 Web（Vue3 + Vite）：收藏/积分/会员/邀请/通知等，含 Vitest 与 Playwright 测试
│   ├── ai-web/                # 第三阶段 AI 联调前端（uni-app H5）
│   └── miniprogram/           # 微信小程序（uni-app），默认 mock 演示数据，可切 remote 接统一后端
├── services/api/              # FastAPI + SQLAlchemy 2 异步服务端
│   ├── app/{api,core,models,schemas,services,agents,workflows,knowledge,recommendation,providers,tasks,utils}
│   ├── migrations/            # Alembic 迁移
│   ├── scripts/seed.py        # 角色/权限/管理员/演示账号幂等初始化
│   └── tests/                 # pytest 接口与安全测试（23 项）
├── packages/
│   ├── design-tokens/         # 统一颜色/字体/间距/圆角/阴影令牌
│   └── shared-types/          # 跨端 TypeScript 类型契约
├── data/demo/                 # 独立演示快照（显著标注“演示数据”）
├── deploy/                    # Nginx 与 PostgreSQL 初始化 SQL
├── scripts/                   # Windows 一键初始化、启动、数据库与接口测试脚本
├── docs/                      # 10 份项目文档 + handover/ 并行任务交接文档
├── docker-compose.yml         # PostgreSQL(pgvector)/Redis/API/Client/Admin 编排
└── .env.example               # 环境变量模板（真实 .env 已 gitignore）
```

## 2. 环境要求

- Node.js >= 20（本机实测 Node 22 系列 npm 可用）、npm >= 10
- Python 3.12（兼容 3.11），推荐安装 `uv` 加速虚拟环境与依赖安装
- Docker Desktop + Docker Compose v2（推荐方式；本开发机未安装 Docker，另提供无 Docker 本地运行方案）
- 微信开发者工具（用于微信小程序预览，导入目录为 `apps/client/dist/build/mp-weixin`）

## 3. 环境变量

1. 复制根目录 `.env.example` 为 `.env`（供 Docker Compose 读取）。
2. 复制 `services/api/.env.example` 为 `services/api/.env`（供本地 uvicorn / alembic 读取）。
3. 修改 `SECRET_KEY`、管理员密码、数据库密码等占位值。所有 `.env` 均已加入 `.gitignore`。

常用变量说明：

| 变量 | 默认值 | 说明 |
|---|---|---|
| `DATABASE_URL` | `postgresql+asyncpg://hairbee:hairbee_dev@127.0.0.1:55432/hairbee` | 异步 SQLAlchemy 连接串 |
| `REDIS_URL` | `redis://127.0.0.1:56379/0` | 缓存与限流 Redis |
| `DEMO_MODE` | `true` | `true` 开放演示登录与演示快照；`false` 关闭并隔离演示账号 |
| `SECRET_KEY` | 占位值 | JWT 签名密钥，生产必须替换为 >= 32 位随机串 |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | `30` | 访问令牌有效期（分钟） |
| `REFRESH_TOKEN_EXPIRE_DAYS` | `7` | 刷新令牌有效期（天），数据库记录哈希并支持轮换吊销 |
| `CORS_ORIGINS` | 5173/5174 本地来源 | 逗号分隔的显式跨域来源 |
| `AUTO_BOOTSTRAP_ADMIN` | `true` | 首次启动无管理员时创建引导管理员 |
| `DEEPSEEK_TEXT_MODEL` | `deepseek-v4-flash` | 文本模型配置项（第三阶段接入，模型 ID 以实际服务商配置为准） |
| `VISION_MODEL` / `EMBEDDING_MODEL` | 空 | 视觉与向量模型独立配置，不默认 DeepSeek 文本模型支持图片输入 |

## 4. 安装依赖与初始化数据库

### 方式 A：Docker Compose（推荐）

```bash
cp .env.example .env
docker compose up -d --build
```

Compose 启动 `postgres`（`pgvector/pgvector:pg16`）、`redis`、`api`、`client`（H5 构建 + Nginx）、`admin`（Vite 构建 + Nginx）。API 容器启动时自动执行 `alembic upgrade head` 与 `python scripts/seed.py`。

> 本开发机未安装 Docker，Compose 配置已通过 PyYAML 语法解析校验，容器实际构建与启动标记为 **未验证**。

### 方式 B：Windows 本机无 Docker（已在本次开发实测）

1. 安装后端依赖并准备本地 PostgreSQL 16（含 pgvector）：

```powershell
cd services/api
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
cd ..\..
```

2. 准备 Redis：下载 Windows 版 Redis（本机使用 Redis 5.0.14.1 便携版），解压到 `tools/redis/`（`redis-server.exe` 位于 `tools/redis/` 下）。

3. 一键启动本地 PostgreSQL + pgvector（端口 `55432`）和 Redis（端口 `56379`）并建库：

```powershell
services\api\.venv\Scripts\python.exe scripts\local_services.py
```

> 说明：Windows 中文路径会导致 `initdb` 编码失败，脚本自动将 pgserver 自带二进制复制到 `%LOCALAPPDATA%\HairBee\pg`，数据目录为 `%LOCALAPPDATA%\HairBee\pgdata`，不会删除已有数据。
>
> 多任务并行开发隔离提醒：若多个并行任务共用同一台机器的 PostgreSQL，请为各自任务在 `services/api/.env` 设置独立的库名（本任务本地开发使用 `hairbee_foundation`），避免其他任务测试脚本清理 `hairbee` 开发库时清空管理员或角色数据。pytest 固定使用独立的 `hairbee_foundation_test`（自动创建）。

4. 执行迁移与种子数据：

```powershell
powershell -ExecutionPolicy Bypass -File scripts\init-db.ps1
```

## 5. 启动服务

### 一键启动（Windows）

```powershell
# 确保本地 PostgreSQL / Redis 已运行（无 Docker 时先运行 scripts/local_services.py）
powershell -ExecutionPolicy Bypass -File scripts\start-dev.ps1
# 或双击 scripts\start-dev.bat
```

也可以分别手动启动：

```bash
# 1) 后端 API（http://127.0.0.1:8010，Swagger 文档 /docs）
cd services/api
.venv/Scripts/python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8010 --reload

# 2) 用户端 H5（http://127.0.0.1:5173）
cd apps/client
npm ci
npm run dev:h5

# 3) 管理后台（http://127.0.0.1:5174）
cd apps/admin
npm ci
npm run dev
```

### 微信小程序运行

```bash
cd apps/client
npm run build:mp-weixin        # 或开发监听：npm run dev:mp-weixin
```

用微信开发者工具导入 `apps/client/dist/build/mp-weixin`，AppID 可使用测试号（正式联调需在 `src/manifest.json` 填写真实 AppID，并在后端 `.env` 配置 `WECHAT_APP_ID` / `WECHAT_APP_SECRET`，同时在微信公众平台配置 request 合法域名）。当前本机已验证 `build:mp-weixin` 编译成功且 `app.json` 包含全部 42 个页面；未在微信开发者工具 GUI 内实机预览。

### 演示账号与后台账号（本地开发默认值）

- 用户端演示入口：登录页点击「一键进入演示账号」，或账号 `demo@hairbee.local`（仅限从演示入口进入，密码入口会拒绝演示账号以保护隔离性）。演示编号 `HXDEMO0001`。
- 管理后台：`http://127.0.0.1:5174`，默认用户名 `admin`，密码取自你本地 `.env` 的 `ADMIN_BOOTSTRAP_PASSWORD`。`.env.example` 与 `docker-compose.yml` 里的值只是**占位示例**：`APP_ENV=production` 时服务端会拒绝启动（强制要求 `AUTO_BOOTSTRAP_ADMIN=false`、改掉默认口令、强 `SECRET_KEY` 与非通配 `CORS_ORIGINS`）；开发环境也请首次启动前改成自己的密码。

## 6. 演示模式与正式模式切换

- 用户端：「我的 → 设置与安全 → 运行模式」可在 `演示模式` 与 `正式模式` 间切换（写入本地偏好并重新拉取 `/meta/config` 与对应会话）。
- 构建期模式：`.env.development`、`.env.demo`（`npm run build:h5:demo`）、`.env.production`。
- 服务端强制开关：将 `DEMO_MODE=false` 后，`POST /api/v1/auth/demo` 与演示刷新/快照访问返回 `403`（业务码 `40310`），演示快照不与正式报告混存。

## 7. AI 模型接入说明（预留配置，第三阶段接入）

- 文本模型：优先 DeepSeek 系列，默认模型名 `DEEPSEEK_TEXT_MODEL=deepseek-v4-flash`，密钥通过 `DEEPSEEK_API_KEY` 或 `AI_GATEWAY_BASE_URL` 注入服务端；绝不写入前端。
- 视觉模型：单独配置 `VISION_API_BASE_URL`、`VISION_API_KEY`、`VISION_MODEL`，未配置时视觉识别适配器必须返回明确未配置错误，不得用随机数或固定结果冒充。
- 向量模型：单独配置 `EMBEDDING_API_BASE_URL`、`EMBEDDING_API_KEY`、`EMBEDDING_MODEL`、`EMBEDDING_DIMENSION`，入库向量列维度变更须通过新的 Alembic 迁移完成。

## 8. 测试与构建

```bash
# 后端（使用第一阶段专用测试库 hairbee_foundation_test，不存在时自动创建并启用 vector）
cd services/api
.venv/Scripts/python.exe -m pytest -q

# 前端单元测试（Vitest）
cd apps/client
npm run test
npm run type-check
npm run build:h5
npm run build:mp-weixin

# 管理后台（构建内含 vue-tsc 类型检查）
cd apps/admin
npm run build

# 运行中的接口冒烟（PowerShell）
powershell -ExecutionPolicy Bypass -File scripts\test-api.ps1
```

## 9. 服务器部署

详见 [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md) 与 [deploy/nginx/hairbee.conf](deploy/nginx/hairbee.conf)。生产部署必须设置 `DEMO_MODE=false`（比赛演示环境除外）、`APP_ENV=production`、强随机 `SECRET_KEY`、非默认管理员密码，并使用 HTTPS。
