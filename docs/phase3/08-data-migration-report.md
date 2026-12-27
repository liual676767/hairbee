# 08-data-migration-report

🟡 部分完成

隔离新库执行 alembic upgrade head 到 3840f8f1b1ab，再执行 scripts/integration_init_db.py 初始化各域。重复运行 reco newly_applied 为空。旧库须先备份，验证 uc_daily_tasks 表创建与兼容性。没有接触线上数据，容器恢复未演练。
