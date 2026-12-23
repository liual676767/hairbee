"""个人中心独立数据访问层。

生产/联调默认遵循统一规范使用 PostgreSQL（postgresql+psycopg://...），并在初始化时
幂等启用 pgvector 扩展；同时允许通过 UC_DATABASE_URL 显式指定 SQLite 文件用于
本模块的隔离自动化测试与本地演示，不触碰共享数据库。
"""
from __future__ import annotations

import logging
from contextlib import contextmanager
from typing import Iterator

from sqlalchemy import create_engine, event, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from ..models import Base

logger = logging.getLogger("hairbee.user_center.db")


class UCDatabase:
    def __init__(self, database_url: str, *, echo: bool = False):
        self.url = database_url
        self.is_postgres = database_url.startswith("postgresql")
        self.is_sqlite = database_url.startswith("sqlite")
        if not (self.is_postgres or self.is_sqlite):
            raise ValueError("UC_DATABASE_URL 仅支持 postgresql+psycopg:// 或 sqlite:///")
        kwargs: dict = {"future": True, "echo": echo}
        if self.is_sqlite:
            kwargs["connect_args"] = {"check_same_thread": False, "timeout": 30}
        else:
            kwargs.update(
                {
                    "pool_pre_ping": True,
                    "pool_size": 5,
                    "max_overflow": 10,
                    "pool_recycle": 1800,
                    # 第十一阶段：连接/语句超时，数据库半死时不无限占用连接池
                    "pool_timeout": 10,
                    "connect_args": {"connect_timeout": 5, "options": "-c statement_timeout=15000"},
                }
            )
        self.engine: Engine = create_engine(database_url, **kwargs)
        if self.is_sqlite:

            @event.listens_for(self.engine, "connect")
            def _sqlite_pragmas(dbapi_connection, _record):  # pragma: no cover - driver hook
                cursor = dbapi_connection.cursor()
                cursor.execute("PRAGMA foreign_keys=ON")
                cursor.execute("PRAGMA busy_timeout=30000")
                if ":memory:" not in database_url:
                    cursor.execute("PRAGMA journal_mode=WAL")
                    cursor.execute("PRAGMA synchronous=NORMAL")
                cursor.close()

        self.session_factory: sessionmaker[Session] = sessionmaker(
            bind=self.engine, autoflush=False, expire_on_commit=False, future=True
        )

    def init_schema(self) -> None:
        """增量建表；不删除、不重置已有表。PostgreSQL 下幂等启用 pgvector。"""
        if self.is_postgres:
            try:
                with self.engine.begin() as conn:
                    conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
            except Exception as exc:  # pragma: no cover - 取决于数据库扩展权限
                logger.warning("pgvector 扩展启用失败（个人中心表不依赖向量列）：%s", exc)
        Base.metadata.create_all(self.engine)

    def healthcheck(self) -> bool:
        try:
            with self.engine.connect() as conn:
                conn.execute(text("SELECT 1"))
            return True
        except Exception:
            return False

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

    def dispose(self) -> None:
        self.engine.dispose()
