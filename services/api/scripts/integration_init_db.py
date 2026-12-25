"""第六阶段集成：统一数据库初始化 / 升级脚本（幂等、只增不删）。

用途
----
在**同一个 PostgreSQL 库**里把五个阶段的表结构一次性建齐，并保证可重复执行：

1. 第一阶段：``alembic upgrade head``（13 张基础域表 + alembic_version）
2. 第四阶段：``migrations/reco/0001_reco_init.sql``（13 张 ``reco_*`` 表，自带 checksum 表）
3. 第三阶段：``Database.init_schema()``（8 张 AI 域表，含 pgvector 列）
4. 第五阶段：``UCDatabase.init_schema()``（22 张 ``uc_*`` 表）

安全边界
--------
- 只执行 ``CREATE EXTENSION IF NOT EXISTS`` / ``CREATE TABLE IF NOT EXISTS`` /
  ``CREATE INDEX IF NOT EXISTS`` 与 Alembic 既有迁移；
- **不执行任何 DROP / TRUNCATE / DELETE / ALTER**，不重置任何已有库；
- 目标库不存在时自动创建（``--create-db``），已存在则按「已有库升级」路径处理。

用法
----
    # 全新初始化（库不存在则创建）
    .venv/Scripts/python.exe scripts/integration_init_db.py --create-db

    # 已有库升级（只补缺失对象）
    .venv/Scripts/python.exe scripts/integration_init_db.py

    # 只看状态
    .venv/Scripts/python.exe scripts/integration_init_db.py --status
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

API_DIR = Path(__file__).resolve().parents[1]
if str(API_DIR) not in sys.path:
    sys.path.insert(0, str(API_DIR))

from app.integration.env import apply_database_env  # noqa: E402

SYNC_URL, ASYNC_URL = apply_database_env()


def _admin_dsn(sync_url: str) -> str:
    base = sync_url.replace("postgresql+psycopg://", "postgresql://")
    return base.rsplit("/", 1)[0] + "/postgres"


def _db_name(sync_url: str) -> str:
    base = sync_url.replace("postgresql+psycopg://", "postgresql://")
    return base.rsplit("/", 1)[-1].split("?", 1)[0]


def ensure_database(create: bool) -> str:
    import re
    import psycopg
    from psycopg import sql

    name = _db_name(SYNC_URL)
    with psycopg.connect(_admin_dsn(SYNC_URL), autocommit=True) as conn:
        exists = conn.execute("SELECT 1 FROM pg_database WHERE datname = %s", (name,)).fetchone()
        if exists:
            return f"database {name} 已存在（按已有库升级处理）"
        if not create:
            raise SystemExit(f"数据库 {name} 不存在；如需创建请加 --create-db")
        if not re.fullmatch(r"[A-Za-z0-9_]+", name):
            raise ValueError(f"非法数据库名: {name!r}")
        conn.execute(psycopg.sql.Composed([psycopg.sql.SQL("CREATE DATABASE "), psycopg.sql.Identifier(name)]))
    return f"database {name} 已创建"


def ensure_vector_extension() -> str:
    import psycopg

    base = SYNC_URL.replace("postgresql+psycopg://", "postgresql://")
    with psycopg.connect(base, autocommit=True) as conn:
        conn.execute("CREATE EXTENSION IF NOT EXISTS vector")
        row = conn.execute("SELECT extversion FROM pg_extension WHERE extname='vector'").fetchone()
    return f"pgvector {row[0] if row else 'unknown'}"


def run_alembic() -> str:
    result = subprocess.run(
        [sys.executable, "-m", "alembic", "upgrade", "head"],
        cwd=str(API_DIR),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if result.returncode != 0:
        raise SystemExit(f"alembic upgrade head 失败:\n{result.stdout}\n{result.stderr}")
    return "alembic upgrade head 完成"


def run_reco_migrations() -> dict:
    from app.recommendation.config import get_reco_settings
    from app.recommendation.db import RecoDatabase

    settings = get_reco_settings()
    db = RecoDatabase(settings.database_url)
    try:
        applied = db.apply_migrations(settings.migrations_dir)
        info = db.server_info()
        return {
            "newly_applied": applied,
            "already_applied": [m.get("version") for m in db.applied_migrations()],
            "server": info,
        }
    finally:
        db.dispose()


def run_ai_schema() -> str:
    from app.config import Settings
    from app.db import Database

    settings = Settings(_env_file=None, database_url=SYNC_URL)
    db = Database(settings)
    try:
        db.init_schema()
    finally:
        db.dispose()
    return "第三阶段 8 张表 init_schema 完成"


def run_uc_schema() -> str:
    from app.user_center import models as _uc_models  # noqa: F401
    from app.user_center.db import UCDatabase

    db = UCDatabase(SYNC_URL)
    try:
        db.init_schema()
    finally:
        db.dispose()
    return "第五阶段 22 张 uc_ 表 init_schema 完成"


def collect_status() -> dict:
    import psycopg

    base = SYNC_URL.replace("postgresql+psycopg://", "postgresql://")
    with psycopg.connect(base) as conn:
        rows = conn.execute(
            "SELECT tablename FROM pg_tables WHERE schemaname='public' ORDER BY tablename"
        ).fetchall()
    tables = [r[0] for r in rows]
    return {
        "database": _db_name(SYNC_URL),
        "total_tables": len(tables),
        "foundation": [t for t in tables if t in {
            "users", "user_profiles", "user_identities", "user_preferences", "user_consents",
            "admin_users", "roles", "permissions", "role_permissions", "refresh_tokens",
            "deletion_requests", "audit_logs", "system_settings", "alembic_version",
        }],
        "ai": [t for t in tables if t in {
            "analyses", "photos", "questionnaires", "agent_runs", "ai_calls",
            "state_events", "reports", "knowledge_chunks",
        }],
        "reco": [t for t in tables if t.startswith("reco_")],
        "uc": [t for t in tables if t.startswith("uc_")],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="统一数据库初始化 / 升级（幂等、只增不删）")
    parser.add_argument("--create-db", action="store_true", help="目标库不存在时自动创建")
    parser.add_argument("--status", action="store_true", help="只输出当前表结构状态")
    args = parser.parse_args()

    if args.status:
        print(json.dumps(collect_status(), ensure_ascii=False, indent=2))
        return

    report: dict[str, object] = {"database": _db_name(SYNC_URL)}
    report["database_step"] = ensure_database(args.create_db)
    report["vector"] = ensure_vector_extension()
    report["alembic"] = run_alembic()
    report["reco"] = run_reco_migrations()
    report["ai"] = run_ai_schema()
    report["uc"] = run_uc_schema()
    report["status"] = collect_status()
    print(json.dumps(report, ensure_ascii=False, indent=2, default=str))


if __name__ == "__main__":
    main()
