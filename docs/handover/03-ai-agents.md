# 第三阶段交接文档 · 03-ai-agents（核心 AI 能力与多智能体调度）

> 任务范围：`feature/03-ai-agents` —— OrchestratorAgent / VisionAgent / HairProfileAgent / RecommendationAgent / ContentAgent、
> 统一 AI Gateway、显式状态机调度、完整业务链路与联调前端。
> 本任务仅维护本文档，不合并其他并行任务成果、不部署生产环境、不宣布整个项目开发完成。
> 文档生成时间：2026-12-23（GMT+8）

---

## 1. 已完成功能

### 1.1 五个独立智能体
| 智能体 | 源码 | 独立提示词 | 输入 / 输出契约 | 运行日志 | 测试用例 |
|---|---|---|---|---|---|
| OrchestratorAgent | `ai/agents/orchestrator.py` | `ai/prompts/orchestrator.md` | `OrchestratorInput` / `OrchestratorOutput`（含 `PlanStage`） | `agent_runs`（agent=OrchestratorAgent） | `tests/test_orchestrator_agent.py`（7 项） |
| VisionAgent | `ai/agents/vision.py` | `ai/prompts/vision.md` | `VisionInput`（含 `VisionPhotoInput`）/ `VisionOutput` | 同上 | `tests/test_vision_agent.py`（5 项） |
| HairProfileAgent | `ai/agents/hair_profile.py` | `ai/prompts/hair_profile.md` | `HairProfileInput` / `HairProfileOutput` | 同上 | `tests/test_hair_profile_agent.py`（7 项） |
| RecommendationAgent | `ai/agents/recommendation.py` | `ai/prompts/recommendation.md` | `RecommendationInput`（含 `PreferenceSummary` / `KnowledgeSnippet`）/ `RecommendationOutput` | 同上 | `tests/test_recommendation_agent.py`（5 项） |
| ContentAgent | `ai/agents/content.py` | `ai/prompts/content.md` | `ContentInput` / `ContentOutput`（含 `DailyPlanItem` / `MythBuster`） | 同上 | `tests/test_content_agent.py`（5 项） |

- 每个智能体继承 `BaseAgent`，统一经 `AIGateway` 调用；提示词版本号 + SHA256 哈希写入运行日志，便于追溯。
- 契约使用 Pydantic `StrictModel`（`extra="forbid"`、严格类型），模型输出解析为 JSON 后强制校验；校验失败触发修复重试，仍失败按策略降级。

### 1.2 真实多智能体任务调度 + 显式状态机
- `domain/state_machine.py`：`AnalysisState`（13 个状态）× `StateEvent`（13 个事件）→ `TRANSITIONS` 显式迁移表；任何迁移先落库再执行，禁止直接改写状态。
- `engine.py`：进程内 asyncio 任务 + Redis 运行锁（`lock:analysis:{id}`，TTL 900s），按 `planning → vision_analysis → profile_building → recommending → content_generating → completed` 逐阶段调度对应智能体，阶段间传递结构化产物（计划指导 / 视觉证据 / 发质档案 / 检索片段 / 护理建议）。
- 服务重启时 `recover_interrupted()` 把未完成任务标记为 `failed/WORKER_RESTARTED`（可重试），不保留虚假进度。

### 1.3 统一 AI Gateway 与三类模型接入
- OpenAI 兼容协议接入：DeepSeek 文本（默认 `deepseek-v4-flash`）、独立视觉模型（默认 `qwen-vl-max`，独立适配器）、独立 Embedding 模型（默认 `text-embedding-v3`，独立适配器）。**模型 ID、接口能力、参数全部来自配置，适配器未虚构能力**（视觉仅走 `/chat/completions` 的 `image_url` 多模态消息，Embedding 仅走 `/embeddings`）。
- 超时（按模态独立配置）、指数退避重试、结构化输出校验与修复重试、主/备端点切换（`*_FALLBACK_*`）、`X-Request-ID` 链路追踪。
- 每次真实 HTTP 尝试写入 `ai_calls`（状态、attempt、是否降级、耗时、tokens、费用、错误码），不保存提示词正文与密钥。
- `services/telemetry.py` + `/api/v1/ai/stats`：按模态 / 智能体 / 模型聚合调用次数、成功率、tokens、费用（CNY）；未匹配单价时费用 0 且 `pricing_configured=false`。

### 1.4 服务降级与诚实性约束
- 文本或视觉未配置 → `start` 进入 `blocked_config`，`missing_services` 明确列出「DeepSeek 文本模型 / 独立视觉理解模型」，**不调用任何模型、不产生运行日志 / 报告、绝不伪造模型结果**。
- Embedding 未配置或失败 → 知识检索显式降级为本地关键词检索（`retrieval.mode=lexical_fallback`），报告 `degraded` 并写明原因。
- ContentAgent 失败 → 保留发质档案与护理建议，报告 `degraded`、`content=null`、Markdown 含缺省说明。
- Redis 不可用 → 自动回退数据库直读（告警日志，不阻断业务）。

### 1.5 完整业务链路与前端
- 创建分析 → 照片上传（限流 / 类型与解码校验 / EXIF 方向校正 / 去元数据重编码 / 本地技术质检：清晰度、亮度、尺寸、视角覆盖）→ 删除照片与状态回退 → 问卷提交 → 启动 / 重试（配置预检）→ 五智能体协同 → 发质档案生成 → 报告保存 → 报告读取 / Markdown 与 JSON 导出 / 运行日志 / 状态事件 / 调用明细 / 费用统计。
- 前端（Vue3 + TypeScript + uni-app H5）：`apps/web`，含照片上传质检展示、问卷表单、实时进度、报告阅读与导出；**分析进度与步骤 100% 来自后端快照** `GET /api/v1/analyses/{id}`（每 0.85s 轮询），前端不做计时估算、不内置模拟进度；页面刷新凭本地保存的分析 UUID 恢复轮询或报告。

### 1.6 并行开发协调要求的落实
- 工作范围隔离：全部交付源码位于独立工作目录 `worktrees/feature-03-ai-agents/hairbee`，未重构、未删除、未覆盖其他任务业务模块，未改变项目整体技术架构。
- 统一规范：Vue3/TS/uni-app（用户端）、Python/FastAPI（服务端）、PostgreSQL + pgvector、Redis、`/api/v1` 前缀、DeepSeek V4 Flash 优先（可用 `DEEPSEEK_MODEL` 覆盖）、视觉与 Embedding 独立适配器。
- 真实接口与模拟接口严格区分：模型桩仅存在于 `services/api/tests/`，通过环境变量或 `http_transport` 注入，未写死到正式业务组件。
- 数据库：仅幂等增量初始化，未删除已有表、未重置共享库、未执行破坏性迁移、未修改其他模块数据结构。

---

## 2. 新增文件清单

根目录：`<WORKSPACE>/worktrees/feature-03-ai-agents/hairbee/`

### 2.1 服务端 `services/api/app/`
| 文件 | 作用 |
|---|---|
| `main.py` | FastAPI 入口、统一异常处理、静态前端挂载、`create_app(settings, http_transport)` 可注入测试传输层 |
| `config.py` | `pydantic-settings` 全量配置（约 60 项） |
| `db.py` / `models.py` | PostgreSQL + pgvector 数据访问层、8 张 ORM 表 |
| `errors.py` | `ServiceError` / `NotFoundError` / `ConflictError` 及错误码 |
| `runtime.py` | DB / Redis / Gateway / 智能体 / 引擎装配与生命周期 |
| `engine.py` | 状态机驱动的多智能体调度流水线 |
| `ai/gateway.py` | 统一 AI Gateway（重试、超时、降级、校验、日志、费用） |
| `ai/errors.py` | AI 层错误分类（`UPSTREAM_ERROR` / `TIMEOUT` / `INVALID_OUTPUT` / `NOT_CONFIGURED` …） |
| `ai/contracts.py` | 五智能体输入 / 输出严格契约（21 个模型类） |
| `ai/knowledge.py` | 护理知识库文档、pgvector 写入与语义 / 关键词检索 |
| `ai/agents/base.py`、`orchestrator.py`、`vision.py`、`hair_profile.py`、`recommendation.py`、`content.py`、`__init__.py` | 五智能体与基类 |
| `ai/prompts/*.md`（5 份） | 五份独立提示词 |
| `domain/state_machine.py` | 显式状态机与迁移表 |
| `domain/schemas.py` | 问卷、快照、报告、日志、统计 Pydantic 输出契约（17 个类） |
| `domain/quality.py` | 照片本地技术质检与清洗 |
| `services/analysis_service.py` | 创建分析 / 上传 / 删除照片 / 问卷 / 启动重试业务规则 |
| `services/snapshots.py` | 后端真实进度映射与快照组装 |
| `services/reports.py` | 报告保存、读取、导出 payload |
| `services/store.py`、`storage.py` | 持久化辅助与照片文件存储 |
| `services/cache.py` | Redis 缓存 / 运行锁（含降级） |
| `services/telemetry.py` | 运行日志、状态事件、调用明细、费用统计查询 |
| `api/router.py` | `/api/v1` 全部 18 个接口 |

### 2.2 测试、脚本与验证证据 `services/api/`
- `tests/conftest.py`（本地 PostgreSQL 测试库 / Redis 夹具、照片生成）、`tests/factories.py`（结构化输入/输出工厂）、`tests/stub_provider.py`（OpenAI 兼容模型桩 + 故障注入）、`tests/stub_provider_server.py`（真实 uvicorn 模型桩服务，`TEST ONLY`）。
- 测试：`test_gateway.py`、`test_orchestrator_agent.py`、`test_vision_agent.py`、`test_hair_profile_agent.py`、`test_recommendation_agent.py`、`test_content_agent.py`、`test_domain.py`、`test_e2e_api.py`（共 52 项）。
- `scripts/live_verify.py`：自动启动「模型桩 + 已配置 API + 未配置 API」三个真实 uvicorn 进程并走真实 HTTP 回环验证。
- `pytest.ini`、`requirements.txt`、`requirements-dev.txt`、`.env.live`（本地联调配置，仅含桩地址）。
- `docs/verification/backend-test-results.txt`（pytest 运行日志）、`live-api-results.json`（真实接口验证结果）、`logs/*.log`、样例照片与浏览器截图 `ui-*.png`。

### 2.3 前端 `apps/web/`
- 工程配置：`package.json`、`package-lock.json`、`vite.config.ts`（uni-app Vue3 + `/api` 代理）、`tsconfig.json`、`env.d.ts`、`index.html`、`src/manifest.json`、`src/pages.json`、`src/main.ts`、`src/App.vue`。
- 业务：`src/types.ts`（与后端契约一致的 TS 类型）、`src/constants.ts`（问卷选项、状态映射）、`src/api/client.ts`（统一 `/api/v1` 封装与错误解析）、`src/styles/theme.css`。
- 组件：`BrandHeader.vue`、`PhotoUploader.vue`、`QuestionnaireForm.vue`、`AnalysisProgress.vue`、`ReportView.vue`；页面 `src/pages/index/index.vue`。
- `scripts/ui-e2e.cjs`：Playwright + 系统 Edge 的真实浏览器交互冒烟脚本。

### 2.4 根级交付物
- `README.md`（启动、模型配置、测试、安全边界）、`.env.example`、`.gitignore`、`docker-compose.yml`（PostgreSQL pgvector:pg16 + Redis 7）、`docs/handover/03-ai-agents.md`（本文档）。

---

## 3. 修改文件清单（含共享文件修改记录）

**本任务未修改其他任务负责的业务文件。** 以下为本任务自身文件的迭代修改，以及并行协调指令到达前的共享工作区情况记录。

### 3.1 本任务内部迭代修改（均在隔离工作目录内）
| 文件 | 修改内容 | 原因 | 影响范围 |
|---|---|---|---|
| `app/config.py` | `database_url` 默认值改为 PostgreSQL + psycopg；新增 `redis_url` / `redis_key_prefix` / `redis_enabled` / `cache_ttl_seconds`；`text_model` 默认 `deepseek-v4-flash`；`DEFAULT_PRICING` 增加该模型单价 | 落实统一技术规范 | 仅服务端配置层 |
| `app/models.py` | `JSON` → PostgreSQL `JSONB`；新增 `KnowledgeChunk`（`Vector()` 列） | pgvector 语义检索与 PostgreSQL 适配 | 仅第三阶段数据表定义 |
| `app/db.py` | 重写为 PostgreSQL 引擎；`init_schema()` 仅 `CREATE EXTENSION IF NOT EXISTS vector` + `create_all` | 禁止破坏性迁移 | 启动时幂等增量初始化 |
| `app/domain/state_machine.py` | `PHOTO_ACCEPTED` 允许从 `DRAFT` / `PHOTOS_READY` 迁移到 `READY`；`BLOCKED_CONFIG / FAILED + RETRY` 允许回到 `BLOCKED_CONFIG` 或 `QUEUED` | 修复「问卷先交、照片后补齐」「配置缺失时重试」的真实状态回退路径 | 状态机迁移表（本模块） |
| `app/services/analysis_service.py` | 删除照片后按「照片是否满足 + 问卷是否存在」重算目标状态 | 同上 | 照片删除业务规则 |
| `app/services/reports.py` | 移除跨驱动不稳定的 `cast(...)` 表达式，改为独立查询统计未计价成功调用 | PostgreSQL 下兼容 | 费用统计查询 |
| `app/engine.py` | 包内相对导入修正；`recover_interrupted` / `wait_idle` 显式化 | 隔离工作树包路径修正、测试可等待 | 调度引擎 |
| `app/services/cache.py` | 补齐 Redis 连接超时参数 | Redis 不可用时快速降级 | 缓存层 |
| `tests/stub_provider.py` | 智能体识别放宽、JSON 提取容错、新增 `always_invalid` 集合与超时注入 | 让模型桩覆盖五智能体与故障场景 | 仅测试桩 |
| `apps/web/src/constants.ts` | 字段类型约束收紧 | `npm run type-check` 通过 | 前端常量 |
| `apps/web/src/components/ReportView.vue` | 修正 7 日计划板块标题 | UI 文案 | 前端组件 |
| `apps/web/index.html` | 补充 meta | 消除浏览器控制台告警 | 前端入口 |

### 3.2 共享工作区冲突记录（重要，供第六阶段合并参考）
- 并行协调指令到达前，第三阶段曾在共享工作区 `<WORKSPACE>/hairbee/services/api/app/` 下生成同名基础文件（`config.py`、`db.py`、`models.py`、`ai/`、`domain/`、`services/`、`api/router.py`、`engine.py` 等）。收到指令后**立即停止在共享工作区写入**，把所有成果复制到独立工作目录，共享工作区不再作为本任务交付源。
- 共享工作区 `services/api/app/main.py` 已由**第五阶段用户中心**任务写入（仅挂载 `/api/v1/auth` 与 `/api/v1/user-center`），`app/recommendation/` 由**第四阶段**任务写入。本任务**未删除、未覆盖、未重构**上述文件；隔离工作目录中的 `main.py` 是第三阶段独立入口，与共享工作区的 `main.py` 是不同文件、不同路径。
- 根 `.gitignore` 已将 `hairbee/` 与 `worktrees/` 标为「并行任务隔离目录（只读共存，绝不提交或修改）」，因此本任务源码不进入共享仓库版本控制；第六阶段合并时需以本隔离目录为权威源处理同路径文件冲突，**不要直接以共享工作区的旧副本为准**。
- 未创建也未切换 git 分支：共享仓库当前检出 `feature/02-frontend`（HEAD `4eb6d53`），切换分支会影响其他并行任务，故采用补充指令允许的「独立工作目录」方案。

---

## 4. 数据库变更清单

数据库：PostgreSQL 14+（建议 16，需支持 `vector` 扩展）；ORM：SQLAlchemy 2.x + `pgvector.sqlalchemy.Vector`。

| 表 / 对象 | 变更类型 | 说明 |
|---|---|---|
| `CREATE EXTENSION IF NOT EXISTS vector` | 幂等新增 | pgvector 扩展 |
| `analyses` | 新增 | 分析任务主表（状态、state_version、错误码、报告关联、时间戳） |
| `photos` | 新增 | 照片元数据（视角、质检结论、指标、文件名） |
| `questionnaires` | 新增 | 问卷答案（JSONB） |
| `agent_runs` | 新增 | 五智能体运行日志（输入 / 输出 JSONB、提示词版本与哈希、耗时、错误） |
| `ai_calls` | 新增 | 模型调用明细（模态 / provider / model / attempt / is_fallback / tokens / 费用 / 错误） |
| `state_events` | 新增 | 显式状态机迁移审计事件 |
| `reports` | 新增 | 报告内容（JSONB）、Markdown、状态与版本 |
| `knowledge_chunks` | 新增 | 知识库分块 + `Vector` 列 + embedding 模型标识 |

- 初始化方式：`Database.init_schema()` 仅执行 `CREATE EXTENSION IF NOT EXISTS vector` 与 `Base.metadata.create_all()`（幂等增量），**不删除表、不重置数据库、不执行 drop/alter 破坏性迁移、不修改其他模块数据结构**。
- 无 Alembic 迁移文件（避免与其他并行任务的迁移编号 / 基线冲突）；如需纳入统一迁移体系，由第六阶段按共享基线一次性生成。
- 本地验证使用嵌入式 PostgreSQL 16.2（含 pgvector）端口 55433，数据库 `hairbee` / `hairbee_test` / `hairbee_live_verify`；Redis 端口 6380，各场景使用不同 DB 索引与 key 前缀隔离。

---

## 5. API 接口清单

**统一前缀**：`/api/v1`；**统一身份认证要求**：第三阶段全部为匿名会话模式（不可枚举 UUID 资源，不校验 `Authorization`），仅供内部联调；正式登录鉴权与资源归属校验由第五阶段用户中心统一接入，**接入前禁止暴露公网**。
**统一异常响应**：`{"error": {"code": "...", "message": "...", "details": {...}, "request_id": "..."}}`，响应头 `X-Request-ID`；业务错误码如 `NOT_FOUND`(404)、`REPORT_NOT_READY`(409)、`PHOTO_VIEW_INVALID`(422)、`PHOTO_TOO_LARGE`(413)、`VALIDATION_ERROR`(422)、`HTTP_{status}`、`ANALYSIS_NOT_FOUND`、`INVALID_STATE_TRANSITION` 等。
主要输出模型：`AnalysisSnapshot`、`ReportOut`、`RunOut`、`EventOut`、`AICallOut`、`AIStatusOut`、`AIStatsOut`（字段定义见 `app/domain/schemas.py`）。

| # | 地址 | 方法 | 输入参数 | 输出结构 | 异常状态 | 认证 |
|---|---|---|---|---|---|---|
| 1 | `/api/v1/health` | GET | 无 | `{status, service, version, database, cache, ai{ready,fully_configured,missing_services}, auth_mode}` | 数据库异常时 `status=error` | 匿名 |
| 2 | `/api/v1/ai/status` | GET | 无 | `AIStatusOut`：`ready/fully_configured/missing_services/degraded_services/providers[]/modes/infrastructure` | — | 匿名 |
| 3 | `/api/v1/ai/stats` | GET | `analysis_id?`(query) | `AIStatsOut`：`scope/analysis_id/totals/by_modality/by_agent/by_model/recent_errors` | 404 分析不存在 | 匿名 |
| 4 | `/api/v1/ai/calls` | GET | `analysis_id?`, `limit?`(1-300, 默认 100) | `{items: AICallOut[], count}` | 404 | 匿名 |
| 5 | `/api/v1/analyses` | POST | `AnalysisCreate{nickname?}` | `AnalysisSnapshot`（初始 `draft`） | 422 校验失败 | 匿名 |
| 6 | `/api/v1/analyses/{analysis_id}` | GET | path `analysis_id` | `AnalysisSnapshot`（含 `progress{percent,label,mode,steps[]}`、`missing_services`、`error_code`、`current_agent`、`report_id`） | 404 | 匿名 |
| 7 | `/api/v1/analyses/{id}/photos` | POST | `view_type`(query: top/hairline/side/other)、`file`(multipart) | `AnalysisSnapshot`（含质检结论） | 400/413/422/404/409（分析已开始不可改） | 匿名 |
| 8 | `/api/v1/analyses/{id}/photos/{photo_id}` | DELETE | 两个 path 参数 | `AnalysisSnapshot`（状态重算） | 404/409 | 匿名 |
| 9 | `/api/v1/analyses/{id}/photos/{photo_id}/file` | GET | 两个 path 参数 | `image/jpeg` 二进制（`Cache-Control: private, max-age=300`） | 404 | 匿名 |
| 10 | `/api/v1/analyses/{id}/questionnaire` | PUT | `Questionnaire`（22 字段，见 `domain/schemas.py`） | `AnalysisSnapshot` | 422/404/409 | 匿名 |
| 11 | `/api/v1/analyses/{id}/start` | POST | path 参数 | `AnalysisSnapshot`（202；`queued` 或 `blocked_config`） | 404/409（`INVALID_STATE`）；配置缺失返回 `blocked_config` 而非报错 | 匿名 |
| 12 | `/api/v1/analyses/{id}/retry` | POST | path 参数 | `AnalysisSnapshot`（202） | 404/409 | 匿名 |
| 13 | `/api/v1/analyses/{id}/report` | GET | path 参数 | `ReportOut{id,analysis_id,status,version,created_at,content,markdown}` | 404 分析不存在 / 409 `REPORT_NOT_READY` | 匿名 |
| 14 | `/api/v1/reports/{report_id}` | GET | path 参数 | `ReportOut` | 404 | 匿名 |
| 15 | `/api/v1/analyses/{id}/report/export` | GET | `format`(query: md/json, 默认 md) | Markdown 或 JSON 附件（`Content-Disposition: attachment`） | 404/409/422 | 匿名 |
| 16 | `/api/v1/analyses/{id}/runs` | GET | path 参数 | `{analysis_id, runs: RunOut[]}` | 404 | 匿名 |
| 17 | `/api/v1/analyses/{id}/events` | GET | path 参数 | `{analysis_id, events: EventOut[]}` | 404 | 匿名 |
| 18 | `/api/v1/analyses/{id}/ai-calls` | GET | path 参数、`limit?`(1-300) | `{analysis_id, items: AICallOut[], count}` | 404 | 匿名 |

- 完整 OpenAPI 文档：启动后 `http://127.0.0.1:8000/docs`。
- 前端消费接口：1、2、5、6、7、8、10、11、12、13、15、16（17 个前端调用中的核心链路）。
- 跨任务接口：本阶段**不调用**其他任务接口；与其他任务的连接点仅在第六阶段整合（见第 8 节）。

---

## 6. 新增依赖及版本

服务端运行依赖（`services/api/requirements.txt`，Python 3.12+，本机 3.13 验证通过）：

```
fastapi==0.168.4      uvicorn==0.58.0       httpx==0.29.0
pydantic==2.14.4      pydantic-settings==2.16.4   SQLAlchemy==2.1.10
psycopg==3.3.10       psycopg-binary==3.3.10      pgvector==0.5.1
redis==8.2.1          pillow==13.0.0        python-multipart==0.0.37
python-dotenv==1.2.4  greenlet==3.5.6
```

测试依赖（`requirements-dev.txt`）：`pytest==9.2.0`、`pytest-asyncio==1.5.0`（`-r requirements.txt`）。
可选（未写入生产依赖）：`fastapi.testclient` 依赖 `httpx`（已含）、浏览器 E2E 需 `playwright-core`（通过 `PLAYWRIGHT_CORE_PATH` 指向外部安装）。

前端（`apps/web/package.json`）：Vue3 + TypeScript + `@dcloudio/uni-app` / `uni-h5` / `vite-plugin-uni`（vue3 版本线）、Vite、TypeScript；`npm install` 已生成 `package-lock.json`。
基础设施镜像（`docker-compose.yml`）：`pgvector/pgvector:pg16`、`redis:7-alpine`。

---

## 7. 环境变量清单

完整示例见 `.env.example`（**未配置真实密钥时服务仍可启动，但分析会在 `blocked_config` 明确停住**）。

| 分组 | 变量 | 默认值 / 说明 |
|---|---|---|
| 应用 | `APP_ENV`, `LOG_LEVEL`, `CORS_ORIGINS`, `APP_NAME/VERSION`（内置） | development / INFO / * |
| PostgreSQL | `DATABASE_URL` | `postgresql+psycopg://hairbee:hairbee@127.0.0.1:5432/hairbee` |
| Redis | `REDIS_URL`, `REDIS_KEY_PREFIX`, `REDIS_ENABLED`, `CACHE_TTL_SECONDS` | `redis://127.0.0.1:6379/0` / hairbee / true / 20 |
| 文件 | `DATA_DIR` | 默认项目根 `data/`（照片在 `uploads/`） |
| 文本模型 | `DEEPSEEK_API_KEY`, `DEEPSEEK_BASE_URL`, `DEEPSEEK_MODEL`, `DEEPSEEK_TIMEOUT_SECONDS`, `DEEPSEEK_MAX_RETRIES`, `DEEPSEEK_MAX_TOKENS`, `DEEPSEEK_TEMPERATURE` | `https://api.deepseek.com` / `deepseek-v4-flash` / 45 / 2 / 3200 / 0.25 |
| 文本备用 | `DEEPSEEK_FALLBACK_API_KEY`, `DEEPSEEK_FALLBACK_BASE_URL`, `DEEPSEEK_FALLBACK_MODEL` | 空 |
| 视觉模型 | `VISION_API_KEY`, `VISION_BASE_URL`, `VISION_MODEL`, `VISION_TIMEOUT_SECONDS`, `VISION_MAX_RETRIES`, `VISION_MAX_TOKENS`, `VISION_TEMPERATURE` | 百炼 OpenAI 兼容端点 / `qwen-vl-max` / 60 / 1 / 2600 / 0.1 |
| 视觉备用 | `VISION_FALLBACK_*`（3 项） | 空 |
| Embedding | `EMBEDDING_API_KEY`, `EMBEDDING_BASE_URL`, `EMBEDDING_MODEL`, `EMBEDDING_DIMENSIONS`, `EMBEDDING_TIMEOUT_SECONDS`, `EMBEDDING_MAX_RETRIES`, `KNOWLEDGE_TOP_K` | `text-embedding-v3` / 0（用模型默认维度）/ 30 / 2 / 4 |
| Embedding 备用 | `EMBEDDING_FALLBACK_*`（3 项） | 空 |
| Gateway 策略 | `AI_RETRY_BACKOFF_BASE_SECONDS`, `AI_RETRY_BACKOFF_MAX_SECONDS`, `AI_VALIDATION_MAX_RETRIES`, `AI_PRICING_JSON` | 0.4 / 5.0 / 1 / 空（用内置单价模板，需按厂商最新价覆盖） |
| 照片质检 | `MAX_PHOTOS`, `MIN_PHOTOS`, `REQUIRED_PHOTO_VIEWS`, `MAX_PHOTO_BYTES`, `MIN_PHOTO_SIDE`, `MAX_PHOTO_PIXELS`, `PHOTO_SHARPNESS_FAIL`, `PHOTO_SHARPNESS_WARN` | 6 / 2 / `top,hairline` / 10MB / 600 / 40M / 22 / 65 |
| 联调脚本 | `LIVE_ADMIN_DSN`, `LIVE_REDIS_URL`, `LIVE_DB_NAME`, `STUB_DELAY_SECONDS` | 仅 `scripts/live_verify.py` 与测试桩使用 |

**待接入外部模型环境变量**（本环境均未配置真实值）：`DEEPSEEK_API_KEY`、`VISION_API_KEY`、`EMBEDDING_API_KEY`。

---

## 8. 与其他模块的依赖关系

| 依赖方向 | 说明 |
|---|---|
| 第三阶段 → 第一阶段（foundation） | 需要 PostgreSQL + pgvector、Redis 基础设施与 `/api/v1` 前缀约定；本目录自带 `docker-compose.yml` 仅作本地联调，不替代第一阶段基础设施。 |
| 第三阶段 → 第二阶段（frontend） | 用户端页面由第二阶段负责；本目录 `apps/web` 仅为**第三阶段核心 AI 能力的联调界面**（Vue3/TS/uni-app H5），用于验证真实后端进度与报告链路，合并时可作为页面参考或以第二阶段页面为准。 |
| 第三阶段 ↔ 第四阶段（recommendation） | 本阶段 `RecommendationAgent` 输出的是**基于发质档案与知识检索的护理方案 / 成分指引**，与第四阶段商品推荐引擎是不同职责；如需对接商品库，需第六阶段定义适配层，本阶段未调用其接口、未修改 `app/recommendation/`。 |
| 第三阶段 → 第五阶段（user-center） | 需要登录鉴权、用户与资源归属校验；当前所有接口为匿名会话，接入后应在路由层统一挂载鉴权依赖并把 `analyses.user_id` 关联到用户表。**接入前禁止公网暴露**。 |
| 第三阶段 → 第六阶段（整合） | 需统一 `main.py` 入口（当前隔离目录与共享工作区各有一个不同职责的 `main.py`）、统一迁移基线、统一前端路由、统一模型密钥配置与费用单价。 |

数据库依赖说明：本阶段 8 张表为独立新增，未修改其他模块表结构；若第五阶段用户中心需要 `analyses` 关联用户，须由第六阶段执行**增量** `ALTER TABLE`（本阶段不执行破坏性迁移）。

---

## 9. 模拟数据所在位置

严格区分真实接口与模拟接口，**模拟数据未写死到任何正式业务组件**：

| 位置 | 类型 | 说明 |
|---|---|---|
| `services/api/tests/stub_provider.py` | 模型桩（Mock 适配层） | 实现 OpenAI 兼容 `/chat/completions` 与 `/embeddings` 的**模拟模型响应**，按提示词标记返回五智能体各自的合法结构化 JSON；支持注入 5xx、超时、非法 JSON、延迟等故障。仅测试使用。 |
| `services/api/tests/stub_provider_server.py` | 真实 HTTP 模型桩服务 | 把上述桩挂到 uvicorn 的 `127.0.0.1:18281`（文件头明确标注 `TEST ONLY`），供 `live_verify.py` 走真实 TCP/HTTP 链路。 |
| `services/api/tests/factories.py`、`conftest.py` | 测试数据工厂 | 生成问卷、计划、视觉证据、发质档案、推荐结果、内容结果及合成测试照片（Pillow 生成，非真实用户数据）。 |
| `services/api/.env.live` | 本地联调配置 | 指向上述测试桩地址与本地 PostgreSQL / Redis，**不含任何真实厂商密钥**。 |
| `services/api/app/ai/knowledge.py` 的 `KNOWLEDGE_DOCS` | 业务知识库（真实静态内容，非模拟接口） | 护理科普分块，用于 pgvector 检索；不是伪造的模型输出。 |
| `docs/verification/sample-*.jpg` | 合成样例照片 | 仅用于浏览器 E2E 上传测试。 |

前端 `apps/web/src/api/client.ts` 只调用真实后端 `/api/v1`，无 mock 分支、无写死的进度或报告数据。

---

## 10. 已知问题

1. **未接入真实厂商模型 API**：`DEEPSEEK_API_KEY`、`VISION_API_KEY`、`EMBEDDING_API_KEY` 在本环境均未配置；全部真实 HTTP 协议验证通过本地 OpenAI 兼容测试桩完成，模型输出的**语义质量未经真实模型验证**。
2. **模型 ID 需以实际服务配置为准**：`deepseek-v4-flash` 为统一规范给出的优先默认值；若厂商侧实际模型名 / 能力 / 参数不同，需通过 `DEEPSEEK_MODEL`、`VISION_MODEL`、`EMBEDDING_MODEL` 覆盖，并在 `AI_PRICING_JSON` 中同步更新单价。
3. **费用单价为模板值**：内置 `DEFAULT_PRICING` 仅作计费模板，不对准确性作承诺；未匹配单价时 `cost_cny=0`、`pricing_configured=false`（统计里单独计数）。
4. **鉴权缺失**：匿名会话 + UUID 资源，未接入第五阶段用户中心；不可公网暴露。
5. **进程内调度**：`engine.py` 使用进程内 asyncio 任务 + Redis 运行锁，不是分布式队列；多实例部署需由第六阶段替换为统一任务队列（Celery / RQ / 自研 worker），状态机与数据表可复用。
6. **无 Alembic 迁移文件**：采用 `create_all` 幂等初始化，跨任务共享迁移基线需第六阶段统一补齐。
7. **`knowledge_chunks` 向量维度**：`Vector()` 未固定维度（依赖首次写入的 embedding 维度）；`EMBEDDING_DIMENSIONS` 与真实模型维度不一致时会导致写入失败并降级为关键词检索，需接入真实 Embedding 后确认。
8. 前端浏览器 E2E 依赖外部 `playwright-core` 与系统 Edge，未写入项目生产依赖。

---

## 11. 尚未完成功能

- 真实 DeepSeek V4 Flash / 独立视觉模型 / 独立 Embedding 模型的**厂商 API 接入与实测**（等待密钥与实际服务配置）。
- 用户登录、鉴权中间件、资源归属校验（第五阶段 / 第六阶段）。
- 分布式任务队列与水平扩展（当前为进程内调度）。
- 与第四阶段商品推荐引擎、第二阶段正式用户端页面的接口整合。
- Alembic 统一迁移基线、生产环境部署（明确禁止本任务自行部署）。
- 真实照片数据下的视觉识别准确率评估、护理建议的医学合规评审（当前输出为日常护理参考，含危险信号提示）。

---

## 12. 实际测试结果

### 12.1 自动化测试（真实 PostgreSQL + pgvector + Redis + 模型桩）
```
cd services/api && ../../.venv/Scripts/python.exe -m pytest -q --disable-warnings --durations=8
52 passed, 1 warning in 127.53s (0:02:07)
```
日志留存：`docs/verification/backend-test-results.txt`。覆盖：五智能体独立契约与提示词、Gateway 重试 / 超时 / 5xx / 非法输出修复 / 备用端点 / 费用统计、状态机迁移、照片质检、缓存降级、E2E API（含失败重试、内容降级保留核心报告、blocked_config 阻断）。

### 12.2 真实 HTTP 接口测试（`scripts/live_verify.py`，结果 `docs/verification/live-api-results.json`）
- 场景 A `configured_full_chain_with_local_stub_models`：**通过**。真实 uvicorn 进程 `127.0.0.1:18282`，观测到进度 `planning 42% → vision_analysis 56% → profile_building 70% → recommending 82% → content_generating 93% → completed 100%`；五个智能体全部 `success`；报告 `final` v1、Markdown 3379 字符、7 日计划 7 天；知识检索 `mode=embedding`，命中 4 个来源；8 次模型调用全部成功（2916 tokens、¥0.013158）；状态事件 10 条与状态机迁移表一致；模型桩收到 8 次请求（模型 `deepseek-v4-flash` / `qwen-vl-max` / `text-embedding-v3`）。
- 场景 B `unconfigured_external_models_must_block`：**通过**。真实 uvicorn 进程 `127.0.0.1:18283`，显式清空密钥后 `start` 进入 `blocked_config`，`missing_services=["text","vision"]`、中文标签「DeepSeek 文本模型 / 独立视觉理解模型」；`planning` 步骤为 `blocked`，`runs_count=0`、`ai_calls_count=0`，报告接口返回 409 `REPORT_NOT_READY`。证明**未配置真实模型时不伪造结果**。
- `external_providers` 段明确列出三项待接入外部模型及其环境变量与 `configured_in_environment=false` 状态。

### 12.3 前端与浏览器实测
- `npm run type-check` 通过；`npm run build:h5` 通过（产物 `apps/web/dist/build/h5`，由 FastAPI 挂载到 `/`）。
- `apps/web/scripts/ui-e2e.cjs`（Playwright + Edge）真实交互：上传 2 张照片 → 问卷 → 启动 → 观测后端真实进度（截图 `ui-desktop-progress.png` 显示 56% / VisionAgent）→ 报告渲染 → 导出；桌面与移动两种视口截图齐全（`ui-*.png`），浏览器控制台零错误。

---

## 13. 后续合并注意事项

1. **以隔离目录为权威源**：`<WORKSPACE>/worktrees/feature-03-ai-agents/hairbee/`；共享工作区 `hairbee/services/api/app/` 下的同名文件为早期中间产物，合并时按第 3.2 节冲突记录处理，不要覆盖第五阶段 `main.py` 与第四阶段 `app/recommendation/`。
2. **入口整合**：第三阶段 `main.py` 挂载 `/api/v1` 的 18 个接口与构建后的 H5 静态资源；第五阶段 `main.py` 挂载 `/api/v1/auth`、`/api/v1/user-center`。第六阶段需合并 `create_app`、lifespan（Runtime 装配）与静态资源挂载，避免重复 `app.state.runtime`。
3. **配置合并**：`config.py` 的 `Settings` 与 `.env.example` 需与其他任务配置去重，统一 `DATABASE_URL` / `REDIS_URL` / 模型密钥；`CORS_ORIGINS` 与鉴权中间件由整合层统一。
4. **数据库**：`CREATE EXTENSION IF NOT EXISTS vector` + `create_all` 保持幂等；如需 `analyses.user_id`，由整合阶段执行增量迁移，不得重置共享库或删除表。
5. **前端取舍**：`apps/web` 为联调界面，与第二阶段 12 个高保真页面合并时以第二阶段页面为主，复用 `src/api/client.ts` 与 `src/types.ts` 的契约封装，删除重复样式而非覆盖对方文件。
6. **模型接入**：填入真实密钥后，先用 `/api/v1/ai/status` 确认 `fully_configured=true`，再跑一次 `scripts/live_verify.py` 的等价链路；按厂商实际模型 ID 调整 `*_MODEL` 与 `AI_PRICING_JSON`。
7. **鉴权**：第五阶段接入后在 `api/router.py` 统一挂载鉴权依赖，并把匿名 UUID 会话迁移到用户归属；在此之前不要开放公网。
8. **回归测试**：合并后重跑 `pytest -q`（需 PostgreSQL 测试库以 `_test` 结尾 + Redis）与 `npm run type-check && npm run build:h5`；保留全部源码与测试文件。

---

## 14. 当前代码所在分支或工作目录

- **独立工作目录（权威交付源）**：`D:/新建文件夹 (2)/spaces/2026_12_23_18-57-46/worktrees/feature-03-ai-agents/hairbee`
- 建议分支名（未在共享仓库创建）：`feature/03-ai-agents`。
- 未创建、未切换 git 分支：共享仓库 `D:/新建文件夹 (2)/spaces/2026_12_23_18-57-46` 当前检出 `feature/02-frontend`（HEAD `4eb6d53`）；为避免影响其他并行任务，按补充指令采用「隔离工作目录」方案，且根 `.gitignore` 已将 `hairbee/`、`worktrees/` 列为并行任务隔离目录（不纳入版本库）。
- 本地基础设施：嵌入式 PostgreSQL 16.2 + pgvector（`127.0.0.1:55433`）、Redis 7（`127.0.0.1:6380`），仅用于联调验证，不属于交付源码。

---

## 15. 对应提交记录或可交付源码位置

- 本任务**无独立提交记录**（隔离目录不纳入共享 git 仓库，见第 14 节）；共享仓库最近提交 `4eb6d53 feat(02-frontend): ...` 属于第二阶段，与本任务无关。
- **可交付源码位置**：上述第 14 节工作目录，包含全部源代码、五份提示词、8 个测试文件、两个验证脚本、前端工程、`README.md`、`.env.example`、`docker-compose.yml` 与本文档。
- **验证证据位置**：`docs/verification/`（`backend-test-results.txt`、`live-api-results.json`、`logs/*.log`、`ui-*.png`、`sample-*.jpg`）；交接文档 `docs/handover/03-ai-agents.md`。
- 保留全部源代码和测试文件，未自行合并其他任务成果，未部署生产环境。
