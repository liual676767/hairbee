"""启动个人中心独立服务（同时托管 apps/web/dist 前端产物）。

默认使用隔离 SQLite 文件（data/user_center_demo.db），不会触碰共享 PostgreSQL。
联调 PostgreSQL 时显式指定：--database-url postgresql+psycopg://user:pass@host:5432/db
或设置环境变量 UC_DATABASE_URL。
"""
from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

API_DIR = Path(__file__).resolve().parents[1]
PROJECT_ROOT = API_DIR.parents[1]
sys.path.insert(0, str(API_DIR))


def main() -> None:
    parser = argparse.ArgumentParser(description="HairBee User Center Server")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--database-url", default=os.getenv("UC_DATABASE_URL", "").strip())
    parser.add_argument("--no-demo", action="store_true", help="不初始化演示账号数据")
    args = parser.parse_args()

    if not args.database_url:
        db_file = (PROJECT_ROOT / "data" / "user_center_demo.db").resolve()
        db_file.parent.mkdir(parents=True, exist_ok=True)
        args.database_url = f"sqlite:///{db_file.as_posix()}"
    os.environ["UC_DATABASE_URL"] = args.database_url
    if args.no_demo:
        os.environ["UC_SEED_DEMO"] = "0"
    else:
        os.environ.setdefault("UC_ENV", "development")

    import uvicorn

    uvicorn.run("app.main_user_center:create_app", factory=True, host=args.host, port=args.port, reload=False)


if __name__ == "__main__":
    main()
