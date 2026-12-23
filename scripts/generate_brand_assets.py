"""生成发小蜜原创小蜜蜂品牌 PNG 素材（透明版与头像版）。

用法：services/api/.venv/Scripts/python.exe scripts/generate_brand_assets.py
输出：apps/client/src/static/brand/bee.png、bee-avatar.png，apps/admin/public/brand/*.png
"""
from __future__ import annotations

import math
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parents[1]
S = 1024  # 超采样画布，最终缩放为 512
OUT_SIZE = 512

HONEY = (243, 184, 75, 255)
HONEY_LIGHT = (252, 208, 108, 255)
HONEY_DEEP = (224, 154, 44, 255)
BROWN = (62, 45, 35, 255)
BLUSH = (239, 98, 125, 110)
WING = (255, 255, 255, 210)
WING_EDGE = (255, 214, 198, 255)


def ellipse(draw, box, fill=None, outline=None, width=1):
    draw.ellipse(box, fill=fill, outline=outline, width=width)


def draw_bee(avatar: bool) -> Image.Image:
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img, "RGBA")

    if avatar:
        # 蜜桃奶油圆形底
        bg = Image.new("RGBA", (S, S), (0, 0, 0, 0))
        bd = ImageDraw.Draw(bg)
        for i in range(200, 0, -1):
            t = i / 200
            color = (
                int(255 + (255 - 255) * t),
                int(240 + (222 - 240) * t),
                int(232 + (205 - 232) * t),
                255,
            )
            r = 470 * (1 - t * 0.02)
            bd.ellipse((512 - r, 512 - r, 512 + r, 512 + r), fill=color)
        mask = Image.new("L", (S, S), 0)
        ImageDraw.Draw(mask).ellipse((36, 36, 988, 988), fill=255)
        img.paste(bg, (0, 0), mask)
        d = ImageDraw.Draw(img, "RGBA")

    # 翅膀（在身体后侧）
    wings = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    wd = ImageDraw.Draw(wings, "RGBA")
    wd.ellipse((250, 330, 500, 610), fill=WING, outline=WING_EDGE, width=10)
    wd.ellipse((524, 330, 774, 610), fill=WING, outline=WING_EDGE, width=10)
    wd.arc((286, 380, 464, 560), start=200, end=320, fill=(255, 226, 214, 220), width=12)
    wd.arc((560, 380, 738, 560), start=220, end=340, fill=(255, 226, 214, 220), width=12)
    img = Image.alpha_composite(img, wings)
    d = ImageDraw.Draw(img, "RGBA")

    # 身体
    body_box = (342, 500, 682, 878)
    body_layer = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    bdraw = ImageDraw.Draw(body_layer, "RGBA")
    bdraw.ellipse(body_box, fill=HONEY)
    # 身体高光
    bdraw.ellipse((392, 542, 520, 720), fill=HONEY_LIGHT)
    # 条纹（裁剪到身体椭圆内）
    for y, h in ((586, 64), (694, 70), (806, 64)):
        bdraw.rounded_rectangle((330, y, 700, y + h), radius=h // 2, fill=BROWN)
    mask = Image.new("L", (S, S), 0)
    ImageDraw.Draw(mask).ellipse(body_box, fill=255)
    body_layer.putalpha(Image.composite(body_layer.getchannel("A"), Image.new("L", (S, S), 0), mask))
    img = Image.alpha_composite(img, body_layer)
    d = ImageDraw.Draw(img, "RGBA")
    # 身体外描边
    ellipse(d, body_box, outline=BROWN, width=14)

    # 小尾针
    d.polygon([(494, 860), (530, 860), (512, 926)], fill=BROWN)

    # 触角
    for side in (-1, 1):
        cx = 512 + side * 150
        d.line([(512 + side * 88, 396), (cx, 296), (cx + side * 26, 250)], fill=BROWN, width=18, joint="curve")
        r = 26
        x0, y0 = cx + side * 26, 244
        ellipse(d, (x0 - r, y0 - r, x0 + r, y0 + r), fill=HONEY, outline=BROWN, width=10)

    # 头部
    head_box = (328, 246, 696, 610)
    ellipse(d, head_box, fill=HONEY_LIGHT, outline=BROWN, width=14)
    # 脸颊
    ellipse(d, (372, 444, 462, 506), fill=BLUSH)
    ellipse(d, (562, 444, 652, 506), fill=BLUSH)
    # 眼睛（弯弯笑眼）
    d.arc((418, 396, 486, 466), start=200, end=340, fill=BROWN, width=22)
    d.arc((538, 396, 606, 466), start=200, end=340, fill=BROWN, width=22)
    # 小微笑
    d.arc((470, 440, 554, 520), start=20, end=160, fill=BROWN, width=16)
    # 额头小高光
    ellipse(d, (424, 300, 486, 344), fill=(255, 235, 181, 235))

    if avatar:
        pass
    else:
        # 透明素材增加柔和投影，避免在白底上发飘
        shadow = Image.new("RGBA", (S, S), (0, 0, 0, 0))
        ImageDraw.Draw(shadow).ellipse((352, 862, 672, 930), fill=(200, 66, 98, 46))
        shadow = shadow.filter(ImageFilter.GaussianBlur(18))
        img = Image.alpha_composite(shadow, img)

    return img.resize((OUT_SIZE, OUT_SIZE), Image.LANCZOS)


def main() -> None:
    targets = [
        ROOT / "apps" / "client" / "src" / "static" / "brand",
        ROOT / "apps" / "admin" / "public" / "brand",
    ]
    for target in targets:
        target.mkdir(parents=True, exist_ok=True)
        draw_bee(False).save(target / "bee.png")
        draw_bee(True).save(target / "bee-avatar.png")
        print("generated", target)


if __name__ == "__main__":
    main()
