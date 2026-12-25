# 并行开发接口冻结文档（新一轮 · Round 2）

> 总控：GLM 5.3 主控 Agent
> 冻结时间：2026-12-25
> 仓库：`D:\workbuddy-hairbee`（分支 `feat/wechat-miniprogram`，领先 origin/main 1 个提交）
> 本文档一经写入即冻结。任何 Agent 不得单方面更改下列契约；如需变更，必须向主控提出「接口变更申请」，经批准后由主控统一更新此文档并通知所有 Agent。

---

## 1. 仓库现状快照（冻结口径）

- **已完成并入库**：第一~十四阶段全部核心代码。统一入口 `services/api/app/main.py` 按 `HAIRBEE_MODULES` 挂载 foundation / ai / recommendation / user_center / ops（第七阶段 OPC）五组路由；第十一阶段安全加固（认证AI接口、CORS收紧、生产启动校验）已在 HEAD 中。
- **测试基线（本机实测，2026-12-25）**：
  - `tests/foundation`：23 passed
  - `tests/ai`：57 passed（需 `TEST_DATABASE_URL=postgresql+psycopg://hairbee:hairbee_dev@127.0.0.1:55432/hairbee_test` 与 `TEST_REDIS_URL=redis://127.0.0.1:6380/15`）
  - `tests/recommendation` + `tests/test_user_center.py`：148 passed（同上环境变量）
  - 全套不得回退。任何 Agent 改动后必须保证以上套件仍全绿（除非其任务本身是修测试，且有主控批准）。
- **本地服务（已启动）**：PostgreSQL 16 于 `127.0.0.1:55432`（用户 hairbee / 密码 hairbee_dev，dev 库 `hairbee`，各测试库已存在）；Redis 于 `127.0.0.1:56379` 与 `127.0.0.1:6380`（分别供第一/三阶段测试）。
- **Python 环境**：`services/api/.venv`（已装 requirements.lock.txt 全部依赖 + pillow）。运行 Python 一律用 `services/api/.venv/Scripts/python.exe`。注意 `pgserver==0.1.4` 在 lock 中但本机不可装（已有独立 PG，无需它）。
- **Node**：v20.18.1。`apps/miniprogram` 已有 node_modules；`apps/web`、`apps/web-user-center` 无 node_modules（需要时 `npm install`）。

## 2. 冻结的核心契约

### 2.1 统一 API 契约（改动需主控批准）

以下路径为**已冻结契约**，任何 Agent 不得破坏其既有语义（详见 `docs/UNIFIED_API.md`）：

| 模块 | 路径前缀 | 认证 |
|---|---|---|
| 认证 | `POST /api/v1/auth/register|login|refresh|logout|wechat|demo`、`GET /api/v1/auth/me` | Bearer（第一阶段 JWT 双令牌） |
| 用户 | `GET/PATCH/PUT/DELETE /api/v1/users/me*`、`/users/me/preferences`、`/users/me/consents` | Bearer |
| AI 分析 | `/api/v1/analyses/*`、`/api/v1/reports/*`、`/api/v1/ai/*`（18 端点） | 统一入口下强制 Bearer + 归属校验（`app/integration/ai_access.py`）；单模块 ai 模式保持匿名 |
| 推荐 | `POST /api/v1/recommendations`、`GET /api/v1/products*`、`POST /api/v1/feedback`、`GET /api/v1/knowledge/*` | 统一入口下 Bearer，user_key 绑定登录用户 |
| 个人中心 | `/api/v1/user-center/*`（36 端点） | 第一阶段令牌经 `auth_bridge` 桥接 |
| 分析桥接 | `/api/v1/user-center/analyses/*`（8 端点） | Bearer，归属表 `integration_analysis_links` |
| OPC | `/api/v1/ops/*` | foundation+uc+recommendation 同开时挂载 |
| 响应信封 | 成功不统一包装；错误双形态 `code/message/data/request_id` + `error{code,message,details}` | — |

### 2.2 新增接口契约（本轮各 Agent 可新增，但必须遵守）

新增接口一律挂 `/api/v1/` 前缀，遵守统一错误信封，并在自己负责的文件里实现。**跨模块新增**（例如给 `apps/web` 的 httpAdapter 供数的后端端点）必须在“冻结契约补充”中申报并写入 `docs/round2/INTERFACE_FREEZE.md` 的 §4 追加表（由主控合并时统一登记）。本轮预登记者：

1. **AI 顾问聊天**（Agent B 实现，文件 `services/api/app/integration/advisor_router.py`）：
   - `GET /api/v1/advisor/messages` → `{"messages":[{"role":"user|assistant","text":str,"productIds":[str]?, "ingredientIds":[str]?, "suggestions":[str]?, "disclaimer":bool?, "link":{"label":str,"to":str}?}],"suggestions":[str]}`
   - `POST /api/v1/advisor/messages` body `{"text":str}` → `{"reply":{同上单条}}`；空文本 400、限流 429。
   - 匿名可用（与第二阶段前端 mock 语义对齐）；若带合法 Bearer 则记录 user_id 用于个性化。底层调用 AI Gateway（DeepSeek），未配置密钥时走规则降级并在 reply 中带 `disclaimer:true`，**不得伪造模型输出**。
2. **web 前端 remote 模式聚合端点**(Agent A 实现，文件 `services/api/app/api/v1/web_overview.py`，路由挂 `services/api/app/api/v1/router.py`)：
   - `GET /api/v1/home/overview`（Bearer 可选）：聚合 `/user-center/overview` + 最新报告摘要 + 今日打卡 + Top 推荐，返回结构对齐 `apps/web/src/types/index.ts#HomeOverview`。
   - `GET /api/v1/questionnaire`：返回 8 题问卷（从第三阶段问卷配置读取），对齐 `DiagnosisQuestion[]`。
   - 其余 web 端点尽量**复用现有路由**：`/products`、`/user-center/*`、`/user-center/analyses/*`、`/user-center/checkins/*`、`/user-center/coupons/*`、`/user-center/favorites`。Web 前端 Agent E 需在本轮把 `httpAdapter.ts` 的映射改为指向这些真实端点，只有真实端点确实缺口的才新增后端。
3. **小程序登录**（Agent A 实现，在 `app/main.py` 无需改；复用第一阶段 `/auth/*`）：小程序 Agent C 使用微信登录 `POST /api/v1/auth/wechat`（未配置 AppID 返回 50310，前端需处理降级为演示/游客模式）。

### 2.3 数据结构契约（冻结）

- 表前缀隔离不变：`users` 系（第一阶段）、AI 8 表（第三阶段 create_all）、`reco_*` 13 表（第四阶段 SQL 迁移）、`uc_*` 22 表（第五阶段 SQL）、`integration_*`（桥接）。
- **禁止**任何 DROP / TRUNCATE / 破坏性 ALTER；新表新列一律 `IF NOT EXISTS` 幂等或新迁移。
- 用户身份权威：第一阶段 `users`；`uc_users` 由桥接幂等开通。**不得**尝试合表或历史迁移（REMAINING_TASKS #3 既有决策）。
- 知识库：第四阶段 `reco_kb_*` 53 篇为权威库；第三阶段内嵌 10 篇仅作降级。本轮知识库统一任务（Agent C）改 `app/ai/knowledge.py` 检索路径时，必须保留内嵌降级分支，且 `tests/ai` 全绿为验收标准。

### 2.4 错误码（冻结）

沿用 `FOUNDATION_CODE_MAP`：40100 AUTH_REQUIRED、40101 TOKEN_EXPIRED、40102 TOKEN_INVALID、40300 FORBIDDEN、40310 DEMO_ONLY、40320 ACCOUNT_DISABLED、40400 NOT_FOUND、40900 CONFLICT、42200 VALIDATION_ERROR、42900 RATE_LIMITED、50000 INTERNAL_ERROR、50300 SERVICE_UNAVAILABLE、50310 PROVIDER_NOT_CONFIGURED。新增业务码向主控申请，登记后使用。

### 2.5 诚实性约束（不可协商）

- 禁止 Mock 冒充真实：任何“接入”必须真实调用后端或真实文件；无法真实时明确降级并标注。
- 无模型密钥时：AI 任务进 `blocked_config`，不伪造结果。
- 新前端功能不得虚构后端能力；需要后端支持而缺失的，写入任务报告由主控协调。
- 简体中文、无 Emoji 图标、遵守 `docs/DESIGN_SYSTEM.md`。

## 3. 目录所有权（每个 Agent 只改自己名录下的文件）

| Agent | 分支 | 独占目录/文件 |
|---|---|---|
| A 后端融合 | `feature/A-backend-gaps` | `services/api/app/api/v1/**`（新增 web_overview 等）、`services/api/app/integration/advisor_router.py`（契约实现占位如 B 未就绪）、`docs/api/**` |
| B AI/顾问 | `feature/B-advisor-ai` | `services/api/app/ai/**`、`services/api/app/integration/advisor_router.py`、`services/api/app/agents/**`、`services/api/app/workflows/**` |
| C 小程序 | `feature/C-miniprogram` | `apps/miniprogram/**` |
| D 推荐知识库 | `feature/D-kb-unify` | `services/api/app/ai/knowledge.py`、`services/api/app/recommendation/knowledge_search.py`、`data/knowledge/**` |
| E Web 前端 | `feature/E-web-remote` | `apps/web/**` |
| F 质量审查 | `feature/F-qg`（只读+测试目录写入） | `services/api/tests/round2/**`、`docs/verification/round2/**` |

**共享文件协调点**（只允许主控在合并阶段触碰；Agent 需要改动的，在任务报告中提出申请）：
`services/api/app/main.py`（挂载新路由）、`services/api/pytest.ini`、`services/api/requirements*.txt`、`docs/UNIFIED_API.md`、`docs/REMAINING_TASKS.md`。

为避免共享文件冲突，本轮约定：
- Agent B 直接在 `app/integration/advisor_router.py` 内实现路由并在文件尾部提供 `def register(app)` 辅助函数；**不改 main.py**。主控合并时统一挂载。
- Agent A 新端点写入 `app/api/v1/web_overview.py` 并在 `app/api/v1/router.py` 中 `include_router`——该文件本轮专属 A，其余 Agent 不得触碰。
- Agent D 只改 `app/ai/knowledge.py` 的检索实现与 `app/recommendation/knowledge_search.py`，不改表结构。

## 4. 验证环境（所有 Agent 统一使用）

### 4.0 worktree 隔离（本轮强制）

并行期间**每个 Agent 在自己独立的 git worktree 里工作**，互不共享工作区，避免分支互相打架：

| Agent | worktree 绝对路径 | 分支 |
|---|---|---|
| A | `D:\hairbee-wt\A` | `feature/A-backend-gaps` |
| B | `D:\hairbee-wt\B` | `feature/B-advisor-ai` |
| C | `D:\hairbee-wt\C` | `feature/C-miniprogram` |
| D | `D:\hairbee-wt\D` | `feature/D-kb-unify` |
| E | `D:\hairbee-wt\E` | `feature/E-web-remote` |
| F | `D:\hairbee-wt\F` | `feature/F-qg` |

- 只在**自己的** worktree 目录内增删改文件；**禁止** `cd` 到 `D:\workbuddy-hairbee` 或其他 Agent 的 worktree 做修改。
- **禁止** `git checkout` / `git switch` 切分支，**禁止** `git rebase`、`git merge`、`git push`；只允许 `git add` / `git commit` / `git status` / `git diff` / `git log`。
- 每个 worktree 有**两个** `.env`（都已被 `.gitignore` 第 2 行 `.env` 覆盖，不会入库，**不要覆盖、不要提交**）：
  - `services/api/.env` —— 第三阶段 `Settings` 从 `services/api/` 目录读；
  - **`<worktree根>/.env`** —— `tests/phase8_e2e/harness.py` 用的是 `ROOT = API_DIR.parents[1]`，即 **worktree 根目录**，缺失会直接 `SystemExit`（F_REPORT **P1-1** 已证实）。主控已为 A~F 与 integration 全部补齐。
- `apps/web/node_modules`、`apps/miniprogram/node_modules` 通过目录联接共享主仓库已装依赖，**不要 npm install**（会写坏共享目录）；若确实缺包，报告给主控。

#### 4.0.1 开发服务器端口独占（**实测踩坑，强制**）

`apps/web/scripts/e2e.mjs` 第 5 行是 `const BASE = process.env.QA_BASE || "http://127.0.0.1:5188"`——**e2e 只连接已存在的服务，自己不启动 server**。因此若两个 Agent 同时用 5188，后跑的那个会**打到别人的 dev server 上**，测出的是别人的代码，结果完全无效。

（实证：Agent G 在 15:04 发现自己的 worktree 出现了非本轮运行产生的 12 个 PNG 改动，核查后确认是另一 worktree 的 e2e 运行写到了同一个 `apps/web/docs/qa/flows/` 相对路径；同时段 Agent E 的 vite 也在 5188。）

**分配（各 Agent 必须用 `QA_BASE` 指向自己的端口）：**

| Agent | dev server 端口 | 启动与验证命令 |
|---|---|---|
| E | **5188**（默认） | `npm run dev` 后 `npm run qa:e2e` |
| G | **5190** | `npx vite --port 5190 --strictPort` 后 `QA_BASE=http://127.0.0.1:5190 npm run qa:e2e` |
| 主控（集成回归） | **5199** | `npx vite --port 5199 --strictPort` 后 `QA_BASE=http://127.0.0.1:5199 npm run qa:e2e` |

规则：
1. 跑 `qa:e2e` / `qa:extra` 前先确认端口是自己的：`netstat -ano | grep ":<port>"`；不是自己的进程就去查，**不要直接跑**。
2. 跑完**必须**关掉 dev server（注意 `npm run dev` 只杀 npm 父进程，vite 子进程会残留占用端口——需 `taskkill //PID <pid> //F` 清理）。
3. `docs/qa/flows/*.png` 与 `e2e-report.json` 是**仓库已跟踪的基线产物**，每次跑 e2e 都会重写。只提交**自己改动导致**的截图变化；与本次任务无关的像素差异要还原（`git checkout -- <path>`），不要混进 commit。

### 4.1 每个 Agent 独占的数据库与 Redis DB（强制，禁止串用）

`tests/ai` 的 conftest 会 `flushdb()`、`phase8_e2e` 也会 flush，若共用 Redis DB 会互相清空数据，因此按下表**独占分配**：

| Agent | 回归库（既有套件） | 新测试库（`tests/round2`） | Redis URL |
|---|---|---|---|
| A | `hairbee_a_foundation_test` | `hairbee_a_test` | `redis://127.0.0.1:56379/3` |
| B | `hairbee_b_test` | `hairbee_b_test` | `redis://127.0.0.1:56379/4` |
| C | —（前端，无 pytest） | — | — |
| D | `hairbee_d_test` | `hairbee_d_test` | `redis://127.0.0.1:56379/5` |
| E | —（前端，无 pytest） | — | — |
| F | `hairbee_f_test` / `hairbee_f_foundation_test` | `hairbee_f_round2_test` | `redis://127.0.0.1:56379/6` |

- 全部库已创建并启用 `pgvector`；**禁止 `DROP DATABASE`、禁止 `TRUNCATE` 别的库**。
- Redis 服务端：`127.0.0.1:56379`（另有一个 `6380`，历史遗留，本轮**不要用**）。
- F 跑 `phase8_e2e` 时额外指定：`PHASE8_REDIS_URL=redis://127.0.0.1:56379/9`（默认值即此，独占即可）。

### 4.2 测试命令模板（在各自 worktree 的 `services/api/` 下执行）

Python 解释器统一用**主仓库 venv 的绝对路径**：`D:/workbuddy-hairbee/services/api/.venv/Scripts/python.exe`（各 worktree 无自己的 venv，且该 venv 未安装 `app` 包，`app` 从当前工作目录解析——已验证 worktree 内 `import app` 解析到自己目录）。

```bash
# A：foundation 回归（基线 23 passed，不得回退）
cd D:/hairbee-wt/A/services/api
TEST_DATABASE_URL="postgresql+asyncpg://hairbee:hairbee_dev@127.0.0.1:55432/hairbee_a_foundation_test" \
TEST_REDIS_URL="redis://127.0.0.1:56379/3" \
D:/workbuddy-hairbee/services/api/.venv/Scripts/python.exe -m pytest tests/foundation -q

# B：AI 回归（基线 57 passed）
cd D:/hairbee-wt/B/services/api
TEST_DATABASE_URL="postgresql+psycopg://hairbee:hairbee_dev@127.0.0.1:55432/hairbee_b_test" \
TEST_REDIS_URL="redis://127.0.0.1:56379/4" \
D:/workbuddy-hairbee/services/api/.venv/Scripts/python.exe -m pytest tests/ai -q

# D：AI 57 + reco 124
cd D:/hairbee-wt/D/services/api
TEST_DATABASE_URL="postgresql+psycopg://hairbee:hairbee_dev@127.0.0.1:55432/hairbee_d_test" \
RECO_TEST_DATABASE_URL="postgresql+psycopg://hairbee:hairbee_dev@127.0.0.1:55432/hairbee_d_test" \
TEST_REDIS_URL="redis://127.0.0.1:56379/5" \
D:/workbuddy-hairbee/services/api/.venv/Scripts/python.exe -m pytest tests/ai tests/recommendation -q

# F：全量回归 + phase8_e2e
cd D:/hairbee-wt/F/services/api
TEST_DATABASE_URL="postgresql+asyncpg://hairbee:hairbee_dev@127.0.0.1:55432/hairbee_f_foundation_test" \
TEST_REDIS_URL="redis://127.0.0.1:56379/6" \
D:/workbuddy-hairbee/services/api/.venv/Scripts/python.exe -m pytest tests/foundation -q
TEST_DATABASE_URL="postgresql+psycopg://hairbee:hairbee_dev@127.0.0.1:55432/hairbee_f_test" \
RECO_TEST_DATABASE_URL="postgresql+psycopg://hairbee:hairbee_dev@127.0.0.1:55432/hairbee_f_test" \
TEST_REDIS_URL="redis://127.0.0.1:56379/6" \
D:/workbuddy-hairbee/services/api/.venv/Scripts/python.exe -m pytest tests/ai tests/recommendation tests/test_user_center.py -q
# phase8_e2e 需要 .env 已存在（worktree 已复制）
```

- **重要（已验证的坑）**：不要把这些套件放在**同一次 pytest 调用**里跑（foundation 与 recommendation 的 `conftest.py` 同名，合并运行会 `ImportError`）；分套件运行是本项目既定做法。
- PG：`127.0.0.1:55432`（hairbee/hairbee_dev）；Redis：`127.0.0.1:56379`。

## 5. Git 纪律

1. 每个 Agent 从 `feat/wechat-miniprogram` HEAD（31d74eb）拉自己的分支，禁止从其他 Agent 分支拉。
2. 提交粒度：一个功能一个 commit，消息格式 `feat(<范围>): <描述>`，范围用 a/b/c/d/e/f。
3. **不 push 远程，不合并到 integration/hairbee-v1 或 main**——由主控统一合并。
4. 不删除已有功能文件；改动超范围文件视为违约，主控将 reject。
5. 每个工作完成后在分支留下 commit，并输出任务报告（改了什么/验证结果/留给主控的事项）。

## 6. 六个 Agent 的任务书（冻结版）

### Agent A —— 后端补口（branch `feature/A-backend-gaps`）
范围：`services/api/app/api/v1/**`、`app/integration/advisor_router.py`（如 B 未完成则先提供规则降级版，签名按 §2.2 冻结契约）
任务：
1. 新增 `GET /api/v1/home/overview`（聚合打卡/蜜豆/最新报告/推荐：内部调用现有 service，不重复造轮子）。
2. 新增 `GET /api/v1/questionnaire`（返回第三阶段问卷 8 题，结构对齐 web 前端 `DiagnosisQuestion`）。
3. 若 `advisor_router.py` 尚无实现，按 §2.2 写规则降级版；若 B 已提交则不动。
4. 补充 OpenAPI 文档 `docs/api/06-round2-api.md`。
验收：`tests/foundation` 仍 23 绿；新增端点附 pytest 用例（放 `tests/round2/`，独立新文件，不碰既有测试）。

### Agent B —— AI 顾问（branch `feature/B-advisor-ai`）
范围：`app/integration/advisor_router.py`、`app/ai/**`
任务：
1. 实现冻结契约 §2.2-1 的 advisor 端点：有 `DEEPSEEK_API_KEY` 走 AI Gateway 真调用（系统提示词限定发质洗护域，输出 JSON），失败/未配置降级到规则引擎（参考 `apps/web/src/domain/advisor.ts` 的意图分类，移植到后端）。
2. 每次真实调用记入 `ai_calls`；预算超限降级；绝不伪造。
3. 匿名可用 + 可选 Bearer；限流 10/min/IP。
验收：`tests/ai` 契约数不回退（57）；为 advisor 写 `tests/round2/test_advisor.py`（含真实网关 stub 与降级两路径）。

### Agent C —— 小程序接真实后端（branch `feature/C-miniprogram`）
范围：`apps/miniprogram/**`（后端缺口的接口先按 §2.2 已冻结契约对接，不自己造后端）
任务：
1. 新增 `src/services/httpAdapter.ts`（wx.request 基座，Bearer 从 storage `fxm:token` 注入，401 清凭证），与现有 mockAdapter 同接口；`VITE_API_MODE` 切换（默认 mock 保持演示可用）。
2. 检测页接 `/api/v1/user-center/analyses` 链路（建任务→传照→问卷→start→轮询→报告），问卷映射到 `/api/v1/questionnaire`。
3. 顾问页接 `/api/v1/advisor/messages`。
4. 登录页接 `POST /api/v1/auth/login|register|wechat`；wechat 未配置 50310 时降级提示。
验收：`npm run build:mp-weixin` 通过；mock 模式行为完全不变；写 `apps/miniprogram/verification/round2-notes.md` 说明已接端点与降级行为。

### Agent D —— 知识库统一（branch `feature/D-kb-unify`）
范围：`app/ai/knowledge.py`、`app/recommendation/knowledge_search.py`、`data/knowledge/**`
任务：
1. 把第三阶段分析链路 RAG 从内嵌 10 篇改为优先检索 `reco_kb_chunks`（仅 `published`），Embedding 未配置走本地 hash 向量/词法混合（复用第四阶段 `embeddings.py` 的 local_hash 模式），内嵌 10 篇降级保留。
2. 引用输出带 `evidence`（来源 reco_kb 文档 id 与标题）。
3. **不改表结构**、不改第四阶段 API 契约。
验收：`tests/ai` 全绿（57）+ `tests/recommendation` 全绿（124）；为统一检索写 `tests/round2/test_kb_unified.py`。

### Agent E —— Web 前端接真实后端（branch `feature/E-web-remote`）
范围：`apps/web/**`
任务：
1. 新增登录/注册页（对齐设计系统，路由 `/login`），`POST /api/v1/auth/login|register`，token 存 `fxm:token`；路由守卫：需登录页面未登录跳 `/login`（HomeView 等浏览型页面除外）。
2. `services/index.ts` 支持 `VITE_API_MODE=remote` 下全部走 `httpAdapter`；改写 `httpAdapter.ts` 映射到真实端点：问卷 `/questionnaire`、商品 `/products*`、收藏 `/user-center/favorites`、打卡 `/user-center/checkins*`、券 `/user-center/coupons*`、报告经 `/user-center/analyses`、概览 `/home/overview`、手机号 `/user-center/phone/send-code`+`/phone/bind`（补验证码两步 UI）。
3. 顾问页接 `/api/v1/advisor/messages`。
4. mock 模式行为保持不变（默认仍 mock）；`npm run typecheck` 与 `npm run qa:e2e`（mock 模式）必须依旧通过。
验收：typecheck 0 错、qa:e2e 30/30；remote 模式冒烟用例脚本 `apps/web/scripts/remote-smoke.mjs`（对本地 8020 起的服务跑通登录→概览→商品→打卡核心链）。

### Agent F —— 质量与安全（branch `feature/F-qg`，只读代码 + 新增测试）
任务：
1. 写 `tests/round2/`：阶段间契约守护测试（例如 advisor 响应结构、home/overview 字段、错误信封双形态）——**依赖 A/B 产出之前先写骨架并在各自接口就绪后补断言**；本轮先落盘认领，最终测试以合并后主控跑通为准。
2. 复审 A/B/D 新增后端代码的安全性：越权（IDOR）、注 入、限流缺失、日志泄露 —— 输出 `docs/verification/round2/security-review.md`。
3. 维护 `docs/round2/PROGRESS.md`（各 Agent 交付状态表）。
验收：不修改任何 `app/` 生产代码；`tests/foundation` 等既有套件零改动。

## 7. Agent 输入输出规范

- **输入**：本冻结文档 + 所辖目录现行代码 + `docs/UNIFIED_API.md`。
- **输出**：分支上的 commits + 交付说明（改动清单、验证命令与结果、开放问题）。
- Agent 间不得直接互改文件；接口需求走 §4 冻结契约，缺口记录在自己交付说明中。

## 8. 主控合并计划

1. 收齐 A~F 交付（或超时按现状收）。
2. 按依赖序合并：D（知识库）→ B（advisor）→ A（后端补口/占位替换）→ C（小程序）→ E（web）→ F（测试）。
3. 每次合并跑对应套件；冲突由主控裁决，以冻结契约为准。
4. 全量测试 → 生成《本轮交付报告》（含修改文件清单、新功能清单、测试报告、遗留项）。
