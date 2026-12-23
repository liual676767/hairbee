# 数据库设计（DATABASE）

## 1. 引擎、扩展与迁移工具

- PostgreSQL 16（本机实测：pgserver 内置 PostgreSQL 16 + pgvector `0.6.2`；Docker 镜像为 `pgvector/pgvector:pg16`）。
- pgvector 扩展：Alembic 初始迁移 `04145425efcc` 执行 `CREATE EXTENSION IF NOT EXISTS vector`；Docker 首次初始化由 `deploy/postgres/init/01-init-vector.sql` 保障。
- Redis：用于限流计数（键前缀 `hairbee:rl:{scope}:{ip}`，TTL 60 秒）及后续缓存/任务状态。
- Alembic：配置 `services/api/alembic.ini`，环境 `migrations/env.py` 从 `DATABASE_URL` 读取连接串，以异步引擎执行 `run_sync`。
- 通用约定：UUID 主键；时间列 `TIMESTAMPTZ`（数据库默认 `now()`）；业务时间统一按北京时间换算；JSON 字段使用 PostgreSQL `JSONB`。

## 2. 第一阶段数据表清单（12 个 ORM 实体 + 1 个关联表 = 13 张表）

模型文件：`services/api/app/models/account.py`。数据库 `\dt` 实测存在以下 13 张本模块表（另加 Alembic 自身版本表 `alembic_version`）。

| 表名 | 用途 | 主要字段（类型 / 约束） |
|---|---|---|
| `users` | 用户主表 | `id` UUID PK；`user_no` String(20) 唯一（普通账号 `HX` 前缀，演示账号 `HXDEMO0001`）；`nickname` String(60)；`email`/`phone` 唯一可空；`password_hash` 可空；`avatar_url`；`status`（active/disabled/deleted）；`is_demo` 布尔（隔离演示与正式用户）；`membership_level` 默认 normal；`last_login_at`；`created_at`/`updated_at` |
| `user_profiles` | 用户资料（1:1） | `user_id` PK & FK→`users.id` CASCADE；`gender`、`birth_year`（1900–2026 由 Pydantic 校验）、`city`、`bio` |
| `user_identities` | 第三方登录身份 | `id` PK；`user_id` FK CASCADE；`provider`（password/phone/wechat）；`provider_uid`；联合唯一约束 `uq_user_identity_provider_uid(provider, provider_uid)` |
| `user_preferences` | 洗护偏好（1:1） | `user_id` PK & FK CASCADE；`fragrance_preference`（香型偏好）；`fragrance_free` 布尔（无香偏好）；`brand_preferences`/`excluded_brands`/`excluded_ingredients` JSONB 数组；`budget_min`/`budget_max` 整数（单位：分）；`other_needs` Text |
| `user_consents` | 隐私与功能授权记录 | `id` PK；`user_id` FK CASCADE；`consent_type`（privacy_policy、terms_of_service、photo_processing、photo_retention、data_sharing、marketing、personalized_recommendation）；`version` 默认 1.0；`granted` 布尔；`granted_at`/`revoked_at`；`source`；联合唯一 `uq_user_consent_type_version(user_id, consent_type, version)` |
| `admin_users` | 管理员账号 | `id` PK；`username`、`email` 唯一非空；`password_hash`（bcrypt）；`display_name`；`role_id` FK→`roles.id` RESTRICT；`status`；`last_login_at` |
| `roles` | 角色表 | `id` PK；`code` 唯一（super_admin / operator / reviewer）；`name`、`description` |
| `permissions` | 权限点表（14 个权限） | `id` PK；`code` 唯一（dashboard:view、users:view、users:manage、products:view、products:manage、knowledge:view、knowledge:manage、agents:manage、recommendation:manage、content:manage、membership:manage、commerce:manage、settings:manage、audit:view）；`name`、`module` |
| `role_permissions`（关联表） | 角色-权限多对多 | `role_id` FK CASCADE + `permission_id` FK CASCADE 联合主键（SQLAlchemy `Table` 定义，无独立 ORM 类） |
| `refresh_tokens` | 刷新令牌与轮换记录 | `id` PK；`user_id` UUID（多态主体：user_type=user 时指向 users.id，admin 时指向 admin_users.id，故不设单一外键）；`jti` 唯一；`token_hash` SHA-256 唯一；`user_type`（user/admin）；`expires_at`；`revoked_at`；`replaced_by_jti` |
| `deletion_requests` | 账号注销申请记录 | `id` PK；`user_id` FK CASCADE；`reason`；`status`（pending/completed）；`requested_at`；`processed_at` |
| `audit_logs` | 审计日志 | `id` PK；`actor_id` 可空；`actor_type`（user/admin）；`action`、`resource`、`resource_id`；`detail` JSONB；`ip`；`request_id`；`created_at` |
| `system_settings` | 系统配置键值 | `key` String(80) PK；`value` JSONB；`description`；`is_public` 布尔 |

> 个性化推荐授权状态存放在 `user_consents`（`consent_type='personalized_recommendation'`）中，不在 `user_preferences` 重复建列。

## 3. 并行任务共享数据库现状与隔离约束（重要）

2026-12-23 实测开发库 `hairbee`（`127.0.0.1:55432`）中，除上述 13 张表外，**已存在并行第四阶段推荐任务创建的 `reco_*` 表（共 13 张，如 `reco_products`、`reco_kb_chunks`、`reco_product_embeddings` 等），并使用独立迁移版本表 `reco_schema_migrations`**。

规则与注意事项：

1. 第一阶段不读取、不修改、不删除任何 `reco_*` 表。
2. **共享开发库事故实录与规避**：联调期间，共享开发库 `hairbee` 的 `admin_users`、`roles`、`permissions` 被外部并行任务的清理脚本清空（0 行），导致运行中的 8010 服务管理员登录返回 403。为彻底隔离，本任务本地 `services/api/.env` 的 `DATABASE_URL` 已切换至独立开发库 `hairbee_foundation`（保留 `.env.example` 默认 `hairbee` 供独立单机用户开箱使用），切换后管理员、角色与演示账号初始化恢复正常。
2. 第一阶段 pytest 使用**专用测试库 `hairbee_foundation_test`**（`tests/conftest.py` 在不存在时自动创建并执行 `CREATE EXTENSION IF NOT EXISTS vector`），绝不使用共享 `hairbee` 或 `hairbee_test` 作为测试库。
3. 测试清理逻辑只 `TRUNCATE` `Base.metadata.sorted_tables` 中声明的本模块表，并仅删除 Redis 匹配 `hairbee:rl:*` 的键，禁止 `DROP SCHEMA` 或全库 `FLUSHDB`。
4. **后续生成 Alembic 迁移警告**：共享库中若存在 `reco_*` 或其他并行任务的表，而它们不在本模块 `Base.metadata` 中，`alembic revision --autogenerate` 会误生成 `op.drop_table('reco_*')`！提交迁移前必须人工审阅并删除所有针对其他模块表的 drop/alter 语句，或在 `migrations/env.py` 配置 `include_object` 白名单过滤。

## 4. 种子数据（`app/services/seed_service.py`）

- 幂等写入 14 个权限点与 3 个预置角色：`super_admin`（全部权限）、`operator`（运营管理员）、`reviewer`（内容审核员）。角色权限关联通过显式关联表读写，避免重复绑定。
- 首次启动或执行 `scripts/seed.py` 时：
  - `admin_users` 为空且 `AUTO_BOOTSTRAP_ADMIN=true` → 创建引导管理员（默认 `admin` / `.env` 配置密码，bcrypt 加密）。
  - `DEMO_MODE=true` 且无 `HXDEMO0001` → 创建 `is_demo=true` 的演示用户及其资料、偏好与默认授权记录。
- 种子逻辑只补齐缺失项，绝不删除已有记录。

## 5. Alembic 迁移清单与常用命令

| 版本号 | 父版本 | 说明 |
|---|---|---|
| `04145425efcc` | base | 启用 `vector` 扩展；创建第一阶段基础表 |
| `3840f8f1b1ab`（head） | `04145425efcc` | 移除 `refresh_tokens.user_id` 到 `users.id` 的外键，支持管理员多态刷新主体 |

```bash
# 在 services/api 目录执行
.venv/Scripts/python.exe -m alembic upgrade head
.venv/Scripts/python.exe -m alembic current
.venv/Scripts/python.exe -m alembic downgrade -1
.venv/Scripts/python.exe -m alembic heads
```

多任务合并注意：若其他分支从同一基线 `3840f8f1b1ab` 并行生成了迁移，合并后会出现多个 head。应由第六阶段使用 `alembic merge heads` 合并，**不得删除其他任务的迁移文件**。

## 6. 后续阶段新增表约定

- 模型放入 `app/models/<domain>.py`，在 `app/models/__init__.py` 导入并注册到 `Base.metadata`；外键明确写 `ondelete`（用户附属数据 `CASCADE`，订单等凭证 `RESTRICT`）。
- 向量列使用 `pgvector.sqlalchemy.Vector(dim)`，维度须与 `EMBEDDING_DIMENSION` 一致；变更维度必须新建迁移并评估索引重建。
- 关联用户的表若区分演示数据，沿用 `users.is_demo` 过滤正式统计；禁止物理删除或重置其他模块表。
