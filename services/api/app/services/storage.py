"""照片文件存储（本地 uploads 目录，路径由服务端生成）。"""
from __future__ import annotations

import base64
import logging
from pathlib import Path

from ..config import Settings

logger = logging.getLogger("hairbee.storage")


class PhotoStorage:
    def __init__(self, settings: Settings):
        self.root = settings.uploads_dir.resolve()
        self.root.mkdir(parents=True, exist_ok=True)

    def _safe_path(self, relative: str) -> Path:
        path = (self.root / relative).resolve()
        if self.root != path and self.root not in path.parents:
            raise ValueError("非法文件路径")
        return path

    def save_jpeg(self, analysis_id: str, photo_id: str, data: bytes) -> str:
        relative = f"{analysis_id}/{photo_id}.jpg"
        target = self._safe_path(relative)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        return relative

    def exists(self, relative: str) -> bool:
        try:
            return self._safe_path(relative).is_file()
        except ValueError:
            return False

    def read(self, relative: str) -> bytes:
        return self._safe_path(relative).read_bytes()

    def delete(self, relative: str) -> None:
        try:
            self._safe_path(relative).unlink(missing_ok=True)
        except (ValueError, OSError):
            logger.warning("删除照片文件失败：%s", relative)

    def data_url(self, relative: str) -> str:
        encoded = base64.b64encode(self.read(relative)).decode("ascii")
        return f"data:image/jpeg;base64,{encoded}"
