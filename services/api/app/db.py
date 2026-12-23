"""PostgreSQL + pgvector 数据访问层。"""
from __future__ import annotations

from contextlib import contextmanager
from typing import Iterator

from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from .config import Settings
from .models import Base


class Database:
    def __init__(self, settings: Settings):
        url = settings.database_url
        if not url.startswith("postgresql"):
            raise ValueError(
                "统一技术规范要求 DATABASE_URL 使用 PostgreSQL（postgresql+psycopg://...），"
                f"当前为：{url.split(':', 1)[0]}"
            )
        self.engine: Engine = create_engine(
            url,
            pool_pre_ping=True,
            pool_size=5,
            max_overflow=10,
            pool_recycle=1800,
            future=True,
            # 第十一阶段：连接/语句超时，数据库半死时健康检查与请求不会无限挂起
            pool_timeout=10,
            connect_args={"connect_timeout": 5, "options": "-c statement_timeout=15000"},
        )
        self.session_factory: sessionmaker[Session] = sessionmaker(
            bind=self.engine, autoflush=False, expire_on_commit=False, future=True
        )

    def init_schema(self) -> None:
        """只做增量初始化：启用 pgvector 扩展 + 创建尚不存在的表，不删除/重置已有表。"""
        with self.engine.begin() as conn:
            conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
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
