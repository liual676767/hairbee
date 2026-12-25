# Round 2 测试执行记录（Agent F）

- 执行环境：`D:\hairbee-wt\F`（分支 `feature/F-qg`，基线 `25cf367`）
- 执行目录：`D:\hairbee-wt\F\services\api`
- 解释器：`D:/workbuddy-hairbee/services/api/.venv/Scripts/python.exe`（Python 3.13.15）
- PG：`127.0.0.1:55432`（hairbee / hairbee_dev，PostgreSQL 16.2）
- Redis：`127.0.0.1:56379`
- 执行日期：2026-12-25
- 纪律：**分套件运行**（`tests/foundation` 与其它套件的 `conftest.py` 同名，合并调用会 `ImportError`，见 INTERFACE_FREEZE §4.2）

---

## 汇总（本轮最终实测）

| # | 套件 | 基线 | 本轮实测 | 结论 |
|---|---|---|---|---|
| 1 | `tests/foundation` | 23 passed | **23 passed** | 无回退 |
| 2 | `tests/ai` | 57 passed | **57 passed** | 无回退 |
| 3 | `tests/recommendation` + `tests/test_user_center.py` | 148 passed | **148 passed** | 无回退 |
| 4 | `tests/phase8_e2e` | 10 passed | **10 passed** | pytest 层无回退；**内部记录器 6/231 检查点未通过**（见 §4） |
| 5 | `tests/round2`（本 Agent 新增） | — | **21 passed / 6 skipped / 0 failed** | 只 pass 或 skip，符合验收 |

合计既有回归：**23 + 57 + 148 + 10 = 238 passed，0 failed**。

---

## 1. tests/foundation

### 命令
```bash
cd D:/hairbee-wt/F/services/api
TEST_DATABASE_URL="postgresql+asyncpg://hairbee:hairbee_dev@127.0.0.1:55432/hairbee_f_foundation_test" \
TEST_REDIS_URL="redis://127.0.0.1:56379/6" \
D:/workbuddy-hairbee/services/api/.venv/Scripts/python.exe -m pytest tests/foundation -q
```

### 原始输出摘要
```
.......................                                                  [100%]
23 passed, 1 warning in 25.49s
```
- 唯一告警：`StarletteDeprecationWarning: Using httpx with starlette.testclient is deprecated`（第三方，非本项目代码）
- 与基线一致（23 passed），**无回退**

---

## 2. tests/ai

### 命令
```bash
TEST_DATABASE_URL="postgresql+psycopg://hairbee:hairbee_dev@127.0.0.1:55432/hairbee_f_test" \
TEST_REDIS_URL="redis://127.0.0.1:56379/6" \
D:/workbuddy-hairbee/services/api/.venv/Scripts/python.exe -m pytest tests/ai -q
```

### 原始输出摘要
```
.........................................................                [100%]
57 passed, 1 warning in 34.26s
```
- 与基线一致（57 passed），**无回退**
- 备注：`REMAINING_TASKS.md` #8 记录的第三阶段「顺序依赖/flaky」在本轮未复现（独立库 `hairbee_f_test` + 独占 Redis DB 6）

---

## 3. tests/recommendation + tests/test_user_center.py

### 命令
```bash
TEST_DATABASE_URL="postgresql+psycopg://hairbee:hairbee_dev@127.0.0.1:55432/hairbee_f_test" \
RECO_TEST_DATABASE_URL="postgresql+psycopg://hairbee:hairbee_dev@127.0.0.1:55432/hairbee_f_test" \
TEST_REDIS_URL="redis://127.0.0.1:56379/6" \
D:/workbuddy-hairbee/services/api/.venv/Scripts/python.exe -m pytest tests/recommendation tests/test_user_center.py -q
```

### 原始输出摘要
```
........................................................................ [ 48%]
........................................................................ [ 97%]
....                                                                     [100%]
148 passed, 1 warning in 14.51s
```
- 与基线一致（148 passed），**无回退**

---

## 4. tests/phase8_e2e

### 前置条件与一处真实环境阻塞（重要）

1. **`tests/phase8_e2e/harness.py` 从「仓库根目录 `.env`」读取数据库配置**：
   ```python
   # harness.py:42
   path = ROOT / ".env"          # ROOT = D:\hairbee-wt\F
   # harness.py:73-75
   DEV_SYNC_URL = _sync(ENV.get("HAIRBEE_DATABASE_URL") or ENV.get("DATABASE_URL") or "")
   if not DEV_SYNC_URL:
       raise SystemExit("未找到 .env 中的 DATABASE_URL / HAIRBEE_DATABASE_URL")
   ```
2. 本 worktree 只有 `services/api/.env`，**没有根目录 `.env`**（`D:\workbuddy-hairbee` 也没有）；直接运行首次输出为：
   ```
   未找到 .env 中的 DATABASE_URL / HAIRBEE_DATABASE_URL
   ```
   即 brief 所述「`services/api/.env` 已存在，phase8 需要 .env」并不足以让该套件启动。
3. 处置（**不修改任何被跟踪文件**）：在 `D:\hairbee-wt\F\.env` 新建本地文件（已被 `.gitignore:2 .env` 忽略，不入库、不含真实密钥），只填 harness 实际读取的 5 个键（`HAIRBEE_DATABASE_URL`、`DATABASE_URL`、`REDIS_URL`、`RECO_ADMIN_TOKEN`、管理员引导账号）；模型密钥、stub 地址均由 `harness.child_env()` 用测试桩覆盖。
   该环境缺口已登记为 `F_REPORT.md` 的 **P1-1**（影响所有并行 Agent 复跑 phase8）。

### 命令
```bash
cd D:/hairbee-wt/F/services/api
PHASE8_REDIS_URL="redis://127.0.0.1:56379/9" \
D:/workbuddy-hairbee/services/api/.venv/Scripts/python.exe -m pytest tests/phase8_e2e -q
```

### 原始输出（完整）
```
..........                                                               [100%][phase8] 报告已生成: D:\hairbee-wt\F\docs\phase8\e2e-report.md
[phase8] 未通过清单: D:\hairbee-wt\F\docs\phase8\e2e-failed-items.md (未通过 6 项)

10 passed in 44.70s
```

### pytest 层：10 passed（与基线一致）
### 但内部记录器：231 个检查点中 6 个未通过，3/10 条链路未全绿

| 链路 | 状态 | 检查点 | 未通过 |
|---|---|---|---|
| chain-01 新用户 | passed | 23 | 0 |
| chain-02 AI 分析 | passed | 27 | 0 |
| chain-03 推荐 | passed | 24 | 0 |
| **chain-04 AI 顾问** | **failed** | 20 | **3** |
| **chain-05 报告管理** | **failed** | 19 | **2** |
| chain-06 护理 | passed | 27 | 0 |
| chain-07 收藏 | passed | 15 | 0 |
| **chain-08 后台运营** | **failed** | 18 | **1** |
| chain-09 知识库 | passed | 24 | 0 |
| chain-10 隐私 | passed | 34 | 0 |
| **合计** | 7/10 通过 | **231** | **6** |

### 6 项未通过原文（摘自 `docs/phase8/e2e-failed-items.md`）

**链路四：AI 顾问（chain-04）— 3 项**
1. `顾问会话探测 /api/v1/advisor/chat` — 期望：接口应存在（返回业务响应）；实际：**HTTP 404（接口不存在）**
2. `顾问会话探测 /api/v1/advisor/consult` — 期望：接口应存在；实际：**HTTP 404（接口不存在）**
3. `顾问会话探测 /api/v1/consult` — 期望：接口应存在；实际：**HTTP 404（接口不存在）**

**链路五：报告管理（chain-05）— 2 项**
4. `报告支持单条删除（DELETE /user-center/reports/{id}）` — 期望：200/204 且指定报告被删除，其余报告保留；实际：**HTTP 405；个人中心路由未提供任何单条删除/更新报告的接口（只有列表、详情、对比、趋势与隐私中心按类别删除）**
5. `删除个人中心报告后，AI 分析原始报告（第三阶段 reports 表）是否已同步清除` — 期望：删除用户报告数据后，来源分析报告不应再保留；实际：**uc_reports: 2→0；第三阶段 reports 表仍有 2 行（删除前 2 行）；匿名接口 /api/v1/analyses/<id>/report 仍可读取 = False**

**链路八：后台运营（chain-08）— 1 项**
6. `后台新增商品成功：POST /api/v1/ops/products 返回 201 …` — 期望：`201; id/product_uid 非空(product_uid 以 ops- 开头); review_status=pending; dataset_version_id=当前版本`；实际：`status=201 code=None message= row_id=27ac5781-... uid=ops-d0bbbdef9afe review_status=pending version=1`（**业务结果正确，是断言读取字段路径与响应体形状不符**）

> **定性**：这 6 项**全部是已知设计缺口或断言形状问题，不是本轮回归**。第 1–3 项正是 Agent B 本轮要补的 advisor 端点；第 4 项为第五阶段路由未提供单条删除；第 5 项为「报告删除不级联派生报告」；第 6 项为测试断言与 ops 响应字段路径不一致。
> 按「不要修，只报告」纪律，**未对 `tests/phase8_e2e/**` 做任何改动**，原样记录并登记为 `F_REPORT.md` P2/P3 项。

### 说明：本轮 phase8 会向 `docs/phase8/` 写入证据文件
`docs/phase8/` 已被 `.gitignore:70 docs/phase8/` 忽略，不进入版本库（与主仓库一致，历史上该目录也不入库）。

---

## 5. tests/round2（本 Agent 新增契约守护套件）

### 命令（brief 指定的最简形式即可，无需外部环境变量）
```bash
cd D:/hairbee-wt/F/services/api
D:/workbuddy-hairbee/services/api/.venv/Scripts/python.exe -m pytest tests/round2 -q
```

### 原始输出（含 skip 原因）
```
...............s..sssss....                                              [100%]
21 passed, 6 skipped, 1 warning in 15.67s

=========================== short test summary info ===========================
SKIPPED [1] tests\round2\test_contracts.py:185: 已知行为：请求体校验先于鉴权（F_REPORT P3-2 备案）
SKIPPED [2] tests\round2\conftest.py:253: /api/v1/advisor/messages 尚未在本 worktree 合并（由 Agent B 交付），跳过契约断言
SKIPPED [1] tests\round2\conftest.py:253: /api/v1/home/overview 尚未在本 worktree 合并（由 Agent A 交付），跳过契约断言
SKIPPED [1] tests\round2\conftest.py:253: /api/v1/questionnaire 尚未在本 worktree 合并（由 Agent A 交付），跳过契约断言
SKIPPED [1] tests\round2\test_contracts.py:310: 知识库尚未导入/发布（独立测试库无 reco_kb 数据），来源标注契约待有数据后补验
```

### 自建隔离与 SKIP 机制
| 机制 | 实现 |
|---|---|
| 独立数据库 | `hairbee_f_round2_test`；`conftest.py` 内 `CREATE DATABASE`（不存在时）+ `CREATE EXTENSION IF NOT EXISTS vector`，再用项目自带幂等脚本 `scripts/integration_init_db.py` 建齐五阶段表。**不执行 `DROP DATABASE` / `TRUNCATE` 别的库**（符合冻结文档 §4.1） |
| 每用例清理 | `clean_state` 只 TRUNCATE 本库 `public` 下非 `alembic_version` 表 + 只删 `hairbee:rl:*` |
| 独立 Redis | `redis://127.0.0.1:56379/6`（Agent F 独占） |
| 临时目录 | `%TEMP%/hairbee_round2_data`（不写入仓库工作区，避免污染 `git status`） |
| SKIP 机制 | `app.routes` 递归展开（兼容 FastAPI 的 `_IncludedRouter` 包装）+ `app.openapi()` 兜底 → `require_route()`；端点缺失即 `pytest.skip` |
| 通过率稳定性 | 连续两次运行均 **21 passed / 6 skipped**；随后复跑 `tests/foundation` 仍 **23 passed**，证明本套件不干扰既有套件 |

### 用例清单（21 passed / 6 skipped）
| 用例 | 断言要点 | 结果 |
|---|---|---|
| `test_error_envelope_on_unknown_route` | 404 同时含 `code/message/request_id` 与 `error.code/message` | PASS |
| `test_error_envelope_on_unauthorized_write` | 401 + `error.code=AUTH_REQUIRED` | PASS |
| `test_error_envelope_on_validation_error` | 422 + `error.code=VALIDATION_ERROR` | PASS |
| `test_error_envelope_on_reco_unauthorized` | 第四阶段错误也走双形态信封 | PASS |
| `test_s1_analyses_require_bearer[4 params]` | `/analyses/{id}`、`/report`、`/ai/calls`、`/ai/stats` 无 Bearer → 401 | PASS ×4 |
| `test_s1_analyses_reject_bogus_bearer` | 伪造 Bearer → 401（不回落匿名） | PASS |
| `test_s1_ai_status_stays_public` | 白名单 `/ai/status` 仍 200 | PASS |
| `test_s1_analysis_idor_returns_404_for_other_user` | 本人 200 / 他人 404（不泄露存在性） | PASS |
| `test_s3_recommendations_require_login` | 无登录 → 401 | PASS |
| `test_s3_recommendations_reject_forged_user_key` | `user_key=someone-else` → 403 | PASS |
| `test_s3_recommendations_history_requires_login` | GET 历史 → 401 | PASS |
| `test_s3_feedback_requires_login` | 合法体无登录 → 401 | PASS |
| `test_s3_feedback_body_validation_precedes_auth` | 记录 422 先于鉴权（P3-2 备案） | SKIP |
| `test_auth_me_bridge_shape` | `{"user":{...}}`，无 `password*`、无明文 `phone` | PASS |
| `test_auth_me_requires_bearer` | 无 Bearer → 401 + 双形态 | PASS |
| `test_advisor_messages_contract` | advisor 结构 + `reply.text` 非空 | SKIP（未合并） |
| `test_advisor_empty_text_rejected` | 空文本 → 400 | SKIP（未合并） |
| `test_home_overview_contract` | 8 个 HomeOverview 字段 | SKIP（未合并） |
| `test_questionnaire_contract` | 8 题 + 每题 5 字段 | SKIP（未合并） |
| `test_knowledge_search_evidence_contract` | 检索结果带来源标注 | SKIP（库无数据） |
| `test_upload_rejects_non_image` | `evil.php`（声称 `image/jpeg`）→ 415/422 | PASS |
| `test_upload_rejects_path_traversal_filename` | `../../../../etc/passwd.jpg` → 落盘名不含路径 | PASS |
| `test_unconfigured_models_block_instead_of_fabricating` | 无密钥 → `blocked_config` + 无报告 | PASS |
| `test_report_projection_is_labeled_deterministic` | 报告接口标注 `deterministic-projection/v1` + `assumptions` | PASS |

---

## 6. 环境侧发现（供主控与各 Agent 参考）

| 编号 | 发现 | 影响 | 处置 |
|---|---|---|---|
| E-1 | `tests/phase8_e2e/harness.py` 读**仓库根** `.env`，worktree 只有 `services/api/.env` | 任何 Agent 直接跑 phase8 都会 `SystemExit` | F 在本地根目录建 `.env`（gitignored）；建议主控在 `docs/round2/INTERFACE_FREEZE.md` §4.2 补一句「需在 worktree 根目录放置 `.env`」 |
| E-2 | 当前安装的 FastAPI 把 `include_router` 结果包装成 `_IncludedRouter`（`app.routes` 中 `path` 为空） | 任何用 `[r.path for r in app.routes]` 做路由探测的代码都会得到空集合（本次踩坑） | F 已改为递归展开 + `openapi()` 兜底；提醒后续 Agent 勿用扁平遍历 |
| E-3 | `tests/round2` 若无 `__init__.py`，`from .conftest import ...` 会 `ImportError: attempted relative import with no known parent package` | 已加 `services/api/tests/round2/__init__.py` | 已在首个 commit 内解决 |
| E-4 | `RECO_TEST_DATABASE_URL` 与 `TEST_DATABASE_URL` 必须都指向同一库，否则 recos 会在公共库创建 `reco_test_xxx` schema | 库污染 | 已按 brief 命令双变量同时设置，实测 148 passed |
