# 集成报告（第六阶段 / 发小蜜 HairBee）

> 集成目录：`D:\新建文件夹 (2)\integration\hairbee-v1`
> 集成分支：`integration/hairbee-v1`（基于第一阶段 `ed2ded5` / `a3f9899`）
> 完成时间：2026-12-23
> 结论：**五个阶段成果全部保留并可运行；统一入口核心链路已实跑打通；仍有未合并项与并发修改风险，见 `REMAINING_TASKS.md`。**

## 1. 结论摘要

| 维度 | 状态 |
|---|---|
| 五阶段代码是否全部保留 | ✅ 全部保留（阶段三 `app/models.py` 仅**原样移动**为 `app/models/ai_models.py`；其余源文件零改写或仅最小适配） |
| 版本库入库 | ✅ 已补全：提交 `3cf1007` 将三/四/五阶段的源码、测试、迁移（原始内容）并入 Git；`f28f8e1` 把 `app/main.py` 与 `app/models/__init__.py` 恢复为不含并发引用的干净版，`git archive HEAD` 干净检出 591 个文件、四套测试共 223 项可收集（52+124+24+23）；⚠️ 并发工作流的在途改动与阶段七/八/十新模块（25 个修改 + 54 个未跟踪条目）仍为工作区未提交状态，HEAD 干净检出不含这些在途模块（见 `REMAINING_TASKS.md` §0「22:10 关键处置」与「22:20 收尾」） |
| 统一后端入口 | ✅ `services/api/app/main.py`（`create_app` + `HAIRBEE_MODULES` 选择性挂载；单模块委托原入口） |
| 统一认证 | ✅ 第一阶段权威 + 第五阶段桥接（`dependency_overrides`），第五阶段自身认证保留在独立入口 |
| 统一错误信封 | ✅ 双形态（`{code,message,data,request_id}` + `{"error":{code,message,details}}`） |
| 核心业务链路 | ✅ 实跑通过（注册→建任务→照片→问卷→多智能体→报告→个人中心同步→越权拦截），使用 **stub provider**，未接真实模型密钥 |
| 数据库 | ⚠️ 部分合并：同库 + 前缀隔离 + 幂等初始化脚本；`users`/`uc_users`、`reports`/`uc_reports` 仍为两套表，无历史数据迁移 |
| 前端 | ⚠️ 部分合并：第二阶段（视觉权威）根 SPA + 第五阶段（22 页）`/user-center` 子应用（统一模式认证已接线）；第一阶段 uni-app 与第三阶段联调前端未接线；第二阶段仍为 mock 数据源 |
| 知识库 | ❌ 未合并（第三阶段内嵌 10 篇 vs 第四阶段 `reco_kb_*` 53 篇并存） |
| 并发风险 | ⚠️ 另一条工作流（第七阶段 OPC 运营中心）正在同一目录写入，已影响默认模块下的第一阶段测试（见第 6 节） |

## 2. 交付物清单

### 2.1 新增（第六阶段接线层，不改写任何阶段实现）
| 路径 | 作用 |
|---|---|
| `services/api/app/main.py` | 统一 FastAPI 入口（模块选择 / 认证桥接 / 统一信封 / 两套前端静态托管） |
| `services/api/app/integration/env.py` | 数据库 URL 归一（`HAIRBEE_DATABASE_URL` → 同步/异步 + 各阶段变量）与模块解析 |
| `services/api/app/integration/envelope.py` | 统一错误信封（双形态）与覆盖型异常处理器 |
| `services/api/app/integration/auth_bridge.py` | 第一阶段 JWT → 第五阶段个人中心身份桥接 + `GET /api/v1/auth/me` 兼容端点 |
| `services/api/app/integration/models.py` | `integration_analysis_links` 归属表（独立 `DeclarativeBase`，幂等 DDL） |
| `services/api/app/integration/report_bridge.py` | 第三阶段报告 → `uc_reports` 的确定性投影（幂等 upsert） |
| `services/api/app/integration/analysis_router.py` | `/api/v1/user-center/analyses/*` 登录用户分析桥接（8 个端点，直接复用第三阶段路由函数） |
| `services/api/scripts/integration_init_db.py` | 统一库初始化 / 升级（幂等，只增不删，禁止 DROP/TRUNCATE/ALTER） |
| `services/api/scripts/integration_smoke.py` | 统一入口核心链路冒烟（真实 HTTP + stub provider） |
| `services/api/scripts/integration_static_check.py` | 静态挂载与路由优先级自检（不连库、不跑 lifespan） |
| `scripts/start-unified.ps1` | 一键启动（初始化 / 构建 / 统一 API + 前端托管 / 可选 dev server） |
| `apps/web-user-center/src/api/foundationAuth.ts` | 第一阶段认证适配层（`VITE_AUTH_MODE=foundation` 时启用） |
| `apps/web-user-center/.env.unified` | 统一模式构建环境（`VITE_AUTH_MODE=foundation`） |
| `apps/web-user-center/playwright.unified.config.ts` | 统一模式 E2E 配置（独立 `tests/e2e-unified/` 目录，不干扰默认 9 条独立模式用例） |
| `apps/web-user-center/tests/e2e-unified/unified-mode.spec.ts` | 统一模式浏览器 E2E：U1 重定向/账号规则/邮箱注册/桥接开通、U2 错误密码与重新登录、U3 清令牌后重新拦截 |
| `services/api/scripts/integration_ui_e2e.py` | 统一模式 E2E 编排器（独立库 `hairbee_v1_ui_e2e`、Redis DB 8、端口 8138，不触碰开发库） |

### 2.2 保留的原始入口（内容零改动）
`services/api/app/main_foundation.py`（第一阶段）、`app/main_ai.py`（第三阶段）、`app/main_user_center.py`（第五阶段，仅 `WEB_DIST_DIR` 增加 `UC_WEB_DIST_DIR` 覆盖且默认值不变）。

### 2.3 最小适配（逐项记录在 `MERGE_CONFLICTS.md`）
`app/models/ai_models.py`（原 `app/models.py` 移动）、`app/models/__init__.py`、`app/recommendation/__init__.py`、`migrations/env.py`、`pytest.ini`、`requirements*.txt`、`tests/**`（按阶段分目录）、`apps/web-user-center/{src/router.ts, src/api/index.ts, src/views/LoginView.vue, package.json, tests/e2e/serve.mjs}`（`LoginView.vue` 仅按 `AUTH_MODE` 切换账号规则/演示账号/邀请码，默认分支零变化，见冲突 C-18）。

### 2.4 文档
`docs/INTEGRATION_REPORT.md`（本文）、`docs/MERGE_CONFLICTS.md`、`docs/UNIFIED_API.md`、`docs/DATABASE_MERGE.md`、`docs/REMAINING_TASKS.md`；并补齐 `docs/handover/03-ai-agents.md`、`docs/handover/04-recommendation.md`（原集成目录缺失）。

## 3. 统一入口设计要点

1. **模块选择**：`HAIRBEE_MODULES=all|foundation|ai|recommendation|user_center|逗号组合`；单模块时直接委托该阶段原始入口，既有测试语义不变。
2. **认证**：统一入口只挂第一阶段 `/api/v1/auth/*`（bcrypt + JWT 双令牌 + refresh 轮换 + RBAC）；第五阶段 36 个 `/api/v1/user-center/*` 原样挂载，其 `require_auth` 被桥接依赖覆盖；`uc_users` 以 `users.id` 幂等开通（积分账户 / 必需授权 / 邀请码 / 新客券 / 100 蜜豆见面礼 / 欢迎通知）。
3. **错误信封**：所有错误响应同时携带两套字段；成功响应不做统一包装（保留各阶段业务契约）。
4. **静态托管**：`/user-center`（第五阶段统一模式产物 `dist-unified`，先注册）→ `/admin`（第七阶段）→ `/`（第二阶段）；未知 `api/*` 一律 404 JSON，不回落 `index.html`。
5. **诚实性**：未配置真实模型密钥时任务进入 `blocked_config` 并列出待接入服务；微信 / 支付 / 短信 / 邀请奖励固定 503；报告投影标注 `formula: "deterministic-projection/v1"` 与 `assumptions`。

## 4. 验证结果（全部为本次实测）

| 验证项 | 方式 | 结果 |
|---|---|---|
| 第一阶段后端测试 | `pytest tests/foundation`（`HAIRBEE_MODULES=foundation`） | ✅ **23 passed** |
| 第一阶段后端测试（默认 `all`） | `pytest tests/foundation` | ❌ 22 errors —— 由**并发第七阶段 ops 启动钩子**导致（见第 6 节），非第六阶段改动 |
| 第四阶段推荐测试 | `pytest tests/recommendation` | ✅ **124 passed** |
| 第五阶段个人中心测试 | `pytest tests/test_user_center.py` | ✅ **24 passed** |
| 第三阶段 AI 测试 | `pytest tests/ai` | ⚠️ **不稳定（run-to-run 变化）**：原始 worktree 基线 **3 failed / 49 passed**；集成目录独占运行三次结果各不相同 —— **48 passed / 4 failed** 两次、**50 passed / 1 failed / 1 error** 一次（同一份代码，同一命令）。失败集中在 `test_gateway.py::test_invalid_json_is_repaired_once_and_both_calls_are_billed`、`test_orchestrator_agent.py::test_orchestrator_failure_is_logged_and_raises`、`test_missing_embedding_degrades_to_lexical_retrieval_without_faking`、`test_failed_planning_can_be_retried_and_keeps_audit_history` 等；其中多条单独运行通过 → 顺序/状态依赖 + 1s 超时时序敏感，属第三阶段既有测试缺陷，非集成回归。详见 `REMAINING_TASKS.md` 第 8 项 |
| 集成冒烟（核心链路） | `scripts/integration_smoke.py` | ✅ **passed**（21:14、21:21 两次，`docs/verification/integration-smoke.json`） |
| 静态挂载自检 | `scripts/integration_static_check.py` | ✅ **6/6 PASS**（`/user-center/`、`/user-center`、`/user-center/assets/*`、history fallback、`/`、未知 API 404 双形态） |
| 第二阶段前端 | `npm run typecheck` / `build` / `qa:e2e` / `qa:extra` | ✅ typecheck **0 错误**；build 成功；E2E **30/30**、**13/13**（Console errors: none） |
| 第五阶段前端 | `vue-tsc --noEmit` / `npm run build` / `npm run build:unified` / `npx playwright test` | ✅ typecheck **0 错误**；两种构建均成功；独立模式 E2E **9 passed**；❌ Vitest 失败（`ERR_REQUIRE_ESM`，**原始目录同样失败**，属环境/依赖问题） |
| 第五阶段前端 · 统一模式浏览器 E2E | `scripts/integration_ui_e2e.py`（`npx playwright test --config playwright.unified.config.ts`） | ✅ **3 passed**（`docs/verification/integration-ui-e2e.json`、`docs/verification/logs/integration-ui-e2e-playwright.log`）：注册（邮箱）→ 桥接开通个人中心 → 报告页 → 首页资料/统计/通知 → 登出/错误密码/重新登录 → 清令牌拦截；过程中修复冲突 C-18（账号规则） |
| 数据库已有库升级幂等 | `integration_init_db.py`（不带 `--create-db`，指向已存在的 `hairbee_v1_ui_e2e`） | ✅ exit 0，再次 `--status` 全部 `ok`（同库 13 张基础表 + 22 张 `uc_*` + 8 张阶段三表 + 13 张 `reco_*` 保持完整，仅新增缺项） |
| 一键启动脚本 | 语法解析 + `-NoApi` dry run | ✅ syntax OK / exit 0 |

### 4.1 冒烟覆盖的真实链路（HTTP + stub provider，非真实模型）
`POST /api/v1/auth/register` → 未登录访问返回 401 → `POST /api/v1/user-center/analyses`(201) → 上传 top/hairline 两张照片（质检 `quality_passed=true`）→ `PUT .../questionnaire`（状态 `ready`）→ `POST .../start`(202) → 轮询至 `completed` → `GET .../report`（六项指标齐全 + `personal_center`）→ `GET /api/v1/user-center/reports` 列表包含该报告 → 重复取报告幂等（同 id）→ 另一账号读该任务与报告均 404 → 我的列表包含该任务 → `/api/v1/recommendation/meta/status` 与 `/api/v1/user-center/overview` 均 200。

## 5. 约束遵守声明

- 未从零重写任何模块；未用新生成代码冒充原阶段成果；
- 未删除/覆盖其他阶段文件；冲突逐项分析后合并（`MERGE_CONFLICTS.md` 共 17 项）；
- 未执行任何 `DROP` / `TRUNCATE` / 库重置；所有验证在隔离库（`hairbee_v1_smoke`、各阶段测试库）执行；
- 未伪造模型调用结果；未把未配置的外部服务伪装成成功；
- 五项成果全部读取并核对后，才给出本报告的合并结论。

## 6. 并发修改（必须知悉）

验证期间检测到**另一条并行工作流在同一集成目录写入**（第七阶段 OPC 运营中心）：新增 `services/api/app/ops/*`、`/api/v1/ops/*` 路由、`/admin` 静态挂载、`apps/admin` 运营页面、`data/phase8_e2e/`、`tests/phase8_e2e/`。其启动钩子 `ensure_ops_schema` 在缺少 `reco_*` 表的库中执行回填 SQL，导致默认模块下第一阶段测试 setup 报错。第六阶段**未修改其任何文件**，也未回滚其改动。详见 `REMAINING_TASKS.md` 第 0 节。

## 7. 如何运行

```powershell
# 0) 前置：PostgreSQL(pgvector) + Redis 已启动；根目录 .env 已配置 HAIRBEE_DATABASE_URL
python scripts\local_services.py

# 1) 初始化/升级数据库（幂等，只增不删）+ 构建两套前端 + 启动统一入口
powershell -ExecutionPolicy Bypass -File scripts\start-unified.ps1 -InitDb -Build

# 2) 访问
#    第二阶段前端  http://127.0.0.1:8020/
#    第五阶段前端  http://127.0.0.1:8020/user-center/
#    OpenAPI       http://127.0.0.1:8020/docs

# 3) 验证
services\api\.venv\Scripts\python.exe services\api\scripts\integration_smoke.py
services\api\.venv\Scripts\python.exe services\api\scripts\integration_static_check.py
```

## 8. 干净检出（HEAD）独立复验

- **方法**：`git archive HEAD`（`4fb48a0`）解压到临时目录 `integration/_head_check`（不含工作区任何未提交改动），用集成 venv（Python 3.13.15）以 `_head_check/services/api` 为 cwd 实跑；**未修改任何阶段测试**。环境：PG `127.0.0.1:55432`、Redis `127.0.0.1:56379`（本机 `%LOCALAPPDATA%/HairBee/pgdata`），无任何真实模型密钥。
- **测试结果（全部本机真实执行）**：

| 套件 | 命令 | 结果 |
|---|---|---|
| 阶段一 foundation | `HAIRBEE_MODULES=foundation pytest tests/foundation -q` | **23 passed** |
| 阶段四 recommendation | `pytest tests/recommendation -q` | **124 passed** |
| 阶段五 user_center | `pytest tests/test_user_center.py -q` | **24 passed** |
| 阶段三 ai | `TEST_DATABASE_URL=postgresql+psycopg://hairbee@127.0.0.1:55432/hairbee_test TEST_REDIS_URL=redis://127.0.0.1:56379/15 pytest tests/ai -q` | **51 passed / 1 failed** |
| 核心链路 smoke | `python scripts/integration_smoke.py`（隔离库 `hairbee_v1_smoke`，本地 stub provider） | **passed: true** |

- **AI 套件那 1 项失败**：`tests/ai/test_gateway.py::test_auth_error_is_not_retried`（`tests\ai\test_gateway.py:106: AssertionError`，对 `ai_calls` 日志行数的断言期望 2 行，实际含前序用例留下的 `VisionAgent` 等行）。属于**阶段三测试共享同一测试库导致的顺序/残留依赖**，不是集成层缺陷；原始 worktree 基线更差（3 failed / 49 passed）。未改阶段测试，列为待阶段三负责人修的事项（`REMAINING_TASKS.md` 第 8 行）。
- **默认模块说明**：干净 HEAD 的 `services/api/app/main.py` 为 `f28f8e1` 写入的 369 行干净版，不含第七阶段 ops 启动钩子；工作区版本带该钩子，其对默认模块下第一阶段测试 setup 的影响见第 6 节与 `REMAINING_TASKS.md` 第 0 节。
- **复跑（稳定性）**：在 `69fc70c` 的独立 detached worktree（`git worktree add --detach`，不改工作区与阶段测试）上连续两次 `pytest tests/ai -q` 均 **52 passed**（34.17s / 34.97s）；`test_gateway.py` 单文件 11 passed；`test_e2e_api.py + test_gateway.py` 19 passed；`test_content_agent.py`/`test_domain.py` 分别配 `test_gateway.py` 16/18 passed；8 个 e2e 用例逐一与失败用例配对均 2 passed。结论：22:23 的 1 例失败来自阶段三测试套件对**共享测试库并发写入/时序**的敏感（多出的 `ai_calls` 行属于另一个 analysis 的 VisionAgent），复跑全绿，非集成层缺陷；详见 `docs/verification/ai-suite-reruns.json`。
- **前端单元测试（第五阶段 Vitest）**：Node v20.18.1 下 `npm run test` 因 jsdom 26 传递依赖为纯 ESM（`ERR_REQUIRE_ESM ... @exodus/bytes/encoding-lite.js`）无法运行，属运行环境问题；换 **Node v22.24.0** 实跑 `vitest run` → **2 files / 8 tests passed**（2.68s，exit 0），未改仓库依赖与代码，见 `docs/verification/web-user-center-vitest-node22.json`。
- **产物**：`docs/verification/head-clean-check.json`（本案汇总）、`docs/verification/integration-smoke.head.json`（干净检出实跑 smoke 输出）。
