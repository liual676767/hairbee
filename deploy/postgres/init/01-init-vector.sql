-- 发小蜜 HairBee 数据库初始化（Docker 首次启动时由 postgres 容器执行）
-- 仅启用扩展；业务表由 Alembic 迁移创建，禁止在此脚本中写入破坏性操作
CREATE EXTENSION IF NOT EXISTS vector;
