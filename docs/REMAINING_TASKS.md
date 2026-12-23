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
| 8 | 第三阶段测试套件顺序/状态依赖 | 原始 worktree 基线 **3 failed / 49 passed**（`test_full_business_chain_with_real_progress_and_logs`、`test_content_failure_degrades_but_preserves_core_report`、`test_photo_quality_rejections_delete_and_conflicts`）；集成目录全量 **4 failed / 48 passed**，其中 `test_missing_embedding_degrades_to_lexical_retrieval_without_faking`、`test_failed_planning_can_be_retried_and_keeps_audit_history` **单独运行均通过**（已实测），说明是顺序/状态依赖而非集成回归 | 修 `tests/ai/conftest.py` 的状态清理（每个用例独立库或独立 analysis），使全量可重复 |
| 9 | 第五阶段 Vitest 在本机失败 | `npm run test` 报 `ERR_REQUIRE_ESM`：`require() of ES Module .../node_modules/@exodus/bytes/encoding-lite.js from .../html-encoding-sniffer/lib/html-encoding-sniffer.js not supported`（Node v20.18.1 + jsdom 27）。**原始目录 `spaces\2026_12_23_18-57-46\hairbee\apps\web` 同样失败**，属环境/依赖问题，非集成引入 | 升级/固定 `jsdom` 与 `html-encoding-sniffer`，或把 Vitest 环境从 `jsdom` 换成 `happy-dom` |
| 10 | 第五阶段前端统一模式缺浏览器级 E2E | 已验证：typecheck 0 错误、`dist` 与 `dist-unified` 构建成功、`/user-center` 静态挂载与 history fallback 自检通过、API 冒烟全链路通过、独立模式 Playwright **9 passed**；**统一模式（`VITE_AUTH_MODE=foundation`）尚无 Playwright 用例** | 新增统一模式 E2E：注册→登录→个人中心概览→我的分析→报告详情（走 `/api/v1/auth/*` + `/api/v1/user-center/*`） |
| 11 | 第二阶段三档宽度 QA 截图未在集成目录复跑 | 集成目录已实测：typecheck 0 错误、build 成功、`npm run qa:e2e` **30/30**、`npm run qa:extra` **13/13**（mock 模式，Console errors: none） | 复跑 `npm run qa:capture`（375/390/430 三档截图与溢出报告） |
| 12 | 一键启动未做端到端实跑 | `scripts/start-unified.ps1` 已通过语法校验与 `-NoApi` dry run；`scripts/integration_static_check.py` 静态挂载自检全部 PASS | 实跑一次「起 PG/Redis → `-InitDb -Build` → 打开 `/` 与 `/user-center/`」 |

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
