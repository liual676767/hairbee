"""照片本地技术质检与安全重编码。

注意：这里仅做分辨率、清晰度、亮度、对比度等“拍摄技术质量”检查，
结果明确标记 is_ai_result=false；发质/头皮观察由 VisionAgent 完成。
"""
from __future__ import annotations

import hashlib
import io
import math
import statistics
from dataclasses import dataclass
from typing import Any

from PIL import Image, ImageFilter, ImageOps, UnidentifiedImageError

from ..config import Settings
from ..errors import ServiceError

ALLOWED_FORMATS = {"JPEG", "PNG", "WEBP"}
ALLOWED_CONTENT_TYPES = {"image/jpeg", "image/png", "image/webp"}


class PhotoDecodeError(ServiceError):
    def __init__(self, message: str = "无法解析图片，请上传有效的 JPG / PNG / WebP 照片"):
        super().__init__("PHOTO_DECODE_FAILED", message, 422)


@dataclass
class SanitizedPhoto:
    data: bytes
    width: int
    height: int
    sha256: str
    size_bytes: int
    quality: dict[str, Any]

    @property
    def status(self) -> str:
        return str(self.quality["status"])

    @property
    def passed(self) -> bool:
        return bool(self.quality["passed"])


def _laplacian_variance(gray: Image.Image) -> float:
    """在 480px 长边的工作副本上计算拉普拉斯响应方差（清晰度代理指标）。"""
    work = gray.copy()
    work.thumbnail((480, 480), Image.Resampling.LANCZOS)
    # 轻微平滑以降低传感器噪点对清晰度的干扰
    work = work.filter(ImageFilter.GaussianBlur(radius=0.6))
    w, h = work.size
    if w < 8 or h < 8:
        return 0.0
    px = work.tobytes()
    values: list[float] = []
    for y in range(1, h - 1):
        row = y * w
        for x in range(1, w - 1):
            i = row + x
            lap = 4 * px[i] - px[i - 1] - px[i + 1] - px[i - w] - px[i + w]
            values.append(lap)
    return float(statistics.pvariance(values)) if len(values) > 1 else 0.0


def _to_srgb_bytes(img: Image.Image) -> bytes:
    out = io.BytesIO()
    img.save(out, format="JPEG", quality=92, optimize=True, progressive=True)
    return out.getvalue()


def inspect_and_sanitize(raw: bytes, settings: Settings, declared_content_type: str | None = None) -> SanitizedPhoto:
    """校验图片并重编码为去元数据的 JPEG，返回质量报告。"""
    if not raw:
        raise PhotoDecodeError("图片内容为空")
    if len(raw) > settings.max_photo_bytes:
        raise ServiceError(
            "PHOTO_TOO_LARGE",
            f"单张照片不能超过 {settings.max_photo_bytes // (1024 * 1024)}MB",
            413,
        )
    if declared_content_type and declared_content_type not in ALLOWED_CONTENT_TYPES:
        raise ServiceError(
            "PHOTO_TYPE_UNSUPPORTED",
            "仅支持 JPG、PNG、WebP 格式的照片",
            415,
        )

    Image.MAX_IMAGE_PIXELS = settings.max_photo_pixels
    try:
        with Image.open(io.BytesIO(raw)) as probe:
            fmt = (probe.format or "").upper()
            if fmt not in ALLOWED_FORMATS:
                raise PhotoDecodeError("仅支持 JPG、PNG、WebP 格式的照片")
            width, height = probe.size
            if width <= 0 or height <= 0 or width * height > settings.max_photo_pixels:
                raise PhotoDecodeError("图片尺寸异常，请上传相机直出或压缩后的正常照片")
            probe.verify()
        with Image.open(io.BytesIO(raw)) as opened:
            opened.load()
            img = ImageOps.exif_transpose(opened)  # 修正手机拍摄方向
            if img.mode in ("RGBA", "LA") or (img.mode == "P" and "transparency" in img.info):
                rgba = img.convert("RGBA")
                background = Image.new("RGB", rgba.size, (255, 255, 255))
                background.paste(rgba, mask=rgba.split()[-1])
                img = background
            else:
                img = img.convert("RGB")
    except PhotoDecodeError:
        raise
    except (UnidentifiedImageError, OSError, SyntaxError, ValueError, Image.DecompressionBombError) as exc:
        raise PhotoDecodeError() from exc

    if settings.app_env.lower() in {"prod", "production"}:
        img.thumbnail((2048, 2048), Image.Resampling.LANCZOS)
    width, height = img.size
    min_side = min(width, height)

    analysis_img = img.copy()
    analysis_img.thumbnail((900, 900), Image.Resampling.LANCZOS)
    gray = analysis_img.convert("L")
    hist = gray.histogram()
    total = sum(hist)
    brightness = sum(i * count for i, count in enumerate(hist)) / max(total, 1)
    variance = sum(count * (i - brightness) ** 2 for i, count in enumerate(hist)) / max(total, 1)
    contrast = math.sqrt(variance)
    sharpness = _laplacian_variance(gray)

    issues: list[dict[str, str]] = []
    checks: list[dict[str, Any]] = []

    def add_check(key: str, label: str, ok: bool, severity: str, message: str) -> None:
        status = "pass" if ok else severity
        checks.append({"key": key, "label": label, "status": status, "message": message})
        if not ok:
            issues.append({"code": key.upper(), "severity": severity, "message": message})

    # 1) 分辨率
    res_ok = min_side >= settings.min_photo_side
    add_check(
        "resolution",
        "分辨率",
        res_ok,
        "fail",
        f"{width}×{height}，最短边达到 {settings.min_photo_side}px 要求"
        if res_ok
        else f"{width}×{height}，最短边低于 {settings.min_photo_side}px，请靠近重拍",
    )

    # 2) 清晰度
    if sharpness < settings.sharpness_fail:
        sharp_ok, sharp_sev = False, "fail"
        sharp_msg = f"画面明显模糊（清晰度 {sharpness:.1f}），请对焦后重拍"
    elif sharpness < settings.sharpness_warn:
        sharp_ok, sharp_sev = False, "warn"
        sharp_msg = f"画面清晰度一般（{sharpness:.1f}），建议保持稳定并靠近拍摄"
    else:
        sharp_ok, sharp_sev = True, "warn"
        sharp_msg = f"画面清晰（清晰度 {sharpness:.1f}）"
    add_check("sharpness", "清晰度", sharp_ok, sharp_sev, sharp_msg)

    # 3) 亮度
    if brightness < 40:
        bright_ok, bright_sev = False, "fail"
        bright_msg = f"画面过暗（平均亮度 {brightness:.0f}），请在明亮均匀光线下重拍"
    elif brightness > 222:
        bright_ok, bright_sev = False, "fail"
        bright_msg = f"画面过曝（平均亮度 {brightness:.0f}），请避开强光直射"
    elif brightness < 65 or brightness > 205:
        bright_ok, bright_sev = False, "warn"
        bright_msg = f"光线偏{'暗' if brightness < 65 else '亮'}（平均亮度 {brightness:.0f}），建议调整光源"
    else:
        bright_ok, bright_sev = True, "warn"
        bright_msg = f"亮度适中（平均亮度 {brightness:.0f}）"
    add_check("brightness", "光线亮度", bright_ok, bright_sev, bright_msg)

    # 4) 对比度
    contrast_ok = contrast >= 12
    add_check(
        "contrast",
        "对比度",
        contrast_ok,
        "warn",
        f"层次清晰（对比度 {contrast:.1f}）" if contrast_ok else f"画面层次偏平（对比度 {contrast:.1f}），建议靠近并避开雾感",
    )

    fail_count = sum(1 for i in issues if i["severity"] == "fail")
    warn_count = sum(1 for i in issues if i["severity"] == "warn")
    if fail_count:
        status = "fail"
    elif warn_count:
        status = "warn"
    else:
        status = "pass"
    passed = status != "fail"
    if status == "pass":
        summary = "照片技术质量合格，可用于 AI 发质观察"
    elif status == "warn":
        summary = "照片可用，但存在可优化项；建议重拍以获得更准确的观察"
    else:
        summary = "照片技术质量未达标，请根据提示重拍后再提交"

    quality: dict[str, Any] = {
        "version": "local-qc-1.0",
        "method": "pillow-laplacian-variance",
        "is_ai_result": False,
        "status": status,
        "passed": passed,
        "summary": summary,
        "checks": checks,
        "issues": issues,
        "metrics": {
            "width": width,
            "height": height,
            "min_side": min_side,
            "sharpness": round(sharpness, 2),
            "brightness": round(brightness, 2),
            "contrast": round(contrast, 2),
            "file_size": len(raw),
        },
        "thresholds": {
            "min_photo_side": settings.min_photo_side,
            "sharpness_fail": settings.sharpness_fail,
            "sharpness_warn": settings.sharpness_warn,
            "brightness_range": [40, 222],
            "contrast_min": 12,
        },
    }

    sanitized = _to_srgb_bytes(img)
    digest = hashlib.sha256(sanitized).hexdigest()
    return SanitizedPhoto(
        data=sanitized,
        width=width,
        height=height,
        sha256=digest,
        size_bytes=len(sanitized),
        quality=quality,
    )
