"""合并后视觉一致性核查：硬编码色值 / 字号阶梯 / 圆角 / 阴影 / 图标有效性。

只做统计与比对，不修改任何文件。
用法：python -I -X utf8 scripts/ui_consistency_check.py [--json]
"""
from __future__ import annotations

import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# tokens.json 已定义的色值（含数据文件里允许的语义色）
TOKENS = {
    "#EF627D", "#C84262", "#F59B82", "#F3B84B",
    "#FFF9F5", "#FFFFFF", "#292421", "#716963", "#8D837C", "#F0E8E3",
    "#398F71", "#AA6B12", "#C93D4F",
    "#FDECEF", "#FFF6E3", "#7C5206", "#FDEECC", "#F7F2EF", "#22130C", "#9A681C",
    "#F7A6B4", "#FFE9EC", "#FFDCCB", "#FFF7E3", "#FDECC8",
    "#25211F", "#F6F3F1",
}
ALLOWED_FONT_SIZES = {11, 12, 14, 15, 17, 20, 26, 34}
ALLOWED_RADII = {8, 12, 16, 24, 999}

TARGETS = [
    ("client-pages", "apps/client/src/pages"),
    ("client-components", "apps/client/src/components"),
    ("client-styles", "apps/client/src/styles"),
    ("web-views", "apps/web/src/views"),
    ("web-components", "apps/web/src/components"),
    ("web-styles", "apps/web/src/styles"),
]

HEX = re.compile(r"#[0-9A-Fa-f]{6}\b")
FONT = re.compile(r"font-size:\s*([0-9.]+)px")
RADIUS = re.compile(r"border-radius:\s*([0-9.]+)px")
ICON = re.compile(r'<uni-icons[^>]*\btype="([a-z0-9-]+)"')


def walk_files(base: str):
    for dirpath, _, files in os.walk(os.path.join(ROOT, base)):
        for name in files:
            if name.endswith((".vue", ".scss", ".css", ".ts")):
                yield os.path.join(dirpath, name)


def load_icon_glyphs() -> set[str]:
    css = os.path.join(
        ROOT, "apps/client/node_modules/@dcloudio/uni-ui/lib/uni-icons/uniicons.css"
    )
    if not os.path.exists(css):
        return set()
    with open(css, encoding="utf-8") as fh:
        return set(re.findall(r"uniui-([a-z0-9-]+):", fh.read()))


def main() -> int:
    glyphs = load_icon_glyphs()
    report: dict = {"groups": {}, "problems": []}

    for label, base in TARGETS:
        if not os.path.isdir(os.path.join(ROOT, base)):
            continue
        bad_hex: dict[str, list[str]] = {}
        bad_font: dict[str, list[str]] = {}
        bad_radius: dict[str, list[str]] = {}
        for path in walk_files(base):
            rel = os.path.relpath(path, ROOT).replace("\\", "/")
            with open(path, encoding="utf-8", errors="replace") as fh:
                text = fh.read()
            for value in HEX.findall(text):
                if value.upper() not in TOKENS:
                    bad_hex.setdefault(value.upper(), []).append(rel)
            for value in FONT.findall(text):
                num = float(value)
                if not any(abs(num - ok) < 0.01 for ok in ALLOWED_FONT_SIZES):
                    bad_font.setdefault(value, []).append(rel)
            for value in RADIUS.findall(text):
                num = float(value)
                if not any(abs(num - ok) < 0.01 for ok in ALLOWED_RADII):
                    bad_radius.setdefault(value, []).append(rel)

        report["groups"][label] = {
            "non_token_hex": {k: len(v) for k, v in sorted(bad_hex.items(), key=lambda kv: -len(kv[1]))},
            "off_ladder_font_size": {k: len(v) for k, v in sorted(bad_font.items(), key=lambda kv: -len(kv[1]))},
            "off_scale_radius": {k: len(v) for k, v in sorted(bad_radius.items(), key=lambda kv: -len(kv[1]))},
        }
        for kind, bucket in (
            ("硬编码色值", bad_hex),
            ("非阶梯字号", bad_font),
            ("非标圆角", bad_radius),
        ):
            for value, paths in bucket.items():
                report["problems"].append(
                    {
                        "group": label,
                        "kind": kind,
                        "value": value,
                        "count": len(paths),
                        "files": sorted(set(paths))[:5],
                    }
                )

    # 图标有效性（仅小程序端）
    if glyphs:
        bad_icons: dict[str, list[str]] = {}
        for path in walk_files("apps/client/src"):
            rel = os.path.relpath(path, ROOT).replace("\\", "/")
            with open(path, encoding="utf-8", errors="replace") as fh:
                text = fh.read()
            for icon in ICON.findall(text):
                if icon == "icon":  # 动态 prop（HbButton 的 :type），跳过
                    continue
                if icon not in glyphs:
                    bad_icons.setdefault(icon, []).append(rel)
        report["invalid_icons"] = {k: sorted(set(v)) for k, v in bad_icons.items()}
    else:
        report["invalid_icons"] = {"__skipped__": ["uni-icons 字库未安装，无法校验"]}

    if "--json" in sys.argv:
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return 0

    total = 0
    for label, data in report["groups"].items():
        n = (
            sum(data["non_token_hex"].values())
            + sum(data["off_ladder_font_size"].values())
            + sum(data["off_scale_radius"].values())
        )
        total += n
        print(f"== {label}: {n} 处偏离")
        if data["non_token_hex"]:
            print("   非令牌色值:", dict(list(data["non_token_hex"].items())[:8]))
        if data["off_ladder_font_size"]:
            print("   非阶梯字号:", dict(list(data["off_ladder_font_size"].items())[:8]))
        if data["off_scale_radius"]:
            print("   非标圆角:", dict(list(data["off_scale_radius"].items())[:8]))
    print()
    print("无效图标:", report["invalid_icons"] or "无")
    print(f"合计偏离 {total} 处")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
