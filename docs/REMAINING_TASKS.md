# 剩余任务清单（第六阶段集成收尾）

> 集成目录：`D:\新建文件夹 (2)\integration\hairbee-v1`
> 状态口径：`已合并` / `部分合并` / `未合并` / `阻塞`（与 `MERGE_CONFLICTS.md`、`INTEGRATION_REPORT.md` 一致）

## 0. 重要：检测到并发修改（必须先读）

在本次集成验证期间（2026-12-23 21:12–21:25），**另一条并行工作流正在同一集成目录中写入**：

- 新增 `services/api/app/ops/`（`__init__.py` 声明 `Phase 7 — OPC operations control plane`）：`catalog.py`、`insights.py`、`router.py`（`APIRouter(prefix="/ops")`）、`schema.py`、`service.py`；
- 修改 `services/api/app/main.py`：新增「第七阶段：OPC 智能运营中心」挂载块（`foundation + user_center + recommendation` 同时启用时注册 `/api/v1/ops/*`，启动钩子执行 `ensure_ops_schema`）与 `/admin` 静态挂载（`apps/web-admin/dist`）；
- 修改 `apps/admin/*`（新增 `views/Agents.vue`、`api/agents.ts`、`styles/editorial.scss`，改 `AdminLayout.vue`、`main.ts`、`router/index.ts`、`Dashboard.vue`、`Login.vue`）；
- 新增 `data/phase8_e2e/`、`tests/phase8_e2e/`（全链路 E2E harness）、`data/knowledge/recommendation/`。

**影响**：`HAIRBEE_MODULES=all` 时，第七阶段 ops 启动钩子会在第一阶段测试库中执行 `ensure_ops_schema` 回填（`INSERT INTO ops_brands ... FROM reco_products`），导致 `tests/foundation` 在默认模块下 **22 个用例 setup 报错**；设置 `HAIRBEE_MODULES=foundation` 后第一阶段 **23 项全部通过**（已实测）。该问题属于第七阶段在途代码，第六阶段未修改其任何文件。

**22:05 复查**：并发工作流仍在写入（`app/ops/service.py` 21:50、`apps/admin` 21:49、`apps/web-admin` 21:43、`apps/web` 21:31、`apps/client` 20:48），`app/main.py` 自 21:20 起未再变化；再次以默认 `all` 跑 `tests/foundation` 仍为 **1 passed / 22 errors（exit 1）**。该工作流尚未提交任何文件（`git log` 仍只有第六阶段三个提交）。**不提交并发工作流的未提交文件**（见第 13 项）。

**22:10 关键处置（源码入库缺口）**：核对 `git ls-files` 发现此前三个提交只入库了基础层、集成层、前端与文档，**第三/四/五阶段的源码、测试与迁移从未真正入库**（`services/api/app` 仅 54 个 tracked 文件）。已用「原始 blob 直入 index + 工作区保持现状」的方式补提交 `3cf1007`（131 个文件：阶段三 `app/{ai,domain,services,api,engine,config,runtime}.py|main_ai.py|models/ai_models.py` 与 `tests/ai/*`（9 个文件仅把 import 从 `tests.*` 改为 `tests.ai.*`）、阶段四/五 `app/{recommendation,user_center}`、`tests/{recommendation,test_user_center.py}`、`migrations/{reco,uc}`、`requirements-*.txt`、`.env.*.example`、`docs/recommendation/*`，以及本次新增的 unified E2E 用例/脚本与本轮文档）。**并发工作流的在途改动未提交**：22 个已跟踪文件的工作区修改（`ai/{errors,gateway,knowledge}`、`config.py`、`engine.py`、`runtime.py`、`api/router.py`、`domain/schemas.py`、`services/{analysis_service,reports,store}`、`recommendation/engine.py`、`user_center/schemas.py`、`apps/admin/*`、`apps/web/src/styles/editorial.css`、`docs/verification/integration-smoke.json`）与 54 个未跟踪条目（`app/{ops,products,evaluation,tuning}`、`app/api/phase10.py`、`app/models/phase10.py`、`registry.py`、`ai/cross_validation.py`、`tests/phase10_api.py`、`tests/phase8_e2e/*`、`apps/web-admin/`、`apps/admin` 新文件、`docs/phase8/*`、`docs/visual-upgrade/*`、`docs/verification/*` 截图/探针、`data/*probe*`、`data/phase8_e2e/`、`data/tuning/`、`services/api/.env.live`、`services/api/.phase8_tmp` 等）仍留在工作区。因此 **HEAD 的干净检出包含完整的三/四/五阶段原始成果，但不包含第七/八/十阶段在途模块**；这些模块需由其作者提交。

**22:20 收尾（HEAD 自包含性修复）**：`git archive HEAD` 干净检出后冒烟发现 `5e3e79e` 当时把并发工作流已写入工作区的两个文件版本一并提交了——`services/api/app/main.py`（含第七阶段 `ops_*` 挂载/启动钩子与 `/admin` 静态挂载）与 `services/api/app/models/__init__.py`（含 `from app.models.phase10 import ...`），而 `app/ops/*`、`app/models/phase10.py` 未入库，干净检出导入即报 `ModuleNotFoundError: No module named 'app.models.phase10'`。已提交 `f28f8e1`：在 index 中把这两个文件恢复为**不含并发工作流引用的干净版本**（`main.py` 369 行、`models/__init__.py` 75 行；工作区保持并发版本不动）。复核：干净检出 HEAD（591 个文件）后 `pytest --collect-only` 四套测试全部可收集——`tests/ai` 52、`tests/recommendation` 124、`tests/test_user_center.py` 24、`tests/foundation` 23，共 223 项。功能实跑结果仍以工作区（含并发在途改动）为准，见 `INTEGRATION_REPORT.md` 第 6 节。

**建议**：两条工作流不要共享同一目录；或由第七阶段负责人修正其启动钩子在缺少 `reco_*` 表的库中的行为（例如先判断表是否存在）。

## 1. 未合并 / 部分合并（按优先级）

| # | 任务 | 现状 | 阻塞原因 | 下一步 | 涉及位置 |
|---|---|---|---|---|---|
| 1 | 第二阶段前端接入统一认证与真实 API | **未合并**：`apps/web` 仍为本地状态（`fxm:frontend:v2`）+ Mock/HTTP 双适配，`VITE_API_MODE` 默认 `mock`，无登录页 | 接入会改动 12 个已通过三档宽度 QA 与 30/30 E2E 的页面；需先确定登录/注册交互与视觉规范 | 新增登录页 + `httpAdapter` 对接 `/api/v1/user-center/analyses/*`、`/api/v1/recommendations`、`/api/v1/products`、`/api/v1/knowledge/*`；保留 mock 模式做演示 | `apps/web/src/services/{httpAdapter,mockAdapter}.ts`、`src/store/index.ts`、`src/router.ts` |
| 2 | 知识库统一（第三阶段内嵌 10 篇 vs 第四阶段 `reco_kb_*` 53 篇） | **未合并**：分析链路 RAG 仍走第三阶段 `ai/knowledge.py` | 合并需改写第三阶段实现（违反「不重写」约束） | 由第三阶段负责人把 `knowledge.py` 改为检索 `reco_kb_chunks`（仅 `published`/审核通过），保留内嵌知识库作为降级 | `app/ai/knowledge.py`、`app/recommendation/knowledge_search.py` |
| 3 | 用户表统一（`users` vs `uc_users`） | **部分合并**：统一入口按 `users.id` 幂等开通 `uc_users`，两表并存，**无历史数据迁移** | 原地合表会破坏两套已验证迁移与测试 | 若需统一：新增统一视图/新表 + 双向同步 + 灰度切换，禁止原地改表 | `app/integration/auth_bridge.py`、`app/user_center/models.py` |
| 4 | 报告表统一（`reports` vs `uc_reports`） | **部分合并**：单向确定性投影（`source="ai_analysis"`、`source_ref=analysis_id`，幂等 upsert），无反向写回 | 第三阶段报告结构与个人中心指标口径不同 | 明确指标口径后决定是否双向同步；投影公式需业务复核 | `app/integration/report_bridge.py`、`app/integration/analysis_router.py` |
| 5 | 报告指标为规则推导而非模型输出 | 六项指标由 `derive_metrics` 按固定惩罚/基线表推导，缺失字段写入 `projection.assumptions` | 未配置真实模型密钥（`DEEPSEEK_API_KEY` / `VISION_API_KEY` / `EMBEDDING_API_KEY` / `RECO_EMBEDDING_API_KEY` 均为空） | 接入真实密钥后，用真实报告复核投影公式与阈值；未接入前不得把投影当作模型结论对外表述 | `app/integration/report_bridge.py` |
| 6 | 第一阶段 uni-app（42 页）与第三阶段联调前端未接线 | **未合并**：原样保留在 `apps/client`、`apps/ai-web` | 超出本阶段范围；uni-app 需 `uni` 构建链 | 明确最终用户端形态（H5 / 小程序）后再决定接线或下线 | `apps/client`、`apps/ai-web` |
| 7 | 管理后台形态 | `apps/admin` 已被并行工作流改造为 OPC 运营中心 | 非本阶段范围 | 由第七阶段负责 | `apps/admin`、`app/ops` |

## 2. 测试与验证遗留

| # | 任务 | 现状 | 下一步 |
|---|---|---|---|
| 8 | 第三阶段测试套件顺序依赖 + 时序敏感（flaky） | 原始 worktree 基线 **3 failed / 49 passed**（`test_full_business_chain_with_real_progress_and_logs`、`test_content_failure_degrades_but_preserves_core_report`、`test_photo_quality_rejections_delete_and_conflicts`）；集成目录独占运行三次：两次 **4 failed / 48 passed**（另含 `test_missing_embedding_degrades_to_lexical_retrieval_without_faking`、`test_failed_planning_can_be_retried_and_keeps_audit_history`），一次 **1 failed / 50 passed / 1 error**（`test_gateway.py::test_invalid_json_is_repaired_once_and_both_calls_are_billed`、`test_orchestrator_agent.py::test_orchestrator_failure_is_logged_and_raises`）。同一份代码同一命令三次结果各不相同，且多条用例单独运行通过 → 顺序/状态依赖 + 1s 超时时序敏感，属第三阶段既有测试缺陷，非集成回归；干净检出 `4fb48a0`（`git archive HEAD` 解压）实测 **51 passed / 1 failed**（`test_gateway.py::test_auth_error_is_not_retried`，`ai_calls` 日志行数断言受共享 `hairbee_test` 库前序用例残留影响，详见 `docs/verification/head-clean-check.json`）；同日复跑（detached worktree 69fc70c）：`pytest tests/ai -q` 连续两次 **52/52 passed**（见 `docs/verification/ai-suite-reruns.json`），单文件与两两配对亦全通过 → 属并发写入共享测试库/时序敏感 | 修 `tests/ai/conftest.py` 的状态清理（每个用例独立库或独立 analysis）并把 stub provider 的时延/超时放宽，使全量可重复 |
| 9 | 第五阶段 Vitest 在 Node 20 下无法运行（已定位为运行环境问题） | Node v20.18.1 下 `npm run test` 报 `ERR_REQUIRE_ESM`：`require() of ES Module .../@exodus/bytes/encoding-lite.js from html-encoding-sniffer`（jsdom 26.1.0 的传递依赖为纯 ESM，Node 20 不支持 require(esm)）。**换 Node v22.24.0 实跑 `vitest run` → 2 files / 8 tests passed（2.68s，exit 0）**，见 `docs/verification/web-user-center-vitest-node22.json` | 把 CI / 本地运行环境升到 Node 22+（或在 package.json 标注 `engines.node >= 22`）；无需改阶段五代码
| 10 | 第五阶段前端统一模式浏览器 E2E | ✅ **已完成**：`apps/web-user-center/playwright.unified.config.ts` + `tests/e2e-unified/unified-mode.spec.ts`（用例放在独立目录，默认配置 `testDir: './tests/e2e'` 不会扫到它；含 U1 受保护路由重定向/账号规则/邮箱注册/桥接开通、U2 错误密码提示与重新登录、U3 清令牌后重新拦截），由 `services/api/scripts/integration_ui_e2e.py` 编排（独立库 `hairbee_v1_ui_e2e`、Redis DB 8、`HAIRBEE_MODULES=foundation,user_center`，不触碰开发库）。实测 **3 passed**（证据：`docs/verification/integration-ui-e2e.json`、`docs/verification/logs/integration-ui-e2e-playwright.log`）。过程中发现并修复真实缺陷：统一模式下第五阶段「用户名」规则与第一阶段「邮箱/手机号」规则冲突，导致注册必然失败（见冲突 C-18） | 可扩展覆盖：我的分析列表 / 报告详情 / 越权访问 / 未配置服务弹窗 |
| 11 | 第二阶段三档宽度 QA 截图未在集成目录复跑 | 集成目录已实测：typecheck 0 错误、build 成功、`npm run qa:e2e` **30/30**、`npm run qa:extra` **13/13**（mock 模式，Console errors: none） | 复跑 `npm run qa:capture`（375/390/430 三档截图与溢出报告） |
| 12 | 一键启动未做端到端实跑 | `scripts/start-unified.ps1` 已通过语法校验，并用 `-NoApi -Port 8131` 实跑过（API `/health/live` 200、`/` 与 `/user-center/` 静态页 200）；`scripts/integration_static_check.py` 静态挂载自检全部 PASS | 实跑一次完整链路：「起 PG/Redis → `-InitDb -Build` → 浏览器打开 `/` 与 `/user-center/`」 |
| 13 | 并发工作流的未提交文件未纳入提交 | 第七阶段在途文件（`services/api/app/ops/*`、`scripts/run_eval.py`、`apps/admin`/`apps/web-admin`/`apps/client` 改动、`tests/phase8_e2e/`、`data/phase8_e2e/`）在工作区未提交，也不应被第六阶段提交；22:20 复查该工作流仍在写入（`git status` `M x58 / ?? x57`，新增 `docs/verification/` 截图与 `data/tuning/` 等） | 由该工作流负责人自行提交并修复其 ops 启动钩子对第一阶段测试库的影响 |

## 3. 明确未配置 / 明确不可用（符合设计，不伪造）

- 模型密钥：`DEEPSEEK_API_KEY`、`VISION_API_KEY`、`EMBEDDING_API_KEY`、`RECO_EMBEDDING_API_KEY` 均为空 → 分析任务进入 `blocked_config` 并列出待接入服务；
- 微信登录、支付、短信、邀请奖励未接入 → 固定返回 503；
- 第四阶段向量检索使用 `RECO_EMBEDDING_PROVIDER=local_hash`（演示用），正式需接真实 embedding。

## 4. 需要决策的事项

1. **最终用户端形态**：以第二阶段 H5（12 页）为唯一用户端并接入统一后端，还是与第五阶段 22 页合并为一套？当前为「根 SPA + `/user-center` 子应用」并存。
2. **用户与报告是否统一表**：当前为两套表 + 桥接/投影；是否推进统一模型与历史数据迁移。
3. **知识库是否统一到 `reco_kb_*`**（需第三阶段负责人改写检索实现）。
4. **是否接入真实模型密钥**以替换规则投影与 stub 验证。
5. **两条并行工作流是否继续共享同一集成目录**（当前已发生互相影响）。
