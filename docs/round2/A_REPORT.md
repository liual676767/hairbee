# Round 2 / Agent A 交付报告 —— 后端补口（Web 聚合端点 + 顾问规则降级）

- 分支：`feature/A-backend-gaps`（worktree `D:\hairbee-wt\A`，基线 `25cf367`）
- 日期：2026-12-25
- 任务依据：`docs/round2/AGENT_A_BRIEF.md`、`docs/round2/INTERFACE_FREEZE.md` §2.2 / §2.5 / §6
- 接口说明：`docs/api/06-round2-api.md`（含全部真实抓取的请求/响应样例）

---

## 1. 改动清单

| 文件 | 类型 | 说明 |
|---|---|---|
| `services/api/app/api/v1/web_overview.py` | 新增（483 行） | `GET /api/v1/home/overview`、`GET /api/v1/questionnaire` 实现与内部组装函数 |
| `services/api/app/api/v1/questionnaire_data.py` | 新增（167 行） | 八题问卷后端权威副本（手写对齐 `apps/web/src/data/questionnaire.ts`，未 import 前端代码） |
| `services/api/app/api/v1/router.py` | 修改（+3 行） | `from app.api.v1 import web_overview` + `api_router.include_router(web_overview.router)`（本轮该文件归 A 独占） |
| `services/api/app/integration/advisor_router.py` | 新增（648 行） | 顾问规则降级版，暴露幂等 `register(app)`；**未改 `app/main.py`** |
| `services/api/tests/round2/conftest.py` | 新增 | 独立夹具：`hairbee_a_test` 建库/重建 schema/迁移/导入并发布演示商品集；Redis DB 3；单 TestClient |
| `services/api/tests/round2/test_web_overview.py` | 新增 | 5 个用例（匿名结构、统计同源、打卡/报告/推荐实时反映、无效令牌、问卷契约） |
| `services/api/tests/round2/test_advisor.py` | 新增 | 12 个用例（含 7 个规则分支参数化）：register 幂等、GET/POST 契约、空文本、真实商品 ID、429、登录读报告 |
| `docs/api/06-round2-api.md` | 新增 | 新端点 API 规范（真实抓取样例） |
| `docs/round2/A_REPORT.md` | 新增 | 本报告 |

未改动（遵守共享文件禁令）：`app/main.py`、`pytest.ini`、`requirements*`、`docs/UNIFIED_API.md`、`docs/REMAINING_TASKS.md`、`apps/**`、`app/ai/**`、`app/ops/**`、既有测试与既有迁移。本轮**无数据库结构变更**（未新建表/列，故无迁移文件）。

---

## 2. 提交记录（`git log --oneline`）

```
5c7015e docs(a): 新增 Round 2 Web 聚合与顾问端点 API 说明（真实抓取样例）
65bfcda test(a): 新增 tests/round2 独立测试套件（overview/questionnaire/advisor）
94270f0 feat(a): 新增 AI 顾问规则降级版 /api/v1/advisor/messages（register 挂载）
d5071e8 feat(a): 新增首页聚合 GET /api/v1/home/overview 与八题问卷 GET /api/v1/questionnaire
```

（基线 `25cf367`；以上 4 个提交均在 `feature/A-backend-gaps`，未做任何 checkout/merge/rebase/push。）

---

## 3. 验证结果（真实输出）

### 3.1 foundation 回归（必须保持 23 passed）

```bash
cd D:/hairbee-wt/A/services/api
TEST_DATABASE_URL="postgresql+asyncpg://hairbee:hairbee_dev@127.0.0.1:55432/hairbee_a_foundation_test" \
TEST_REDIS_URL="redis://127.0.0.1:56379/3" \
D:/workbuddy-hairbee/services/api/.venv/Scripts/python.exe -m pytest tests/foundation -q
```

真实输出：

```
.......................                                                  [100%]
=============================== warnings summary ===============================
..\..\..\..\workbuddy-hairbee\services\api\.venv\Lib\site-packages\fastapi\testclient.py:1
  .../fastapi/testclient.py:1: StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
    from starlette.testclient import TestClient as TestClient  # noqa
-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
23 passed, 1 warning in 28.11s
```

### 3.2 新增 round2 套件

```bash
cd D:/hairbee-wt/A/services/api
TEST_DATABASE_URL="postgresql+asyncpg://hairbee:hairbee_dev@127.0.0.1:55432/hairbee_a_test" \
TEST_REDIS_URL="redis://127.0.0.1:56379/3" \
D:/workbuddy-hairbee/services/api/.venv/Scripts/python.exe -m pytest tests/round2 -q
```

真实输出：

```
.................                                                        [100%]
=============================== warnings summary ===============================
tests/round2/test_advisor.py::test_advisor_get_returns_frozen_contract
  .../fastapi/testclient.py:1: StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
    from starlette.testclient import TestClient as TestClient  # noqa
-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
17 passed, 1 warning in 7.29s
```

收集到 17 个用例（13 个函数，其中规则分支参数化 7 条）：`tests/round2/test_web_overview.py` 5 个 + `tests/round2/test_advisor.py` 12 个。

> 两套件**分开执行**（项目既定：两套 conftest 同名，混跑会 ImportError；已按要求不合并调用）。

### 3.3 统一入口真实抓取（uvicorn `127.0.0.1:8021`）

启动方式（模拟主控合并后的挂载）：

```python
application = create_app(modules=("foundation", "recommendation", "user_center"))
from app.integration.advisor_router import register as register_advisor
register_advisor(application)
uvicorn.run(application, host="127.0.0.1", port=8021)
```

环境：`DATABASE_URL=...hairbee_a_test`、`REDIS_URL=redis://127.0.0.1:56379/3`、`RECO_CACHE_ENABLED=false`、
`APP_ENV=test`、演示商品数据集 `round2-a-products-v1` 已发布（31 商品 / 已审核）。

抓取到的真实结果（完整 JSON 见 `docs/api/06-round2-api.md`）：

| # | 请求 | 状态 | 关键真实值 |
|---|---|---|---|
| 01 | `GET /api/v1/home/overview` 匿名 | 200 | `demo_mode=true`、`latestReport=null`、`recommendations=[]`、四项统计 0、`milestones` 奖励 20/40/80、响应头 `x-request-id` |
| 02 | `GET /api/v1/questionnaire` | 200 | `total=8`、`version=web-diagnosis-8q-v1`、8 题各 4 选项 |
| 03 | `GET /api/v1/home/overview` 新注册用户 | 200 | `demo_mode=false`、`beans=100`（见面礼）、`couponCount=1`、`recommendations=[]` + 「未填写发质/头皮类型」说明 |
| 04 | `POST /api/v1/user-center/checkins` | 201 | 真实打卡成功 |
| 05 | `PATCH /api/v1/user-center/profile` | 200 | `hair_type=fine, scalp_type=oily` |
| 06 | `GET /api/v1/user-center/overview` | 200 | `points_balance=105`、`coupons_usable=1`、`checkin_days=1`、`current_streak=1` |
| 07 | `GET /api/v1/home/overview` 登录 | 200 | 与 06 同源：`beans=105`、`couponCount=1`、`reportCount=0`、`todayChecked=true`、`streak=1`；`recommendations` 3 条，首条 `DEMO-P-001`（岚序净澈控油蓬松洗发水，59.0 元，`fitScore=88`），理由为第四阶段 `why_recommended` 原文 |
| 08 | `GET /api/v1/advisor/messages` 登录 | 200 | `engine=rule_engine`、`implementation=agent-a-rule-fallback/v1`、`model_ready=false`、`auth=user`、`rate_limit=10/min/IP` |
| 09 | `POST /api/v1/advisor/messages` 「头皮出油快怎么办？」 | 200 | 命中控油分支；`productIds=[DEMO-P-024, DEMO-P-014, DEMO-P-009]`（均为真实商品库 ID），`disclaimer=true` |
| 10 | `POST /api/v1/advisor/messages` 「为什么给我推荐这款？」 | 200 | 走真实推荐引擎，`productIds=[DEMO-P-001, DEMO-P-017, DEMO-P-014]`，正文含匹配度 88%/87%/87% |
| 11 | `POST /api/v1/advisor/messages` 空文本 | 400 | `code=40000`、`error.code=EMPTY_MESSAGE`、双信封 |
| 12 | `GET /api/v1/home/overview` 无效令牌 | 401 | `code=40100`、`error.code=TOKEN_INVALID`、双信封 |
| 13 | 插入 1 条 `uc_reports` 后 `GET /api/v1/home/overview` | 200 | `latestReport` 含 `score=76`、`analysisId`、6 项 `metrics`、`isProjection=true`、`profile=null` + `profileNote`；`reportCount=1` |
| 14 | 同 IP 连续 `POST /advisor/messages`（第 11 次起） | 429 | `code=42900`、`error.code=RATE_LIMITED` |

另：启动后 `GET /openapi.json` 共 95 条路径，其中
`/api/v1/home/overview -> ['get']`、`/api/v1/questionnaire -> ['get']`、`/api/v1/advisor/messages -> ['get','post']`。

> 说明：第 13 条的报告由脚本直接写入 `uc_reports`（模拟"分析报告已同步到个人中心"的投影行），
> **没有**调用 AI 模块生成模型结果，避免在验收中伪造 AI 输出；真实环境该行由第三阶段分析链路写入。

---

## 4. 设计与判断依据（"诚实优先"落点）

1. **`latestReport` 是投影摘要而不是完整 `AnalysisReport`**
   `uc_reports` 表没有发质档案、逐项 issue、AI 元数据。为了让前端 `HomeOverview` 字段类型成立，
   后端返回投影摘要，并额外给出 `isProjection: true`、`profile: null`、`profileNote`、`analysisId`。
   判断依据：宁可让前端显式处理 `profile === null`，也不能编造发质倾向数据（§2.5 禁止 Mock 冒充真实）。

2. **`qualityScore` 固定 0、`reviews` 空数组**
   后端商品库没有质量评分与用户评论字段。字段保留是为了 `Product` 类型完整，但值不伪造，
   并附 `qualityScoreNote`「前端不得据此排序」。

3. **`visual.palette/shape` 是按品类+功效标签确定性派生的视觉占位键**
   不是包装实物，不随请求变化（同一商品恒定），只用于前端瓶型占位。

4. **打卡里程碑奖励取后端真实档位（7/14/21 → 20/40/80）而不是前端 mock 的 20/30/100**
   依据 `app/user_center/constants.py#STREAK_REWARDS`。前端 remote 模式应以后端为准；此处差异已在
   API 文档 §2.7 明示，属真实配置差异而非实现错误。

5. **匿名 ≠ 假登录**：匿名返回 `demo_mode: true` 中性结构（不返回任何报告/推荐）；
   带无效 Bearer 返回 401 而非静默降级为匿名，避免前端留着坏令牌继续"看似已登录"。

6. **推荐失败的降级是"空数组 + 原因"**：画像缺失、数据集未发布、引擎异常分别给出不同
   `recommendations_note`，绝不用静态商品列表顶替。

7. **问卷不 import 前端代码**：按任务书要求手写后端副本，并逐字符串校验与
   `apps/web/src/data/questionnaire.ts` 一致（脚本比对：题目 id / eyebrow / title / description /
   每个选项 value / label / hint 全部命中前端源文件，缺失列表为空）。额外加 `label = title`
   以兼容冻结契约的单行读取写法。

8. **顾问不冒充模型**：所有回复 `engine="rule_engine"`、`disclaimer=true`，
   `meta.model_ready` 只反映 `DEEPSEEK_API_KEY` 是否存在，即使配置了密钥也声明"本构建未调用模型"。
   商品 ID 全部来自 `reco_products` 当前已发布版本；取不到时返回空数组并说明。

9. **`register(app)` 幂等用 `app.state` 标记而不是遍历 `app.routes`**
   实测本机 `fastapi 0.168.4 / starlette 1.11.2` 的 `include_router` 是惰性包装，
   `app.routes` 中是 `_IncludedRouter` 对象、没有 `.path` 属性（遍历会 `AttributeError`）。
   因此用 `app.state.advisor_router_registered` 标记，并用 `app.openapi()["paths"]` 验证只注册一次。

10. **测试隔离**：`tests/round2/conftest.py` 只重建 `hairbee_a_test` 的 `public` schema，
    Redis 只清理 `hairbee:rl:*` 与 `hairbee:advisor:*` 前缀键，不触碰任何其他测试库/DB。
    测试中导入并发布演示数据集 `round2-a-products-v1`，因此断言 `DEMO-P-*` 商品来自真实数据库。

11. **测试库名以冻结文档为准（`hairbee_a_test`，而非任务书里的 `hairbee_round2_test`）**
    `AGENT_A_BRIEF.md` 写「库用 `hairbee_round2_test`」，但 `INTERFACE_FREEZE.md` §4.1
    在本轮并行开发中给 A 分配的独占新测试库是 `hairbee_a_test`（并为各 Agent 分别指定 Redis DB）。
    冻结文档是后写入且明确声明"一经写入即冻结、任何 Agent 不得单方面更改"，且并行期间共用
    `hairbee_round2_test` 会与其他 Agent 冲突，故以 `hairbee_a_test` 为准，
    `TEST_DATABASE_URL` 仍可通过环境变量覆盖。判断依据记录于此，供主控核对。

---

## 5. 主控合并待办（MUST）

1. **顾问路由挂载**：在 `app/main.py` 的 `create_app()` 返回 `app` 之前加入

   ```python
   from app.integration.advisor_router import register as register_advisor
   register_advisor(app)
   ```

   - 必须在 `TestClient` / uvicorn 启动前调用（FastAPI 0.168 惰性 include）；
   - `register` 幂等，重复调用安全；
   - 若最终采用 Agent B 的真实网关实现，则**不要**调用本文件的 `register`，二者只保留其一。

2. **无需其它挂载**：`/api/v1/home/overview` 与 `/api/v1/questionnaire` 已通过
   `app/api/v1/router.py`（本轮 A 专属文件）进入 foundation 的 `api_router`，主控合并该文件即生效。

3. **文档登记**：`docs/api/06-round2-api.md` 需在合并时登记到 `docs/UNIFIED_API.md` 或
   `docs/round2/INTERFACE_FREEZE.md` §4 追加表（共享文件由主控写，A 未触碰）。

4. **合并冲突提示**：若 Agent B 也新增了 `app/integration/advisor_router.py`，以 B 的文件为准
   （B 拥有该文件的正式实现权），A 的版本仅作为"B 未就绪时的契约占位"；此时 A 的
   `tests/round2/test_advisor.py` 需相应替换或由 F 调整。

5. **前端协同**：Web Agent E 将 `httpAdapter.ts` 的 `/home/overview`、`/questionnaire`、`/advisor/messages`
   指向真实端点后，需注意三点差异：
   - `latestReport.profile` 恒为 `null`（需前端空态处理）；
   - `checkin.milestones[].reward` 为 20/40/80（非 mock 的 20/30/100）；
   - `recommendations[].product.qualityScore` 恒为 0，不得据此排序。

---

## 6. 遗留与风险

| 项 | 状态 | 说明 |
|---|---|---|
| 完整报告（含 `profile`/逐项 issue） | 未实现 | 需第三阶段分析链路 + `integration_analysis_links` 读取真实报告详情；本轮 overview 只承诺投影摘要，字段已显式标 `isProjection/profile=null` |
| 顾问真实模型调用 | 未实现（按任务书由 B 负责） | 本构建为规则降级；`DEEPSEEK_API_KEY` 存在也不会调用，`meta.model_note` 已如实说明 |
| 顾问多进程历史共享 | 降级 | Redis 不可用时退回进程内字典，多 worker 不共享（注释与文档已标注） |
| `home/overview` 未做请求级缓存 | 保持 | 每次实时查询 `uc_*` + 推荐引擎（`RECO_CACHE_ENABLED` 默认可缓存推荐侧）；如后续压测需要，可在网关层加短 TTL 缓存 |
| 推荐引擎首次调用延迟 | 已知 | 需加载已发布版本与向量索引；测试环境验证可用，生产需预热（与第四阶段一致，非本轮引入） |
| `tests/round2` 与 foundation 不能合并跑 | 固有 | 同名 `conftest.py`，项目既定分开执行；主控 CI 需两条命令 |
| 问卷前后端双份数据 | 固有 | 后端副本需与 `apps/web/src/data/questionnaire.ts` 同步维护；已在文档标注"改题需同时改前后端" |
| `app/api/v1/router.py` 潜在冲突 | 低 | 冻结文档已声明该文件本轮归 A 独占；若其他 Agent 误改需主控协调 |

---

## 7. 复验命令汇总

```bash
# 1) foundation 回归（期望 23 passed）
cd D:/hairbee-wt/A/services/api
TEST_DATABASE_URL="postgresql+asyncpg://hairbee:hairbee_dev@127.0.0.1:55432/hairbee_a_foundation_test" \
TEST_REDIS_URL="redis://127.0.0.1:56379/3" \
D:/workbuddy-hairbee/services/api/.venv/Scripts/python.exe -m pytest tests/foundation -q

# 2) 本轮新套件（期望 17 passed）
TEST_DATABASE_URL="postgresql+asyncpg://hairbee:hairbee_dev@127.0.0.1:55432/hairbee_a_test" \
TEST_REDIS_URL="redis://127.0.0.1:56379/3" \
D:/workbuddy-hairbee/services/api/.venv/Scripts/python.exe -m pytest tests/round2 -q
```
