# 数据库合并说明（第六阶段集成）

> 集成目录：`D:\新建文件夹 (2)\integration\hairbee-v1`
> 统一连接归一：`services/api/app/integration/env.py`（`apply_database_env()` / `resolve_database_urls()`）
> 初始化 / 升级脚本：`services/api/scripts/integration_init_db.py`

## 1. 合并策略：同库 + 前缀隔离 + 只增不删

五个阶段的表**不做结构合并**，统一放在**同一个 PostgreSQL 库**中，用表名前缀隔离（与交接文档的隔离约定一致）：

| 阶段 | 前缀 / 表 | 张数 | 迁移方式 | 统一入口下的建表来源 |
|---|---|---|---|---|
| 01 基座 | `users`、`user_profiles`、`user_identities`、`user_preferences`、`user_consents`、`admin_users`、`roles`、`permissions`、`role_permissions`、`refresh_tokens`、`deletion_requests`、`audit_logs`、`system_settings` | 13 | Alembic `04145425efcc → 3840f8f1b1ab`（head） | `alembic upgrade head` |
| 03 AI | `analyses`、`photos`、`questionnaires`、`agent_runs`、`ai_calls`、`state_events`、`reports`、`knowledge_chunks`（含 pgvector 列） | 8 | 无 Alembic，`Database.init_schema()` 幂等 `create_all` | 启动时 `Runtime.startup()` |
| 04 推荐 | `reco_*`（`reco_products`、`reco_product_ingredients`、`reco_product_embeddings`、`reco_kb_documents`、`reco_kb_chunks`、`reco_kb_chunk_embeddings`、`reco_review_records`、`reco_dataset_versions`、`reco_index_meta`、`reco_pipeline_runs`、`reco_recommendations`、`reco_feedback`、`reco_schema_migrations`） | 13 | 自有 SQL 迁移 + checksum 表 | `migrations/reco/0001_reco_init.sql` |
| 05 个人中心 | `uc_*`（`uc_users`、`uc_tokens`、`uc_verification_codes`、`uc_favorites`、`uc_reports`、`uc_point_accounts`、`uc_point_ledger`、`uc_coupon_templates`、`uc_user_coupons`、`uc_membership_plans`、`uc_memberships`、`uc_care_plans`、`uc_care_tasks`、`uc_checkins`、`uc_streak_reward_claims`、`uc_notifications`、`uc_feedback`、`uc_privacy_consents`、`uc_data_deletion_requests`、`uc_account_deletion_audit`、`uc_invite_codes`、`uc_invite_records`） | 22 | `migrations/uc/0005_user_center.sql`（全 `IF NOT EXISTS`） | `UCDatabase.init_schema()` |
| 06 集成（新增） | `integration_analysis_links`（`id`、`analysis_id UNIQUE`、`user_id`、`created_at`；索引 `ix_integration_analysis_links_user(user_id, created_at)`） | 1 | 幂等 `CREATE TABLE IF NOT EXISTS`（`app/integration/models.py::DDL`） | 启动钩子 `ensure_schema()` |

连接归一规则：只读 `HAIRBEE_DATABASE_URL`，派生同步（`postgresql+psycopg`）与异步（`postgresql+asyncpg`）两个 URL，并写入 `DATABASE_URL` / `RECO_DATABASE_URL` / `UC_DATABASE_URL`，使四个阶段在同一库上工作；未设置 `HAIRBEE_DATABASE_URL` 时回落到各阶段原有环境变量（`DATABASE_URL` / `RECO_DATABASE_URL` / `UC_DATABASE_URL`），保持独立运行能力。

## 2. 初始化与升级（幂等，只增不删）

```powershell
# 全新初始化（库不存在则创建）
services\api\.venv\Scripts\python.exe scripts\integration_init_db.py --create-db

# 已有库升级（只补缺失对象）
services\api\.venv\Scripts\python.exe scripts\integration_init_db.py

# 只看状态
services\api\.venv\Scripts\python.exe scripts\integration_init_db.py --status
```

执行顺序：第一阶段 `alembic upgrade head` → 第四阶段 `migrations/reco/0001_reco_init.sql` → 第三阶段 `Database.init_schema()` → 第五阶段 `UCDatabase.init_schema()`。

**安全边界（脚本内硬约束）**：只执行 `CREATE EXTENSION IF NOT EXISTS` / `CREATE TABLE IF NOT EXISTS` / `CREATE INDEX IF NOT EXISTS` 与 Alembic 既有迁移；**不执行任何 `DROP` / `TRUNCATE` / `DELETE` / `ALTER`**，不重置任何已有库；目标库不存在时才创建，存在则按「已有库升级」路径处理。

## 3. Alembic autogenerate 保护

`migrations/env.py` 的 `target_metadata` **只取第一阶段 `app.core.database.Base`**。第四/五阶段与 AI 表不在该 metadata 内，因此：

- 不会因为共享库里有 `reco_*` / `uc_*` / AI 表而误生成 `drop_table(...)`；
- 也不会把 `reco_*` / `uc_*` 误纳入第一阶段迁移历史。

后果：AI / reco / uc 表的演进必须走各自机制（`init_schema()`、reco checksum 迁移、uc SQL），不能用 `alembic revision --autogenerate` 覆盖。

## 4. 已处理的语义冲突

| 冲突 | 处理 | 状态 |
|---|---|---|
| `users`（一）vs `uc_users`（五） | 不合并表、不迁移历史数据；统一入口以 `users.id` 作为 `uc_users.id` **幂等开通**个人中心档案（`app/integration/auth_bridge.py::_provision_uc_user`），`uc_users.password_hash` 写入不可用于 PBKDF2 校验的占位标记 `external:foundation-jwt` | 部分合并（两表并存，无历史数据迁移） |
| `reports`（三）vs `uc_reports`（五） | 第三阶段报告**只读投影**为 `uc_reports`：`source="ai_analysis"`、`source_ref=<analysis_id>`，按 `(user_id, source_ref)` 幂等 upsert（`app/integration/report_bridge.py::sync_report`）；六项指标由确定性规则推导（`derive_metrics`），缺失字段记入 `projection.assumptions` | 部分合并（单向投影，无反向写回） |
| 第三阶段 `analyses` 无 `user_id` | **不修改第三阶段表结构**（避免影响其 `create_all` 与测试 TRUNCATE 范围）；新增独立归属表 `integration_analysis_links` | 已合并（归属表） |
| 第三阶段内嵌知识库 vs `reco_kb_*` 53 篇 | 并存，未合并：分析链路 RAG 仍走第三阶段 `ai/knowledge.py`；第四阶段知识库通过 `/api/v1/knowledge/*` 独立提供 | 未合并 |
| 端口不统一（PG 55432/55433、Redis 56379/6380） | 统一入口按 `HAIRBEE_DATABASE_URL` 归一；各阶段独立入口仍可用自带端口 | 已合并（统一入口） |

## 5. 验证用隔离库（不触碰开发/演示库）

| 用途 | 库 | 说明 |
|---|---|---|
| 集成冒烟 | `hairbee_v1_smoke` | `scripts/integration_smoke.py` 自动创建，跑完整链路（认证→建任务→照片→问卷→多智能体→报告→个人中心同步→越权拦截） |
| 全链路 E2E（并发工作流） | `hairbee_phase8_e2e` | `tests/phase8_e2e/harness.py`（每次运行前重建，Redis DB 9 启动前 flushdb） |
| 第一阶段测试 | `hairbee_foundation_test` | `tests/foundation/conftest.py` |
| 第三阶段测试 | `hairbee` / `hairbee_test` / `hairbee_live_verify`（嵌入式 PG 55433） | `tests/ai/conftest.py` |
| 第五阶段测试 | SQLite（默认隔离） | `tests/test_user_center.py`；生产走 `UC_DATABASE_URL` |
| 统一模式浏览器 E2E | `hairbee_v1_ui_e2e` | `scripts/integration_ui_e2e.py` 自动创建并初始化（Redis DB 8） |

**已有库升级幂等（实测）**：对已初始化的 `hairbee_v1_ui_e2e` 再次执行 `integration_init_db.py`（不带 `--create-db`，默认升级路径）→ exit 0；随后 `--status` 全部 `ok`（13 张基础表 + 22 张 `uc_*` + 8 张阶段三表 + 13 张 `reco_*` 保持完整，仅补齐缺失对象，无 DROP/TRUNCATE）。全新初始化路径见 `integration_smoke.py` 对 `hairbee_v1_smoke` 的建库过程（同样实测通过）。

## 6. 明确禁止（继续生效）

- 禁止 `DROP` / `TRUNCATE` / 重置共享数据库；禁止删除 `reco_*` / `uc_*` / 第一阶段表；
- 禁止用 `alembic revision --autogenerate` 在共享库上直接生成迁移（必须人工剔除 `reco_*` / `uc_*` / AI 表相关操作）；
- 禁止在正式路径写入演示数据（`UC_SEED_DEMO` / `RECO_*` 演示商品仅用于演示模式与测试库）。

## 7. 尚未落地的「统一权威模型」

交接文档建议的统一模型（`User / UserProfile / AnalysisSession / AnalysisTask / HairReport / Product / Ingredient / KnowledgeDocument / RecommendationResult / Favorite / CarePlan / Checkin / PointsTransaction / Membership / AgentRun`）**本阶段未做表结构统一**：现有五套表均已通过各自测试与真实链路验证，强行合表会同时破坏已验证功能与迁移历史。后续如需统一，建议按「新增统一视图 / 新表 + 双向同步 + 灰度切换」推进，而不是原地改表。
