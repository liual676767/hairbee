# 合并冲突清单与逐项决策（第六阶段集成）

> 集成目录：`D:\新建文件夹 (2)\integration\hairbee-v1`
> 集成分支：`integration/hairbee-v1`（基于第一阶段 `ed2ded5` / `a3f9899`）
> 原则：**不重写、不强覆盖、不删除任何阶段成果**；冲突一律「保留双实现 + 新增接线层」或「按权威方二选一并保留原入口」。
> 状态口径：`已合并` = 统一入口已生效且原行为仍可复现；`部分合并` = 已接线但仍有并存/未迁移部分；`未合并` = 仅登记，未处理。

## 冲突总表

| 编号 | 冲突 | 涉及阶段 | 决策 | 落地位置 | 状态 |
|---|---|---|---|---|---|
| C-01 | `app/models/`（包，第一阶段）与 `app/models.py`（模块，第三阶段）同名，Python 优先解析包 | 一 / 三 / 五 | 第三阶段 `models.py` **原样移动**为 `app/models/ai_models.py`（内容零改动），`app/models/__init__.py` 重新导出；第三/五阶段 `from .models import ...` 语句无需修改即可继续工作；两个 `Base` 保持分离 | `services/api/app/models/ai_models.py`、`app/models/__init__.py` | 已合并 |
| C-02 | 两套 `main.py`：第三阶段 worktree 一份（18 个 AI 接口）、共享区一份（第五阶段 auth + user-center） | 一 / 三 / 五 | **新增**统一入口 `app/main.py`（`create_app`），三份原始入口原样保留为 `main_foundation.py` / `main_ai.py` / `main_user_center.py`；`HAIRBEE_MODULES` 为单模块时直接委托对应原入口，既有测试语义不变 | `services/api/app/main.py`、`app/main_*.py` | 已合并 |
| C-03 | 两套认证路径完全重叠（第一阶段 bcrypt+JWT 双令牌+refresh 轮换 / 第五阶段 PBKDF2+HS256+`uc_tokens`） | 一 / 五 | 统一入口**只挂第一阶段** `/api/v1/auth/*`；第五阶段 `auth_router` 不挂载，其 `require_auth` 由桥接依赖覆盖（`dependency_overrides`，不改第五阶段源码）；新增兼容端点 `GET /api/v1/auth/me`（返回第五阶段 `UserPublic`）；第五阶段自身认证完整保留在独立入口 | `app/integration/auth_bridge.py`、`app/main.py` | 已合并 |
| C-04 | 两套用户表：`users`（一）与 `uc_users`（五） | 一 / 五 | **不合并表结构、不迁移历史数据**。统一身份以 `users` 为权威；桥接依赖校验第一阶段令牌后，以 `users.id` 作为 `uc_users.id` **幂等开通**个人中心档案（积分账户 / 必需授权 / 邀请码 / 新客券 / 100 蜜豆见面礼 / 欢迎通知，与第五阶段 `register_user` 开通步骤一致），`uc_users.password_hash` 写入不可用于 PBKDF2 校验的占位标记 | `app/integration/auth_bridge.py` | 部分合并（两表并存，无历史数据迁移） |
| C-05 | 两套报告：`reports`（三）与 `uc_reports`（五）；第三阶段 `analyses` 无 `user_id` | 三 / 五 | 不改第三阶段表结构（避免影响其 `create_all` 与测试 TRUNCATE 范围）；新增独立归属表 `integration_analysis_links(analysis_id UNIQUE, user_id)` 与确定性投影 `report_bridge`，把第三阶段报告投影为 `uc_reports`（`source="ai_analysis"`、`source_ref=analysis_id`，幂等 upsert） | `app/integration/models.py`、`app/integration/report_bridge.py`、`app/integration/analysis_router.py` | 部分合并（投影为只读单向，指标为规则推导而非模型输出） |
| C-06 | 错误信封不统一：`{code,message,data,request_id}`（一/四）vs `{"error":{code,message,details}}`（三/五） | 一 / 三 / 四 / 五 | 统一入口注册**一套覆盖型异常处理器**，所有错误响应同时携带两套字段（只做加法，不破坏任何既有前端与测试断言）；成功响应**不做统一包装**（各阶段业务契约差异是业务语义的一部分） | `app/integration/envelope.py` | 已合并 |
| C-07 | pytest 配置冲突：第一阶段 `asyncio_default_fixture_loop_scope=function` vs 第三阶段 `asyncio_mode=auto` + 忽略 DeprecationWarning；conftest 作用域互相污染 | 一 / 三 / 四 / 五 | 测试按阶段分目录（`tests/foundation`、`tests/ai`、`tests/recommendation`、`tests/test_user_center.py`），各自保留 conftest，**互不共享**；`pytest.ini` 取两者并集 | `services/api/pytest.ini`、`tests/**` | 已合并 |
| C-08 | 两套知识库：第三阶段 `ai/knowledge.py` 内嵌 10 篇 vs 第四阶段 `reco_kb_*` 53 篇（带来源引用与审核状态） | 三 / 四 | **仅登记，未合并**。分析链路 RAG 仍走第三阶段内嵌知识库；第四阶段知识库通过 `/api/v1/knowledge/bases`、`/api/v1/knowledge/search` 独立提供。合并需要第三阶段 `knowledge.py` 改为检索 `reco_kb_chunks`，属改写第三阶段实现，本阶段不做 | — | 未合并 |
| C-09 | 三套用户端前端：第一阶段 uni-app 42 页骨架 / 第二阶段 12 页高保真 H5 / 第五阶段 22 页 H5 | 一 / 二 / 五 | 第二阶段为**视觉权威**，作为根 SPA 由统一入口托管；第二阶段前端以 `VITE_AUTH_MODE`（`mock`/`remote`）切换数据源，默认仍为本地 Mock 状态，**未接入统一认证**；第五阶段前端作为第二套 SPA 挂在 `/user-center` 子路径；第一阶段 uni-app 与第三阶段联调前端原样保留、**未接线** | `apps/web`（二）、`apps/web-user-center`（五）、`apps/client`（一）、`apps/ai-web`（三） | 部分合并 |
| C-10 | 前端令牌键不统一：`uni.setStorageSync`（一）/ `fxm:frontend:v2`（二）/ `hairbee_uc_token`（五） | 一 / 二 / 五 | 统一模式下第五阶段前端把**第一阶段 access token** 存入 `hairbee_uc_token`（键名不变、值语义切换），独立模式仍存第五阶段令牌；第二阶段仍为本地状态存储，未接入统一认证 | `apps/web-user-center/src/api/foundationAuth.ts`、`src/api/http.ts` | 部分合并 |
| C-11 | 端口/连接不统一：PG 55432 + Redis 56379（一/四）vs PG 55433 + Redis 6380（三） | 一 / 三 / 四 / 五 | 统一入口按 `HAIRBEE_DATABASE_URL` 归一化出同步/异步 URL，并派生 `RECO_DATABASE_URL` / `UC_DATABASE_URL` / `DATABASE_URL`（`app/integration/env.py`）；第三阶段独立入口仍使用其自带 `docker-compose.yml` 的端口，不受影响 | `app/integration/env.py` | 已合并 |
| C-12 | Alembic 多 head / autogenerate 误删风险：`reco_*`、`uc_*`、AI 表不在第一阶段 `Base.metadata` 内 | 一 / 三 / 四 / 五 | `migrations/env.py` 的 `target_metadata` **只取第一阶段 Base**，第四/五阶段与 AI 表不进 autogenerate，杜绝误生成 `drop_table('reco_*')`；AI 表由 `init_schema()` 幂等 `create_all`，`reco_*` 走自带 checksum 迁移，`uc_*` 走 `0005_user_center.sql` | `services/api/migrations/env.py` | 已合并 |
| C-13 | 依赖清单分散：`requirements.txt` / `requirements-recommendation.txt` / `requirements-user-center.txt` / `requirements-dev.txt` | 一 / 三 / 四 / 五 | 后端依赖合并进 `services/api/requirements.txt`，并生成 `requirements.lock.txt`；三个阶段的原始清单文件保留备查 | `services/api/requirements*.txt` | 已合并 |
| C-14 | 第三/四/五阶段无 Git 记录 | 三 / 四 / 五 | 按各阶段交接文档的文件清单拷入集成目录（原始目录**保持不动**，可随时回退），在 `integration/hairbee-v1` 分支上做集成；`docs/handover/03-ai-agents.md`、`04-recommendation.md` 已补齐到集成目录 | 集成目录整体 | 已合并 |
| C-15 | 第五阶段前端使用根路径 `createWebHistory()`，与统一入口子路径部署冲突 | 二 / 五 | 路由 base 改为 `createWebHistory(import.meta.env.BASE_URL)`（默认 `/`，独立模式与 E2E 行为不变）；统一模式用 `npm run build:unified`（`--mode unified --base=/user-center/ --outDir dist-unified`）产出第二份产物，统一入口把 `dist-unified` 挂到 `/user-center`（子路径挂载**先于**根 SPA 注册） | `apps/web-user-center/src/router.ts`、`package.json`、`.env.unified`、`app/main.py::_mount_spa` | 已合并 |
| C-16 | 第五阶段 E2E 依赖原入口 `app.main:create_app` 与原前端路径 `apps/web/dist` | 二 / 五 | 集成目录中 `apps/web` 归第二阶段，故第五阶段原入口的 `WEB_DIST_DIR` 增加 `UC_WEB_DIST_DIR` 覆盖（未设置时保持原默认值）；E2E `serve.mjs` 指向 `app.main_user_center:create_app` 并注入 `UC_WEB_DIST_DIR`，Python 解释器按 `HAIRBEE_PYTHON` → `services/api/.venv` → `<root>/.venv` 顺序解析 | `app/main_user_center.py`、`apps/web-user-center/tests/e2e/serve.mjs` | 已合并 |
| C-17 | 第五阶段前端登录接口在统一模式下不可用（统一入口不挂第五阶段 `auth_router`） | 一 / 五 | 新增 `src/api/foundationAuth.ts`（第一阶段认证适配层），`api/index.ts` 按 `VITE_AUTH_MODE` 选择实现：默认 `user_center`（保持第五阶段已验证行为与 E2E 不变），`foundation` 时改用 `/api/v1/auth/register|login|logout` + `GET /api/v1/auth/me`；`stores/auth.ts` 与全部 22 个页面**零改动** | `apps/web-user-center/src/api/foundationAuth.ts`、`src/api/index.ts`、`.env.unified` | 已合并 |
| C-18 | 账号规则冲突：第五阶段前端强制「用户名」`^[A-Za-z][A-Za-z0-9_]{2,19}$`，第一阶段 `classify_account` 只接受**手机号或邮箱**（`PHONE_RE=^1[3-9]\d{9}$` / `EMAIL_RE`），统一模式下注册必然失败 | 一 / 五 | `LoginView.vue` 改为**模式感知**（`UNIFIED = AUTH_MODE === 'foundation'`）：统一模式用邮箱/手机号正则与提示文案，并隐藏第五阶段专属的「一键填入演示账号」与「邀请码」输入（第一阶段账号体系无这两项）；默认模式规则与文案**完全不变**，第五阶段既有 9 条 E2E 继续通过 | `apps/web-user-center/src/views/LoginView.vue` | 已合并 |

## 明确未做的合并（避免越界）

1. **未改写任何阶段的业务实现**：所有冲突都通过「新增集成层文件 + `dependency_overrides` + 路由挂载 + 环境变量」解决；第三/四/五阶段源文件除下述最小适配外保持原样：
   - `app/models.py` → `app/models/ai_models.py`（纯移动，内容零改动）；
   - `app/main_user_center.py` 的 `WEB_DIST_DIR` 增加环境变量覆盖（默认值不变）；
   - `apps/web-user-center` 的 `router.ts`（base 取 `BASE_URL`）、`api/index.ts`（认证实现按环境选择）、`views/LoginView.vue`（账号规则/演示账号/邀请码按 `AUTH_MODE` 分支，默认分支零变化）、`package.json`（新增 `build:unified`）、`tests/e2e/serve.mjs`（入口与解释器路径）。
2. **未做数据迁移**：`users` ↔ `uc_users`、`reports` ↔ `uc_reports` 仍为两套表；统一入口只保证「同一 `users.id` 在个人中心自动开通并可读写」，不搬运历史数据。
3. **未合并知识库**（C-08）、**未把第二阶段前端接入统一认证**（C-09/C-10）、**未接线第一阶段 uni-app 与第三阶段联调前端**。
4. **未执行任何 DROP / TRUNCATE / 库重置**；所有验证都在独立库（`hairbee_v1_smoke`、`hairbee_phase8_e2e`、各阶段测试库）中执行。
