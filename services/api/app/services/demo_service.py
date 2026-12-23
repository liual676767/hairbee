"""演示模式服务：只读取审计隔离的演示快照，不调用正式业务数据。"""
from __future__ import annotations

import json
from pathlib import Path

from app.core.config import settings
from app.core.exceptions import ERR_DEMO_ONLY, AppError, ForbiddenError
from app.schemas.meta import DemoOverview


def load_demo_overview() -> DemoOverview:
    if not settings.DEMO_MODE:
        raise ForbiddenError("演示模式未开启，当前为正式环境", code=ERR_DEMO_ONLY)
    path = Path(settings.DEMO_DATA_DIR) / "demo_snapshot.json"
    if not path.exists():
        raise AppError(50300, "演示数据文件缺失，请联系管理员检查 data/demo/demo_snapshot.json", 503)
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
        payload["is_demo"] = True
        payload["data_label"] = "演示数据"
        return DemoOverview.model_validate(payload)
    except AppError:
        raise
    except Exception as exc:  # noqa: BLE001
        raise AppError(50300, "演示数据文件格式异常，无法加载", 503) from exc
