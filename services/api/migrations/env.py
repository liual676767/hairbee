"""Alembic 异步迁移环境。"""
from __future__ import annotations

import asyncio
import sys
from logging.config import fileConfig
from pathlib import Path

from alembic import context
from sqlalchemy import pool
from sqlalchemy.ext.asyncio import async_engine_from_config

SERVICE_DIR = Path(__file__).resolve().parents[1]
if str(SERVICE_DIR) not in sys.path:
    sys.path.insert(0, str(SERVICE_DIR))

from app.core.config import settings  # noqa: E402
from app.core.database import Base  # noqa: E402
import app.models  # noqa: E402,F401  确保模型注册到 metadata

config = context.config
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

config.set_main_option("sqlalchemy.url", settings.DATABASE_URL.replace("%", "%%"))
target_metadata = Base.metadata


# 第六阶段合并（冲突 C-09）：统一库里同时存在其他阶段的表，
# Alembic 的 --autogenerate 只能看见第一阶段 Base.metadata，
# 若不加过滤会为 reco_* / uc_* / 第三阶段表生成 drop_table。
# 这里按表名前缀与显式白名单过滤：只允许 autogenerate 触碰第一阶段自己的 13 张表。
FIRST_STAGE_TABLES = {
    "users",
    "user_profiles",
    "user_identities",
    "user_preferences",
    "user_consents",
    "admin_users",
    "roles",
    "permissions",
    "role_permissions",
    "refresh_tokens",
    "deletion_requests",
    "audit_logs",
    "system_settings",
}


def include_object(object_, name, type_, reflected, compare_to) -> bool:  # noqa: ANN001
    if type_ == "table":
        if name in FIRST_STAGE_TABLES:
            return True
        # 其他阶段的表一律排除（第四阶段 reco_*、第五阶段 uc_*、第三阶段 analyses 等）
        return False
    if type_ == "column" and reflected and compare_to is None:
        # 反射到但第一阶段 metadata 中不存在的列（其他阶段追加列）不生成 drop_column
        return False
    return True


def run_migrations_offline() -> None:
    context.configure(
        url=settings.DATABASE_URL,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        compare_type=True,
        include_object=include_object,
    )
    with context.begin_transaction():
        context.run_migrations()


def do_run_migrations(connection) -> None:
    context.configure(
        connection=connection,
        target_metadata=target_metadata,
        compare_type=True,
        include_object=include_object,
    )
    with context.begin_transaction():
        context.run_migrations()


async def run_async_migrations() -> None:
    connectable = async_engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )
    async with connectable.connect() as connection:
        await connection.run_sync(do_run_migrations)
    await connectable.dispose()


def run_migrations_online() -> None:
    asyncio.run(run_async_migrations())


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
