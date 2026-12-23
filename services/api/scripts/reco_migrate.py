"""执行推荐域（reco_*）增量数据库迁移。

用法（在 services/api 目录下）：
    ../../.venv/Scripts/python.exe scripts/reco_migrate.py
    ../../.venv/Scripts/python.exe scripts/reco_migrate.py --database-url postgresql+psycopg://...
    ../../.venv/Scripts/python.exe scripts/reco_migrate.py --status

安全约束：只执行 migrations/reco/*.sql 中的增量 DDL；已执行脚本以 checksum 校验，禁止修改历史迁移；
不会 DROP / TRUNCATE 任何表，也不会触碰其他模块的表。
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

SERVICE_DIR = Path(__file__).resolve().parents[1]
if str(SERVICE_DIR) not in sys.path:
    sys.path.insert(0, str(SERVICE_DIR))

from app.recommendation.config import get_reco_settings  # noqa: E402
from app.recommendation.db import RecoDatabase  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description="发小蜜推荐域数据库迁移（只做增量）")
    parser.add_argument("--database-url", default=None, help="覆盖 RECO_DATABASE_URL")
    parser.add_argument("--migrations-dir", default=None, help="迁移目录（默认 services/api/migrations/reco）")
    parser.add_argument("--status", action="store_true", help="仅查看已执行迁移与数据库状态")
    args = parser.parse_args()

    settings = get_reco_settings()
    db = RecoDatabase(args.database_url or settings.database_url)
    migrations_dir = Path(args.migrations_dir) if args.migrations_dir else settings.migrations_dir
    try:
        info = db.server_info()
        if not info["connected"]:
            print(json.dumps({"ok": False, "error": info["error"]}, ensure_ascii=False))
            return 1
        if args.status:
            print(
                json.dumps(
                    {
                        "database": info,
                        "applied_migrations": [
                            {**m, "applied_at": m["applied_at"].isoformat() if m.get("applied_at") else None}
                            for m in db.applied_migrations()
                        ],
                    },
                    ensure_ascii=False,
                    indent=2,
                )
            )
            return 0
        applied = db.apply_migrations(migrations_dir)
        print(
            json.dumps(
                {
                    "ok": True,
                    "newly_applied": applied,
                    "already_applied": [m["version"] for m in db.applied_migrations()],
                    "database": db.server_info(),
                },
                ensure_ascii=False,
                indent=2,
            )
        )
        return 0
    finally:
        db.dispose()


if __name__ == "__main__":
    raise SystemExit(main())
