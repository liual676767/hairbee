"""推荐域数据库访问（SQLAlchemy 2.x + psycopg3 + PostgreSQL/pgvector）。

设计隔离原则：
  * 仅操作 reco_* 前缀的数据表（见 migrations/reco/*.sql），不触碰其他模块的表；
  * 共享数据库 hairbee 上做增量建表；单元测试使用独立 schema（search_path 隔离）并在结束时清理；
  * 不做任何 DROP/TRUNCATE 全库或破坏性迁移。
"""
from __future__ import annotations

import logging
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from .utils import sha256_text, utcnow

logger = logging.getLogger("hairbee.recommendation.db")

MIGRATIONS_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS reco_schema_migrations (
    version      VARCHAR(80) PRIMARY KEY,
    checksum     VARCHAR(64) NOT NULL,
    applied_at   TIMESTAMPTZ NOT NULL DEFAULT now()
)
"""


class RecoDatabase:
    def __init__(
        self,
        url: str,
        *,
        connect_args: dict | None = None,
        pool_size: int = 5,
        max_overflow: int = 5,
        connect_timeout_seconds: int = 5,
    ) -> None:
        self.url = url
        args = {"connect_timeout": connect_timeout_seconds}
        if connect_args:
            args.update(connect_args)
        self.engine: Engine = create_engine(
            url, pool_pre_ping=True, pool_size=pool_size, max_overflow=max_overflow, connect_args=args
        )
        self.session_factory: sessionmaker[Session] = sessionmaker(
            bind=self.engine, autoflush=False, expire_on_commit=False, future=True
        )

    @contextmanager
    def session(self) -> Iterator[Session]:
        session = self.session_factory()
        try:
            yield session
            session.commit()
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()

    def ping(self) -> tuple[bool, str | None]:
        try:
            with self.engine.connect() as conn:
                conn.execute(text("SELECT 1"))
            return True, None
        except Exception as exc:  # pragma: no cover - 依赖真实数据库状态
            return False, f"{exc.__class__.__name__}: {str(exc)[:200]}"

    def server_info(self) -> dict:
        try:
            with self.engine.connect() as conn:
                version = conn.execute(text("SHOW server_version")).scalar_one()
                try:
                    vector_version = conn.execute(
                        text("SELECT extversion FROM pg_extension WHERE extname = 'vector'")
                    ).scalar_one_or_none()
                except Exception:
                    vector_version = None
                try:
                    trgm = conn.execute(
                        text("SELECT extversion FROM pg_extension WHERE extname = 'pg_trgm'")
                    ).scalar_one_or_none()
                except Exception:
                    trgm = None
            return {
                "connected": True,
                "postgres_version": str(version),
                "pgvector_version": vector_version,
                "pg_trgm_version": trgm,
                "error": None,
            }
        except Exception as exc:
            return {"connected": False, "error": f"{exc.__class__.__name__}: {str(exc)[:200]}"}

    def applied_migrations(self) -> list[dict]:
        with self.engine.connect() as conn:
            exists = conn.execute(
                text("SELECT to_regclass('reco_schema_migrations') IS NOT NULL")
            ).scalar_one()
            if not exists:
                return []
            rows = conn.execute(
                text("SELECT version, checksum, applied_at FROM reco_schema_migrations ORDER BY version")
            ).mappings().all()
            return [dict(r) for r in rows]

    def apply_migrations(self, migrations_dir: Path) -> list[str]:
        """按文件名顺序幂等执行 migrations_dir/*.sql；已执行脚本若被篡改则拒绝继续。"""
        directory = Path(migrations_dir)
        if not directory.exists():
            raise FileNotFoundError(f"迁移目录不存在：{directory}")
        files = sorted(p for p in directory.glob("*.sql") if p.is_file())
        applied_now: list[str] = []
        with self.engine.begin() as conn:
            conn.execute(text(MIGRATIONS_TABLE_SQL))
        for path in files:
            version = path.stem
            sql = path.read_text(encoding="utf-8")
            checksum = sha256_text(sql)
            with self.engine.begin() as conn:
                row = conn.execute(
                    text("SELECT checksum FROM reco_schema_migrations WHERE version = :v"),
                    {"v": version},
                ).mappings().first()
                if row is not None:
                    if row["checksum"] != checksum:
                        raise RuntimeError(
                            f"迁移 {version} 已执行但文件校验和不一致（已执行 {row['checksum'][:12]}，当前 {checksum[:12]}）；"
                            "请新增迁移文件而不是修改历史迁移。"
                        )
                    continue
                conn.exec_driver_sql(sql)
                conn.execute(
                    text("INSERT INTO reco_schema_migrations (version, checksum, applied_at) VALUES (:v, :c, :t)"),
                    {"v": version, "c": checksum, "t": utcnow()},
                )
            applied_now.append(version)
            logger.info("reco migration applied: %s", version)
        return applied_now

    def dispose(self) -> None:
        self.engine.dispose()
