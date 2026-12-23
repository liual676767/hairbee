"""手动引导脚本：迁移后执行，幂等创建角色权限、管理员、系统设置、演示账号。

用法（在 services/api 目录）：
    .venv\\Scripts\\python.exe scripts\\seed.py
"""
from __future__ import annotations

import asyncio
import sys
from pathlib import Path

SERVICE_DIR = Path(__file__).resolve().parents[1]
if str(SERVICE_DIR) not in sys.path:
    sys.path.insert(0, str(SERVICE_DIR))

from app.core.database import AsyncSessionLocal, engine  # noqa: E402
from app.services.seed_service import ensure_core_data  # noqa: E402


async def main() -> None:
    async with AsyncSessionLocal() as session:
        await ensure_core_data(session)
    await engine.dispose()
    print("核心引导数据已就绪：角色权限、管理员、系统设置、演示账号（按 DEMO_MODE）")


if __name__ == "__main__":
    asyncio.run(main())
