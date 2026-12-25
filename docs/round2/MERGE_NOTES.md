# Round 2 合并笔记（Agent A 后端补口）

- 工作目录：`D:\hairbee-wt\integration`（分支 `integration/round2`）
- 合并对象：`feature/A-backend-gaps`（`MERGE_HEAD` = `94a0914`）
- 合并前置：`0f1e62f`（Agent B AI 顾问，已合入）、`88be68b`（Agent D 知识库统一，已合入）
- 验收命令（一次调用，`D:\hairbee-wt\integration\services\api` 下）：

```bash
TEST_DATABASE_URL="postgresql+asyncpg://hairbee:hairbee_dev@127.0.0.1:55432/hairbee_int_round2_test" \
RECO_TEST_DATABASE_URL="postgresql+psycopg://hairbee:hairbee_dev@127.0.0.1:55432/hairbee_int_round2_test" \
TEST_REDIS_URL="redis://127.0.0.1:56379/2" \
D:/workbuddy-hairbee/services/api/.venv/Scripts/python.exe -m pytest tests/round2 -q
```

结果：**48 passed**（D 的 8 + B 的 35 + A 的 5），0 failed，0 error。

---

## 1. 三处冲突的裁决与理由

### 1.1 `services/api/app/integration/advisor_router.py` → 取 B 版（466 行）

主控裁决照执行：**采用 Agent B 的真实 LLM + 规则降级实现**，丢弃 Agent A 的纯规则占位实现（648 行）。

- A 版本文件头自述「B 未交付前的占位实现」，回复全部由关键词规则生成，只有 `engine="rule_engine"`；
- B 版本是超集：真实 `AIGateway` 优先、结构化校验、白名单收敛、失败降级规则，且保留 `register(app)`；
- A 自己也在 `docs/api/06-round2-api.md` §4 末尾写明「若主控采用 Agent B 的 advisor 实现，则不要调用本文件的 register」；
- A 的测试断言「登录用户问推荐必须返回 `DEMO-P-*` 商品 ID」与 B 的诚实性设计（未传 `available_products`
  白名单就不点名商品、不自造商品 ID）直接冲突，**以 B 为准**。

### 1.2 `services/api/tests/round2/test_advisor.py` → 取 B 版（35 用例，619 行）

A 的 12 个 advisor 用例（176 行）整体丢弃。理由同上：它们锁定的行为是 A 占位实现的规则版语义
（`engine=rule_engine`、无条件点名真实商品库 ID），与 B 的实现契约互斥。B 的 35 个用例已覆盖
契约的 13 个方面（默认建议、双信封 400、限流 429、真实 LLM 桩链路、修复重试、5xx 降级、未配置降级、
历史 20 条上限、匿名 TTL、合法/非法 Bearer、规则意图分类、SPA catch-all 挂载顺序、每日配额护栏）。

### 1.3 `services/api/tests/round2/conftest.py` → 手工合并（A 组 + D 组全保留）

见下一节。A 的 `test_web_overview.py`（5 用例）保留，它是 A 的核心交付。

**重要事实（与任务书描述的冲突列表略有出入）**：实际进行中的 merge 里，`test_advisor.py` 与
`conftest.py` 在 `git status` 中已不是 unmerged 状态（索引里只有 A 新增的
`test_web_overview.py`，`test_advisor.py` 仍是 B 版）。真正需要 `git checkout` 解决的只有
`advisor_router.py` 一处 add/add 冲突。`conftest.py` 工作区当时是 D 的 141 行版本，我按裁决
手工重写为 263 行的合并版。

**另一处与任务书描述相反的地方**：这次 merge 的方向是 `integration/round2` ← `feature/A-backend-gaps`，
所以 `--ours`（stage 2）是 **B/HEAD 侧**、`--theirs`（stage 3）是 **A 侧**。
任务书写的 `git checkout --theirs` 若照字面执行会取到 A 的占位实现（我实测确认了这一反转：
stage 2 = `bf4c575` = B 的 466 行，stage 3 = `bc5d29e` = A 的 648 行）。
**因此按裁决的实质（取 B）执行 `git checkout --ours`**，这才是「取 B 的版本」。这一条已在
`git ls-files -u` 与 `git show :2:` / `:3:` 上验证。

---

## 2. conftest 合并方案

文件：`services/api/tests/round2/conftest.py`（263 行）

### 2.1 保留的 fixture

| 组 | fixture | 作用 |
|---|---|---|
| A | `prepared_database`（session 级 autouse） | 建库 → `DROP SCHEMA public CASCADE` 重建 → `CREATE EXTENSION vector` → Alembic `upgrade head` → 导入并发布演示商品集 `round2-a-products-v1` |
| A | `reset_redis`（autouse） | 每个用例前清理 `hairbee:rl:*` / `hairbee:advisor:*` |
| A | `app`（session） | `create_app(modules=(foundation, recommendation, user_center))` + `register_advisor(app)` |
| A | `client`（session） | `TestClient(app)` |
| A | `register_user` | 随机账号注册，返回 `(user, token)` |
| A | `auth_header`（**模块级函数**） | `{"Authorization": "Bearer ..."}`，供 `from conftest import auth_header` |
| D | `db_url` | 校验库名 `_test` 结尾后返回 `RECO_TEST_DATABASE_URL` |
| D | `kb_engine` | 本会话专属 schema `kb_round2_xxxxxxxx` 的 Engine（`search_path=<schema>,public`） |
| D | `reco_migrated` | 专属 schema 内应用 reco_* SQL 迁移 |
| D | `knowledge_chunks_ready` | 专属 schema 内建 `knowledge_chunks`（含 vector 列） |
| D | `kb_session_factory` | 每用例清空本 schema 的 reco/知识表 |
| D | `ai_settings` | 第三阶段 Settings（不读 `.env`、无模型密钥） |
| D | `knowledge_base` | 真实 `KnowledgeBase`（真实 PG/pgvector + 无密钥 Gateway） |

### 2.2 顺序保证

`kb_engine` 显式声明 `prepared_database` 依赖：

```python
@pytest.fixture(scope="session")
def kb_engine(db_url, prepared_database):
```

原因（任务书已提示、实测确认必要）：D 的 `knowledge_chunks_ready` 会在自己的 schema 里建
带 `vector` 列的表。若 D 先执行、A 后执行 `DROP SCHEMA public CASCADE`，`vector` 扩展
（安装在 `public`）会被一起删掉，D 的列随即失效。加上依赖后 A 的重建/迁移/发布必然先完成，
D 才建 schema。实测：全量跑、单文件跑、以及 `test_kb_unified.py` 先于 `test_web_overview.py`
跑的三种顺序都是绿的。

### 2.3 驱动差异的处理（这是实际踩到的最关键一处）

三个消费方对 URL 的期望不同：

| 消费方 | 期望 |
|---|---|
| 统一入口 `app.core.database`（foundation/UC 异步） | `postgresql+asyncpg://` |
| `app.db.Database` / `RecoDatabase` / `auth_bridge` / A 的 psycopg 直连 | `postgresql+psycopg://` |
| **Agent B 的 `test_advisor.py`** | 模块导入时读 `os.environ["TEST_DATABASE_URL"]`，随后用**同步** `create_engine` 直连 |

任务书建议的「`TEST_DATABASE_URL` 默认 asyncpg（A 用）」只在 conftest 内部成立，**对外
（`os.environ`）必须给 psycopg 形式**：`test_advisor.py` 第 36 行在导入期就固化该值，且 pytest
会给每个测试模块单独 import，conftest 的导入早于它，所以 conftest 里改环境变量是能生效的。
实测若不改写，`_clean_state` / `_ai_calls` 等同步引擎会抛
`MissingGreenlet: greenlet_spawn has not been called`（我单独验证过：对 asyncpg URL
调同步 `create_engine(...).connect()` 必然报这个错）。

落地做法：

```python
ASYNC_TEST_DATABASE_URL = os.environ.get("TEST_DATABASE_URL", "postgresql+asyncpg://.../hairbee_int_round2_test")
SYNC_TEST_DATABASE_URL = to_sync_url(ASYNC_TEST_DATABASE_URL)
os.environ["DATABASE_URL"] = ASYNC_TEST_DATABASE_URL          # 统一入口用这个
os.environ["TEST_DATABASE_URL"] = SYNC_TEST_DATABASE_URL     # B 与同步引擎用这个
TEST_DB_URL = os.environ.get("RECO_TEST_DATABASE_URL", SYNC_TEST_DATABASE_URL)  # D 组
```

- A 组自己的建库/迁移/导入走 `ASYNC_TEST_DATABASE_URL`（Alembic 的 `env.py` 用
  `async_engine_from_config`，需要 asyncpg；`_sync_dsn()` 负责转 psycopg 给 psycopg/py 直连）。
- 若未设 `RECO_TEST_DATABASE_URL`，D 组自动复用 `SYNC_TEST_DATABASE_URL`（等效于
  「把 asyncpg 前缀改写成 psycopg」），实测这种单变量场景也是 48 passed。

### 2.4 保留的 A 组环境变量

`APP_ENV=test`、`DEMO_MODE=true`、`SECRET_KEY=test-secret-key-for-pytest-only-...`、
`AUTO_BOOTSTRAP_ADMIN`/`ADMIN_BOOTSTRAP_*`（`HairBee@Admin2026`）、`DEMO_USER_*`
（`HairBee@Demo2026`）、限流阈值等全部按 A 原样保留——都是测试固定值，不是生产密钥。

---

## 3. 实测踩到的坑与解决办法

### 坑 1：`tests/round2/__init__.py` 让 `from conftest import auth_header` 失败

实测输出（未删 `__init__.py` 时的 `--collect-only`）：

```
_____________ ERROR collecting tests/round2/test_web_overview.py ______________
tests\round2\test_web_overview.py:17: in <module>
    from conftest import auth_header
E   ModuleNotFoundError: No module named 'conftest'
43 tests collected, 1 error in 1.95s
```

机理：有 `__init__.py` 时 pytest 的 `prepend` 导入模式把 basedir 上推到 `tests/`，模块以
`tests.round2.test_web_overview` 导入，`sys.path` 里落地的是 `tests/` 而不是 `tests/round2/`，
`import conftest` 自然找不到。

解决：**删除 `services/api/tests/round2/__init__.py`**（任务书已授权；B 的测试不需要它，
D 的 `test_kb_unified.py` 用的是 `from tests.round2.kb_seed import ...`，其可用性依赖
`tests/__init__.py` + `SERVICE_DIR` 在 `sys.path`，与 `round2/__init__.py` 无关）。
删除后 `tests/__init__.py` 仍在，`tests.round2.kb_seed` 依然可导入（实测 8 个 D 用例全绿），
48 个用例一次性收集成功。

### 坑 2：merge 方向与 `--ours` / `--theirs` 语义反转

见 §1.3：本次 merge 里 `--ours` = B、`--theirs` = A。按字面 `--theirs` 会取到要丢弃的 A 版。
必须先用 `git ls-files -u` / `git show :2:` / `git show :3:` 确认，再按裁决实质取 B。

### 坑 3：`TEST_DATABASE_URL` 单一变量无法同时满足异步与同步消费方

见 §2.3。若只在 fixture 内部分叉、不修正 `os.environ`，B 的同步直连会 `MissingGreenlet`。

### 坑 4：A 的 `DROP SCHEMA public CASCADE` 与 D 的 vector 列

见 §2.2。纯靠「D 用独立 schema 所以互不影响」不够——`vector` 扩展装在 `public`，
`DROP SCHEMA public CASCADE` 会连扩展一起删。必须让 `kb_engine` 依赖 `prepared_database`。

### 坑 5：`test/kb_seed.py` 与 `__init__.py` 的耦合

`test_kb_unified.py` 用 `from tests.round2.kb_seed import ...`（包路径），而
`test_web_overview.py` 用 `from conftest import auth_header`（目录路径）。删 `round2/__init__.py`
后两者并存的原因：`tests/__init__.py` 把 `tests` 变成包（`tests.round2` 以命名空间包形式可导入），
同时 pytest `prepend` 模式把 `tests/round2/` 放进 `sys.path` 让裸 `conftest` 可导入。实测两者都成立。

---

## 4. 真实测试输出

命令（`D:\hairbee-wt\integration\services\api` 下，一次调用）：

```
$ TEST_DATABASE_URL="postgresql+asyncpg://hairbee:hairbee_dev@127.0.0.1:55432/hairbee_int_round2_test" \
  RECO_TEST_DATABASE_URL="postgresql+psycopg://hairbee:hairbee_dev@127.0.0.1:55432/hairbee_int_round2_test" \
  TEST_REDIS_URL="redis://127.0.0.1:56379/2" \
  D:/workbuddy-hairbee/services/api/.venv/Scripts/python.exe -m pytest tests/round2 -q

................................................                         [100%]
=============================== warnings summary ===============================
..\..\..\..\workbuddy-hairbee\services\api\.venv\Lib\site-packages\fastapi\testclient.py:1
  ...\fastapi\testclient.py:1: StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
    from starlette.testclient import TestClient as TestClient  # noqa

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
48 passed, 1 warning in 13.31s
```

重复跑两次都是 `48 passed`（13.31s / 15.25s / 16.20s），无残留 schema（`SELECT nspname FROM
pg_namespace WHERE nspname LIKE 'kb_round2_%'` 返回空）。

### 分文件与乱序验证

| 命令 | 结果 |
|---|---|
| `pytest tests/round2/test_web_overview.py -q` | 5 passed |
| `pytest tests/round2/test_kb_unified.py -q` | 8 passed |
| `pytest tests/round2/test_advisor.py -q` | 35 passed |
| `pytest tests/round2/test_kb_unified.py tests/round2/test_web_overview.py -q`（D 先 A 后） | 13 passed |
| `pytest tests/round2/test_advisor.py tests/round2/test_kb_unified.py -q`（B 先 D 后） | 43 passed |
| 仅 `TEST_DATABASE_URL`（不设 `RECO_TEST_DATABASE_URL`）跑全目录 | 48 passed |

### 用例分布（48 = 8 + 35 + 5）

- Agent D `test_kb_unified.py`：8
- Agent B `test_advisor.py`：35
- Agent A `test_web_overview.py`：5

无 skip、无 xfail、无删除。

---

## 5. 本次改动的文件

| 文件 | 动作 |
|---|---|
| `services/api/app/integration/advisor_router.py` | 冲突解决：取 B 版（466 行，stage 2） |
| `services/api/tests/round2/conftest.py` | 手工合并 A 组 + D 组 fixture（263 行） |
| `services/api/tests/round2/__init__.py` | **删除**（B 加的包标记，破坏 `from conftest import auth_header`） |
| `services/api/tests/round2/test_advisor.py` | 保持 B 版（619 行 / 35 用例）；A 的 12 用例丢弃 |
| `services/api/tests/round2/test_web_overview.py` | 保留 A 的交付（5 用例） |
| `docs/round2/MERGE_NOTES.md` | 本文件 |

未改动：`app/**` 生产代码（仅裁决过的 `advisor_router.py`）、`tests/round2/kb_seed.py`、
`tests/round2/test_kb_unified.py`、`app/api/v1/{web_overview,questionnaire_data}.py`
（A 的新增文件原样合入）、`tests/phase8_e2e`（未运行）。

---

## 6. 遗留问题

1. **`docs/api/06-round2-api.md` 的 §4 已与代码不符（未改动，留待主控决定）**。
   该文档是 A 随分支带来的，`§4 /api/v1/advisor/messages（规则降级版）` 整节记录的是 A 占位实现的
   真实抓取样例：`engine: "rule_engine"`、`meta.model_ready`、`productIds: ["DEMO-P-024", ...]`、
   错误码 `40000 / EMPTY_MESSAGE`。而合并后实际生效的是 B 的实现：无 `available_products` 白名单时
   `productIds` 为空、错误码为 `42200 / VALIDATION_ERROR`、响应结构是 `{reply: ChatMessage}`。
   §4 的样例、§1 端点表里「返回规则引擎回复」的描述、以及文件头「实现文件」清单都需要改写。
   本次任务范围是「测试目录合并 + 裁决」，且该文档已被 A 的提交带入，我没有擅自改动文档正文；
   建议由主控指派 B 或文档负责人按 B 的实现重抓一遍 §4。同时 `docs/round2/A_REPORT.md` 里
   关于「12 个 advisor 用例」和占位实现的章节也已成为历史记录（作为交付报告保留是合理的，
   但不应再被当作现行契约）。
2. **A 的 `docs/round2/A_REPORT.md` 第 183 行起的「顾问路由挂载」建议**（在 `app/main.py` 的
   `create_app()` 返回前 `register_advisor(app)`）尚未落地到生产入口。目前只有
   `tests/round2/conftest.py` 的 `app` fixture 里调用 `register`，以及 B 的测试内部调用。
   也就是说**生产统一入口 `/api/v1/advisor/messages` 实际仍未挂载**（`app/main.py` 未改，
   任务要求「不要动 app/**」）。若主控要让顾问端点在真实服务可用，需要在 `app/main.py` 里
   加一行 `register(app)`——这是本次任务明确禁止的范围，故留作遗留项。
3. **`tests/round2_a/` 是空目录**（`ls` 为空，git 不跟踪）。我没有删除它；若它原本是降级方案
   预留的隔离目录，可以忽略或清理。
4. **`test_kb_unified.py` 依赖 `tests/__init__.py` + 包路径 `tests.round2.kb_seed`**，
   而 `test_web_overview.py` 依赖裸 `conftest` 导入。两者能共存的前提是「`tests/` 是包、
   `tests/round2/` 不是包」。若后续有人再往 `tests/round2/` 加 `__init__.py`，
   `from conftest import auth_header` 会立刻再次 ImportError——建议在 `tests/round2/`
   留一个 `.gitignore` 或在团队约定里写明「禁止添加 `__init__.py`」。本条未实施，仅记录。

---

# 追加：Agent F（质量审计 / 契约守护）合并

- 合并对象：`feature/F-qg`（`MERGE_HEAD` = `167502c`）
- 合并前置：HEAD = `b121a2b`（D、B、A、C、G 均已合入）
- 合并方式：`git merge --no-commit --no-ff feature/F-qg` + 目录隔离 + 单个合并提交
- **合并提交：`1c0e7af`**（`git log -1 --format='%H %P'` = `1c0e7af…`，parents = `b121a2b…` + `167502c…`，
  即 `--no-ff` 的真合并提交）
- 提交 message 实际落盘为 `feat(integration): 统一入口挂载 AI 顾问端点`（与任务书要求的
  `merge: Agent F 质量审计（…）` 不一致）。原因是该提交由外部主控侧并发创建（见 F.2.1），非本人创建。
  提交树内容与本节描述的目录隔离方案**逐字节一致**（已用 `git show 1c0e7af:<path>` 与工作区逐一比对），仅 message 不同。

## F.1 核心冲突：两种 conftest 导入方式互斥

| 消费方 | 导入方式 | 对目录的要求 |
|---|---|---|
| `tests/round2/test_web_overview.py`（A） | `from conftest import auth_header`（绝对） | `tests/round2/` **不能**是 package |
| `tests/round2/test_contracts.py`（F） | `from .conftest import auth_header` 等（相对） | `tests/round2/` **必须**是 package（有 `__init__.py`） |

F 分支自带 `tests/round2/__init__.py`，与 A 的绝对导入直接互斥。**已实测**（与 §3 坑 1 同因）：
保留 `__init__.py` 时 `test_web_overview.py` 在收集期即
`ModuleNotFoundError: No module named 'conftest'`，结果是 `43 collected + 1 error`，48 个用例根本跑不起来。

**裁决：不折中任何一种导入方式，而是按目录把两套夹具物理隔离。**

```
services/api/tests/round2/            ← A+D+B（无 __init__.py，48 用例，conftest 保持 b121a2b 版本）
services/api/tests/round2_contract/   ← F（有 __init__.py，27 用例，自带 conftest）
```

理由与代价：

1. 两个目录各自有独立 conftest，pytest 的 `prepend` 导入模式对每个目录分别生效，两种导入方式
   在各自目录内都成立，**无需修改任何测试代码的 import 行**（也无需改 F 的断言语义）。
2. 该方案与仓库既有约定一致：`tests/foundation`、`tests/ai`、`tests/recommendation`、
   `tests/phase8_e2e` 本来就是「一目录一 conftest、各自独立库、分目录运行」。F 的契约测试
   使用**独立数据库**（`ROUND2_DATABASE_URL` / 默认 `hairbee_f_round2_test`）和独立 app 构建方式
   （`HAIRBEE_MODULES=all`），本来就不适合与 A 的 session 级 `prepared_database` 共库。
3. 代价：两套必须在**两次 pytest 调用**中运行（见 F.4 与遗留项）。

## F.2 执行过程（与任务书的差异，均为实测结论）

1. `git merge --no-commit --no-ff feature/F-qg` → 唯一冲突 `services/api/tests/round2/conftest.py`（add/add）。
2. `git checkout --theirs services/api/tests/round2/conftest.py` 取 F 版（本次 merge 方向下
   `--theirs` 确实 = F 侧，与 §1.3 的 A 那次方向相反，已按 `git status` 的 `AA` 确认）。
3. 用 Write 工具在 `services/api/tests/round2_contract/` 下新建 `__init__.py`、`conftest.py`、
   `test_contracts.py`（内容取 F 版原文）；用 `rm -f` 删除 `round2/__init__.py` 与
   `round2/test_contracts.py`（Bash 写文件被 Mimosa 钩子拦截，故走 Write/rm 组合，未使用 `cp`/`git mv`）。
4. `git checkout HEAD -- services/api/tests/round2/conftest.py` 恢复 A+D+B 合并版（15663 字节，与 `b121a2b` 一致）。
5. `git add -A services/api/tests/` 后确认索引里 `round2/` 只剩原 5 个文件、`round2_contract/` 新增 3 个文件。

**F 源码的唯一改动（5 行，防御性）**：`round2_contract/conftest.py` 新增 `_assert_safe_test_db()`，
在 `_ensure_database()` 与 `clean_state` 的 `TRUNCATE` 之前校验库名必须以 `_test` 结尾。
原因：F 原 conftest 没有该校验（任务书误记为有），而 `clean_state` 会 `TRUNCATE` 全库表；
一旦有人把 `ROUND2_DATABASE_URL` 指到开发库就会清空数据。该校验与 `tests/round2/conftest.py`、
`tests/ai/conftest.py` 的既有约定一致，不改变任何断言语义。除此之外 F 的夹具与用例逻辑逐字未改
（仅 `__init__.py` 与 `test_contracts.py` 的模块 docstring 追加了「为何迁到 round2_contract/」的归档说明）。

### F.2.1 并发写入（必须记录）

在本人完成第 1~5 步、`git add -A services/api/tests/` 之后、执行 `git commit` 之前，
集成分支被外部（主控侧）以**同一个 merge 状态**提交为 `1c0e7af`（时间 15:23:17），
导致 `MERGE_HEAD` 消失、索引清空，本地只剩 MERGE_NOTES 的未提交修改。

核实结论（逐项已用 git 命令验证）：

- `1c0e7af` 的 parents = `b121a2b` + `167502c`，是真合并提交；
- 其树中 `tests/round2/` 只有 A+D+B 的 5 个文件（无 `__init__.py`、无 `test_contracts.py`），
  `tests/round2_contract/` 有 F 的 3 个文件（438 / 13103 / 21224 字节，与工作区完全一致）；
- `round2/conftest.py` 在 `1c0e7af` 与 `b121a2b` 之间 **零差异**（已恢复为 A+D+B 合并版）；
- `_assert_safe_test_db` 与迁移说明 docstring 均在提交树内。
- 额外内容：该提交**另外修改了 `services/api/app/main.py`（+8 行）**，在 SPA catch-all 之前
  `register_advisor(app)`，即落地了 §6 遗留项 2（生产入口挂载顾问路由）。这部分**不是本人所做**，
  也不属于任务书「不要改 app/**」的范围，但它是外部主控侧的裁决，本人未回退。

因此本人**没有**再创建第二个提交；仅在当前工作区更新本 MERGE_NOTES 并单独提交文档。
若主控要求提交 message 严格为指定文本，可对 `1c0e7af` 做 `git commit --amend`（不改树），
但该分支可能已被他人引用，建议由主控决定，本人不擅自改写历史。

## F.3 实测结果（真实输出）

> 以下为**最终 HEAD 上的实测**，两次独立调用，与验收标准的两条命令一一对应。
> 最终 HEAD 在本节写作时已推进到 E 合并之后的 `1836311`（`1c0e7af` → `6bb6936` 文档 → `4a2ff4a` E 合并 → `1836311` 本节）。
> 已核对 `git diff 1c0e7af 4a2ff4a -- services/api/tests/ services/api/app/` 为**空**（E 只改 `apps/web/**` 与文档），
> 故测试结论对后续 HEAD 同样成立；最后又在 `1836311` 上复跑一遍，数字与下表一致（48 passed / 25 passed + 2 skipped）。

### A+D+B（`tests/round2`，无 `__init__.py`）

```
$ TEST_DATABASE_URL="postgresql+asyncpg://hairbee:hairbee_dev@127.0.0.1:55432/hairbee_int_round2_test" \
  RECO_TEST_DATABASE_URL="postgresql+psycopg://hairbee:hairbee_dev@127.0.0.1:55432/hairbee_int_round2_test" \
  TEST_REDIS_URL="redis://127.0.0.1:56379/2" \
  D:/workbuddy-hairbee/services/api/.venv/Scripts/python.exe -m pytest tests/round2 -q

................................................                         [100%]
48 passed, 1 warning in 15.75s
```

迁移前后、`1c0e7af` 前后、E 合并前后均重复跑过，恒为 `48 passed`（13~17s），**A/D/B 零回归**。

### F（`tests/round2_contract`，有 `__init__.py`）

```
$ TEST_DATABASE_URL="postgresql+asyncpg://hairbee:hairbee_dev@127.0.0.1:55432/hairbee_int_round2_contract_test" \
  TEST_REDIS_URL="redis://127.0.0.1:56379/2" \
  D:/workbuddy-hairbee/services/api/.venv/Scripts/python.exe -m pytest tests/round2_contract -q

...............s......s....                                              [100%]
25 passed, 2 skipped, 1 warning in 26.05s
```

**演进链（总用例数恒为 27，无删除、无新增 skip）**：

| 阶段 | 结果 | 说明 |
|---|---|---|
| F 分支基线（worktree F，A/B/D 未合并） | 21 passed + 6 skipped | F 自己的记录 |
| 隔离到 `round2_contract/` 后（HEAD=`b121a2b`） | 23 passed + 4 skipped | A 的 `home/overview`、`questionnaire` 转 pass；advisor 2 项仍 skip（`app/main.py` 未挂载） |
| 最终 HEAD=`1c0e7af`（`app/main.py` 已挂载 advisor） | **25 passed + 2 skipped** | advisor 2 项转 pass（已 `-k advisor` 单独复验：均 PASSED） |

剩余 2 个 skip 的原文原因（`-rs`）：

```
SKIPPED [1] tests\round2_contract\test_contracts.py:192: 已知行为：请求体校验先于鉴权（F_REPORT P3-2 备案）
SKIPPED [1] tests\round2_contract\test_contracts.py:317: 知识库尚未导入/发布（独立测试库无 reco_kb 数据），来源标注契约待有数据后补验
```

逐条说明（均已核查，不是测试缺陷、也不是本次合并引入）：

1. **feedback P3-2**：F 自带的「记录性断言」。当前实现确实 422 先于 401（F_REPORT 已备案为 P3-2），
   用例按设计 skip 并保留证据，不视为安全缺陷。
2. **knowledge_search**：F 用独立库，reco_kb 未导入 → `RECO_ENGINE_NOT_READY` → 按 F 设计 skip。
   这是「无数据」而非「契约破损」；在已发布知识库的库上跑会转为真实断言。

### Redis 与库名

- F 的 conftest 默认 Redis 是 `/6`，集成环境用 `/2`：**用 `TEST_REDIS_URL` 环境变量覆盖，未改 F 源码**（其读取顺序就是 env 优先，`os.environ.get("TEST_REDIS_URL", ".../6")`）。
- 库不需要预先创建：F 的 `_ensure_database()` 会连 `postgres` 库 `CREATE DATABASE`（幂等）+ `CREATE EXTENSION vector`，
  再用 `scripts/integration_init_db.py` 建表。实测首次运行自动创建 `hairbee_int_round2_contract_test` 成功。
- `_assert_safe_test_db` 已生效：库名不带 `_test` 后缀会直接 `RuntimeError` 拒绝运行（含 `TRUNCATE` 之前）。
- 未执行 `DROP DATABASE`（F 设计如此，只清表），与冻结文档「禁止 DROP DATABASE」一致。

## F.4 本次改动的文件

| 文件 | 动作 |
|---|---|
| `services/api/tests/round2_contract/__init__.py` | 新增（F 的包标记，从 `round2/` 迁入） |
| `services/api/tests/round2_contract/conftest.py` | 新增（F 版 + 5 行 `_assert_safe_test_db` 防御） |
| `services/api/tests/round2_contract/test_contracts.py` | 新增（F 版，逐字迁入，仅 docstring 归档说明） |
| `services/api/tests/round2/__init__.py` | 删除（F 带入的包标记，会破坏 A 的 `from conftest import auth_header`） |
| `services/api/tests/round2/test_contracts.py` | 删除（迁至 `round2_contract/`） |
| `services/api/tests/round2/conftest.py` | 恢复为 HEAD（`b121a2b`）的 A+D+B 合并版 |
| `docs/round2/{F_REPORT,PROGRESS}.md`、`docs/verification/round2/{security-review,test-runs}.md` | 原样合入（F 的交付文档） |
| `services/api/app/main.py` | **+8 行，非本人改动**（外部主控侧在 `1c0e7af` 中挂载 advisor 路由，见 F.2.1） |
| `docs/round2/MERGE_NOTES.md` | 本节追加 |

未改动（本人）：`app/**` 生产代码、`tests/round2/` 的 `kb_seed.py` / `test_advisor.py` /
`test_kb_unified.py` / `test_web_overview.py`。`app/main.py` 的 8 行挂在外部提交里，本人未回退也未追加。

## F.5 遗留问题

1. **两套必须分两次 pytest 调用运行（重要，且是仓库既有约定）**。
   `pytest tests/round2 tests/round2_contract` 在同一次调用里稳定失败 2 项：
   `test_advisor.py::test_valid_bearer_uses_real_foundation_token_and_users_table`
   （`assert -2 > 86000`）与
   `test_web_overview.py::test_overview_reflects_checkin_report_and_recommendations`
   （`商品数据库尚未发布任何版本，无法生成推荐`）。
   根因不是测试内容，而是**每个目录的 conftest 都在导入期写 `os.environ["DATABASE_URL"]`**，
   后导入者覆盖先导入者，而 `app.main` 只在首次导入时读环境 —— 同一个 Python 进程只能有一套库；
   `round2/conftest.py` 还会在会话开始时 `DROP SCHEMA public CASCADE` 重建并重新发布商品集，
   把 `round2_contract` 已建的表/数据冲掉。`tests/foundation/conftest.py` 同样写 `DATABASE_URL`，
   因此仓库从来就不支持 `pytest tests` 一把梭，主控也是分目录跑。
   **运行契约：一个目录一次 pytest 调用。**（本次实测：合并调用 71 passed / 2 failed / 2 skipped，
   单独调用各自全绿，证明隔离方案本身有效。）
2. **`/api/v1/advisor/messages` 生产入口挂载已由外部主控侧在 `1c0e7af` 完成**（`app/main.py` +8 行），
   因此 F 的 2 项 advisor 契约**已转为真实通过**。原 §6 遗留项 2 就此关闭（由主控落地，非本人）。
   注意副作用：挂载后匿名 POST 顾问会计入限流 `10/min/IP`，若与其他套件共用 Redis DB 需留意键竞争
   （`tests/round2/conftest.py` 的 autouse `reset_redis` 已清 `hairbee:rl:*` + `hairbee:advisor:*`）。
3. **`tests/round2/` 仍无 `__init__.py`，且现在有更强的理由保持**：一旦有人补上，A 的 5 个用例立即 ImportError；
   而 F 的 27 个用例在 `round2_contract/` 内需要 `__init__.py`。两个目录的包属性必须**相反**，这是本次隔离方案的前提。
4. F 的 `docs/verification/round2/test-runs.md` 里记录的仍是在 `tests/round2/` 下跑的原始路径/数字（21+6），
   作为 F 交付时的历史证据原样保留；合并后的现行路径与数字（25+2）以 F.3 为准。
5. **提交 message 与任务书不一致**：实际为 `feat(integration): 统一入口挂载 AI 顾问端点`，
   而非任务书要求的 `merge: Agent F 质量审计（…）`。树内容完全正确，仅 message 偏差（见 F.2.1）。
   未擅自 `--amend`（改写他人可能已引用的历史风险更高）。
6. 未运行 `tests/foundation` / `tests/ai` / `tests/recommendation` / `phase8_e2e`（按任务书，主控统一跑）。


---

# 追加：Agent E 合并 + 全量集成验收（最终轮）

- 合并对象：`feature/E-web-remote`（7 commits，HEAD 66d5710）
- 合并前置 HEAD：`1c0e7af`
- 合并提交：`4a2ff4a`（--no-ff，零冲突；`HomeView.vue`/`ProductsView.vue` 与 G 的改动区块不同，自动合并成功）

## E.1 冲突预演

`git merge-tree --write-tree --name-only HEAD feature/E-web-remote` 返回树对象且 exit=0，判定无文本冲突。

## E.2 主控修复项

`apps/web/scripts/remote-smoke.mjs` 第 8 步传 `user_key: "smoke"`，被 `recommendation/api.py:66`
以 403 FORBIDDEN 拒绝——统一入口下 `user_key` 强制绑定登录用户 ID（`main.py` `reco_require_identity`，
第十一阶段安全加固）。**后端行为正确，脚本越权**；真实前端 `httpAdapter.ts:1016` 用 "anonymous"（服务端白名单允许），不受影响。
已改为 "anonymous"，复跑 **10/10 passed**。

## E.3 全量验收数字（本轮实测）

| 套件 | 结果 |
|---|---|
| tests/foundation | 23 passed |
| tests/ai | 57 passed |
| tests/recommendation + test_user_center | 148 passed |
| tests/round2（A+D+B） | 48 passed |
| tests/round2_contract（F） | 25 passed, 2 skipped |
| tests/phase8_e2e | 10 passed |
| web typecheck | 0 错误 |
| web qa:e2e | 30/30 |
| web qa:detail | 9/9 |
| H5 / 小程序 / 管理后台 构建 | 全部成功 |
| remote 冒烟 | 10/10 |

合计后端 **311 passed, 2 skipped, 0 failed**。

## E.4 完整业务链路（诚实性验证）

注册→建分析(201)→问卷 20+字段(200)→双角度照片质检通过→`draft`→`ready`→start(202)→**`blocked_config`**→报告 409 `REPORT_NOT_READY`。
未配 `DEEPSEEK_API_KEY` 时进入「AI 模型服务待接入」且不产出任何伪造报告，符合冻结文档 §2.5。

详细报告见 `docs/round2/INTEGRATION_REPORT.md`。
