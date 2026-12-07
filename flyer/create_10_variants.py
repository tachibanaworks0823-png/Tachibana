#!/usr/bin/env python3
"""キャバクラ張り出し用クリスマスオードブル — 派手めデザイン案10種"""

from __future__ import annotations

import math
import random
from pathlib import Path

from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parent
ASSETS = ROOT / "assets"
OUT = ROOT / "variants"
ART = Path("/opt/cursor/artifacts/flyer-variants")
FONT = "/usr/share/fonts/truetype/wqy/wqy-microhei.ttc"

W, H = 1240, 1754

ITEMS_A = [
    ("カプレーゼ", ASSETS / "01-caprese.jpg"),
    ("生ハムとたまごのピッツァ風", ASSETS / "02-prosciutto-egg-pizza.jpg"),
    ("生ハムとクリームチーズ", ASSETS / "03-prosciutto-cream-cheese.jpg"),
]
ITEMS_B = [
    ("海老のカクテル", ASSETS / "04-shrimp-cocktail.jpg"),
    ("ローストビーフ", ASSETS / "05-roast-beef.jpg"),
    ("いちご盛り", ASSETS / "06-strawberry.jpg"),
]


def fnt(size: float) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(FONT, size=int(size), index=0)


def tw(font, text: str) -> tuple[int, int]:
    b = font.getbbox(text)
    return b[2] - b[0], b[3] - b[1]


def cover(path: Path, size: tuple[int, int], *, sat=1.1, con=1.12, bri=1.0) -> Image.Image:
    img = Image.open(path).convert("RGB")
    tw_, th = size
    sw, sh = img.size
    s = max(tw_ / sw, th / sh)
    nw, nh = int(sw * s + 0.5), int(sh * s + 0.5)
    img = img.resize((nw, nh), Image.Resampling.LANCZOS)
    l, t = (nw - tw_) // 2, (nh - th) // 2
    img = img.crop((l, t, l + tw_, t + th))
    img = ImageEnhance.Color(img).enhance(sat)
    img = ImageEnhance.Contrast(img).enhance(con)
    img = ImageEnhance.Brightness(img).enhance(bri)
    return img


def round_paste(base, photo, xy, r=16, ring=None, ring_w=3):
    ph = photo.convert("RGBA")
    mask = Image.new("L", ph.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, ph.size[0] - 1, ph.size[1] - 1), r, fill=255)
    layer = Image.new("RGBA", base.size, (0, 0, 0, 0))
    layer.paste(ph, xy, mask)
    if ring:
        d = ImageDraw.Draw(layer)
        d.rounded_rectangle(
            (xy[0], xy[1], xy[0] + ph.size[0] - 1, xy[1] + ph.size[1] - 1),
            r,
            outline=ring + ((255,) if len(ring) == 3 else ()),
            width=ring_w,
        )
    if base.mode != "RGBA":
        base_rgba = base.convert("RGBA")
        out = Image.alpha_composite(base_rgba, layer)
        base.paste(out.convert(base.mode))
    else:
        base.alpha_composite(layer)


def glow_dots(img: Image.Image, n=80, color=(255, 215, 140), seed=1):
    rng = random.Random(seed)
    g = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(g)
    w, h = img.size
    for _ in range(n):
        x, y = rng.randrange(w), rng.randrange(h)
        r = rng.choice([1, 1, 2, 2, 3, 5, 8])
        a = rng.randrange(40, 180)
        c = color + (a,)
        d.ellipse((x - r, y - r, x + r, y + r), fill=c)
    g = g.filter(ImageFilter.GaussianBlur(1.2))
    return Image.alpha_composite(img.convert("RGBA"), g)


def soft_bokeh(img: Image.Image, n=18, colors=None, seed=7):
    colors = colors or [(255, 80, 120), (255, 200, 80), (120, 200, 255), (255, 255, 255)]
    rng = random.Random(seed)
    g = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(g)
    w, h = img.size
    for _ in range(n):
        r = rng.randrange(30, 120)
        x, y = rng.randrange(-40, w), rng.randrange(-40, h // 2)
        col = colors[rng.randrange(len(colors))]
        d.ellipse((x, y, x + r, y + r), fill=col + (rng.randrange(25, 70),))
    g = g.filter(ImageFilter.GaussianBlur(18))
    return Image.alpha_composite(img.convert("RGBA"), g)


def gradient(size, c1, c2, vertical=True):
    w, h = size
    base = Image.new("RGB", size, c1)
    top = Image.new("RGB", size, c2)
    mask = Image.new("L", size)
    md = ImageDraw.Draw(mask)
    steps = h if vertical else w
    for i in range(steps):
        a = int(255 * (i / max(1, steps - 1)) ** 1.05)
        if vertical:
            md.line([(0, i), (w, i)], fill=a)
        else:
            md.line([(i, 0), (i, h)], fill=a)
    return Image.composite(top, base, mask)


def center(d, text, y, font, fill, x0=0, x1=None):
    if x1 is None:
        x1 = W
    tww, th = tw(font, text)
    d.text((x0 + (x1 - x0 - tww) // 2, y), text, font=font, fill=fill)
    return th


def wrap(text, font, max_w):
    lines, cur = [], ""
    for ch in text:
        trial = cur + ch
        if tw(font, trial)[0] <= max_w:
            cur = trial
        else:
            if cur:
                lines.append(cur)
            cur = ch
    if cur:
        lines.append(cur)
    return lines or [""]


def draw_wrapped(d, text, x, y, font, fill, max_w, align="center"):
    lines = wrap(text, font, max_w)
    lh = int(tw(font, "あ")[1] * 1.25)
    for i, line in enumerate(lines):
        tww, _ = tw(font, line)
        xx = x + (max_w - tww) // 2 if align == "center" else x
        d.text((xx, y + i * lh), line, font=font, fill=fill)
    return len(lines) * lh


def star(d, cx, cy, r, fill):
    pts = []
    for i in range(10):
        ang = math.radians(-90 + i * 36)
        rad = r if i % 2 == 0 else r * 0.45
        pts.append((cx + rad * math.cos(ang), cy + rad * math.sin(ang)))
    d.polygon(pts, fill=fill)


def diamond(d, cx, cy, r, fill):
    d.polygon([(cx, cy - r), (cx + r, cy), (cx, cy + r), (cx - r, cy)], fill=fill)


def label_badge(d, x, y, text, font, fg, bg, pad=10):
    tww, th = tw(font, text)
    d.rounded_rectangle((x, y, x + tww + pad * 2, y + th + pad), 10, fill=bg)
    d.text((x + pad, y + pad // 2), text, font=font, fill=fg)
    return tww + pad * 2, th + pad


# ===================== 10 DESIGNS =====================


def v01_night_glam():
    """黒×金×赤の夜向けゴージャス（余白少なめ）"""
    img = gradient((W, H), (8, 4, 10), (40, 8, 18))
    img = soft_bokeh(img, 22, [(255, 60, 90), (255, 200, 100), (255, 255, 255)], 11)
    img = glow_dots(img, 120, (255, 220, 150), 3).convert("RGB")
    d = ImageDraw.Draw(img)

    for i in range(6):
        star(d, 80 + i * 200, 70, 10 + (i % 3) * 3, (255, 215, 120))
    center(d, "★ CHRISTMAS LIMITED ★", 95, fnt(22), (255, 215, 120))
    center(d, "特別オードブル", 140, fnt(64), (255, 250, 245))
    center(d, "キャバクラ店内　今夜限定", 220, fnt(24), (255, 170, 180))

    # price ribbons full width
    def course(y, price, items, accent):
        d.rectangle((0, y, W, y + 70), fill=accent)
        center(d, f"{price} コース　全3品", y + 16, fnt(36), (255, 255, 255))
        yy = y + 90
        for i, (name, path) in enumerate(items):
            ph = cover(path, (360, 300))
            x = 40 + i * 390
            # gold frame shadow
            d.rectangle((x + 6, yy + 6, x + 366, yy + 306), fill=(0, 0, 0))
            img.paste(ph, (x, yy))
            d.rectangle((x, yy, x + 360, yy + 300), outline=(255, 215, 120), width=3)
            d.rectangle((x, yy + 300, x + 360, yy + 360), fill=(20, 8, 12))
            draw_wrapped(d, name, x + 8, yy + 312, fnt(22), (255, 240, 230), 344)

    course(270, "¥2,000", ITEMS_A, (170, 20, 50))
    course(750, "¥3,000", ITEMS_B, (120, 20, 40))
    d = ImageDraw.Draw(img)
    d.rectangle((0, H - 90, W, H), fill=(255, 215, 120))
    center(d, "数量限定　／　なくなり次第終了　／　写真はイメージ", H - 60, fnt(22), (40, 20, 10))
    return img


def v02_pink_cabaret():
    """ホットピンク×黒のキャバクラ感"""
    img = gradient((W, H), (20, 0, 30), (80, 0, 50))
    img = soft_bokeh(img, 26, [(255, 40, 140), (255, 120, 200), (255, 255, 255)], 5)
    img = glow_dots(img, 100, (255, 150, 220), 9).convert("RGB")
    d = ImageDraw.Draw(img)

    d.rounded_rectangle((50, 50, W - 50, 250), 30, outline=(255, 60, 160), width=4)
    center(d, "NIGHT & CHRISTMAS", 75, fnt(22), (255, 160, 210))
    center(d, "特別オードブル", 120, fnt(58), (255, 255, 255))
    center(d, "店内限定メニュー", 200, fnt(26), (255, 200, 230))

    y = 290
    for price, items, col in (("¥2,000", ITEMS_A, (255, 40, 140)), ("¥3,000", ITEMS_B, (255, 200, 60))):
        d.rounded_rectangle((40, y, W - 40, y + 680), 24, outline=col, width=4)
        label_badge(d, 70, y + 24, price, fnt(40), (20, 0, 20), col, pad=14)
        d.text((280, y + 40), "SET MENU", font=fnt(24), fill=(255, 230, 245))
        for i, (name, path) in enumerate(items):
            ph = cover(path, (350, 350), sat=1.15)
            x = 70 + i * 375
            round_paste(img, ph, (x, y + 110), 20, ring=col, ring_w=3)
            d = ImageDraw.Draw(img)
            draw_wrapped(d, name, x, y + 480, fnt(22), (255, 255, 255), 350)
        y += 710
    return img


def v03_gold_black_luxury():
    """金箔ラグジュアリー密配置"""
    img = Image.new("RGB", (W, H), (12, 12, 14))
    d = ImageDraw.Draw(img)
    gold = (212, 175, 95)
    # ornate corners
    for ox, oy, sx, sy in ((40, 40, 1, 1), (W - 40, 40, -1, 1), (40, H - 40, 1, -1), (W - 40, H - 40, -1, -1)):
        d.line([(ox, oy), (ox + 80 * sx, oy)], fill=gold, width=2)
        d.line([(ox, oy), (ox, oy + 80 * sy)], fill=gold, width=2)
        diamond(d, ox + 20 * sx, oy + 20 * sy, 8, gold)

    center(d, "PREMIUM X'MAS", 70, fnt(20), gold)
    center(d, "クリスマス限定", 110, fnt(36), (240, 240, 240))
    center(d, "特別オードブル", 165, fnt(56), gold)
    d.line((W // 2 - 120, 245, W // 2 + 120, 245), fill=gold, width=2)

    # overlapping large photos with price chips
    layouts = [
        (40, 280, 580, 420, ITEMS_A[0], "¥2,000"),
        (640, 280, 560, 300, ITEMS_A[1], "¥2,000"),
        (640, 600, 560, 280, ITEMS_A[2], "¥2,000"),
        (40, 740, 580, 360, ITEMS_B[0], "¥3,000"),
        (640, 920, 560, 320, ITEMS_B[1], "¥3,000"),
        (40, 1140, 580, 420, ITEMS_B[2], "¥3,000"),
    ]
    for x, y, w, h, (name, path), price in layouts:
        ph = cover(path, (w, h), sat=0.95, con=1.15)
        img.paste(ph, (x, y))
        d.rectangle((x, y, x + w, y + h), outline=gold, width=2)
        # caption bar
        d.rectangle((x, y + h - 70, x + w, y + h), fill=(0, 0, 0, ))
        overlay = Image.new("RGBA", (w, 70), (0, 0, 0, 200))
        img.paste(Image.alpha_composite(ph.crop((0, h - 70, w, h)).convert("RGBA"), overlay).convert("RGB"), (x, y + h - 70))
        d = ImageDraw.Draw(img)
        d.text((x + 16, y + h - 55), f"{price}  {name}", font=fnt(22), fill=(255, 240, 210))

    d.rectangle((40, 1600, W - 40, 1700), outline=gold, width=2)
    center(d, "店内限定　・　数量限定　・　なくなり次第終了", 1630, fnt(24), gold)
    return img


def v04_red_carpet():
    """深紅カーペット全面＋写真帯"""
    img = gradient((W, H), (90, 0, 20), (30, 0, 10))
    img = glow_dots(img, 90, (255, 200, 120), 4).convert("RGB")
    d = ImageDraw.Draw(img)

    d.rectangle((0, 0, W, 220), fill=(15, 0, 5))
    center(d, "Merry Christmas", 40, fnt(24), (255, 200, 120))
    center(d, "特別オードブル", 85, fnt(60), (255, 255, 255))
    center(d, "選べる２つのパーティーコース", 165, fnt(24), (255, 180, 190))

    # zigzag big photos
    y = 250
    for idx, ((name, path), price) in enumerate(
        list(zip(ITEMS_A, ["¥2,000"] * 3)) + list(zip(ITEMS_B, ["¥3,000"] * 3))
    ):
        ph = cover(path, (700, 220), sat=1.12)
        if idx % 2 == 0:
            x = 40
            tx = 760
        else:
            x = W - 740
            tx = 40
        img.paste(ph, (x, y))
        d.rectangle((x, y, x + 700, y + 220), outline=(255, 215, 120), width=2)
        d.text((tx, y + 50), price, font=fnt(28), fill=(255, 215, 120))
        draw_wrapped(d, name, tx, y + 100, fnt(26), (255, 255, 255), 420, align="left")
        y += 230

    d.rectangle((0, H - 70, W, H), fill=(255, 215, 120))
    center(d, "キャバクラ店内限定メニュー", H - 48, fnt(24), (40, 0, 10))
    return img


def v05_ice_white_xmas():
    """白基調の華やかクリスマス（夜店でも映える赤金）"""
    img = Image.new("RGB", (W, H), (250, 248, 252))
    d = ImageDraw.Draw(img)
    # confetti
    rng = random.Random(21)
    for _ in range(200):
        x, y = rng.randrange(W), rng.randrange(H)
        col = rng.choice([(200, 30, 50), (220, 180, 80), (30, 120, 70), (220, 220, 230)])
        d.rectangle((x, y, x + rng.randrange(4, 12), y + rng.randrange(3, 8)), fill=col)

    d.rectangle((40, 40, W - 40, H - 40), outline=(180, 30, 50), width=6)
    d.rectangle((55, 55, W - 55, H - 55), outline=(212, 175, 95), width=2)

    center(d, "CHRISTMAS PARTY", 80, fnt(22), (180, 30, 50))
    center(d, "特別オードブル", 120, fnt(58), (30, 20, 25))
    center(d, "店内だけの贅沢プレート", 200, fnt(24), (120, 90, 70))

    # two stacked feature rows with big photos
    y = 260
    for price, items, banner in (("¥2,000 コース", ITEMS_A, (180, 30, 50)), ("¥3,000 コース", ITEMS_B, (30, 90, 55))):
        d.rounded_rectangle((80, y, W - 80, y + 64), 32, fill=banner)
        center(d, price, y + 14, fnt(34), (255, 255, 255))
        y += 90
        for i, (name, path) in enumerate(items):
            ph = cover(path, (340, 280), sat=1.08)
            x = 90 + i * 360
            d.rectangle((x + 5, y + 5, x + 345, y + 285), fill=(220, 210, 215))
            img.paste(ph, (x, y))
            d.rectangle((x, y, x + 340, y + 280), outline=(212, 175, 95), width=3)
            draw_wrapped(d, name, x, y + 295, fnt(22), (40, 30, 35), 340)
        y += 420
    center(d, "数量限定　なくなり次第終了", H - 90, fnt(20), (120, 80, 80))
    return img


def v06_neon_board():
    """ネオン看板風・最大インパクト"""
    img = Image.new("RGB", (W, H), (5, 5, 15))
    # neon glow layers
    glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    for r, a in ((400, 50), (250, 80), (120, 110)):
        gd.ellipse((W // 2 - r, 40, W // 2 + r, 280), fill=(255, 20, 120, a))
    img = Image.alpha_composite(img.convert("RGBA"), glow.filter(ImageFilter.GaussianBlur(30))).convert("RGB")
    img = glow_dots(img, 140, (120, 220, 255), 8).convert("RGB")
    d = ImageDraw.Draw(img)

    # neon title
    for ox, oy, col in ((0, 0, (80, 0, 40)), (0, -2, (255, 40, 140)), (0, 0, (255, 180, 220))):
        center(d, "X'MAS", 70 + oy, fnt(72), col)
    center(d, "オードブル", 160, fnt(52), (80, 240, 255))
    center(d, "キャバクラ限定　今夜だけ", 240, fnt(24), (200, 200, 255))

    y = 300
    for price, items, neon in (("2,000yen", ITEMS_A, (255, 40, 140)), ("3,000yen", ITEMS_B, (80, 240, 255))):
        d.rounded_rectangle((35, y, W - 35, y + 680), 20, outline=neon, width=5)
        # inner glow fake
        d.rounded_rectangle((45, y + 10, W - 45, y + 670), 16, outline=neon + (0,), width=1)
        center(d, price, y + 25, fnt(48), neon)
        for i, (name, path) in enumerate(items):
            ph = cover(path, (360, 360), sat=1.2, con=1.2)
            x = 55 + i * 385
            # neon frame
            d.rectangle((x - 4, y + 100 - 4, x + 364, y + 464), outline=neon, width=3)
            img.paste(ph, (x, y + 100))
            d = ImageDraw.Draw(img)
            draw_wrapped(d, name, x, y + 480, fnt(22), (255, 255, 255), 360)
        y += 710
    return img


def v07_magazine_dark():
    """ダークマガジン・全面写真主導"""
    # background collage muted
    bg = Image.new("RGB", (W, H), (20, 20, 20))
    collage = cover(ASSETS / "04-shrimp-cocktail.jpg", (W, H), sat=0.7, bri=0.35, con=1.2)
    bg = Image.blend(bg, collage, 0.55)
    d = ImageDraw.Draw(bg)

    panel = Image.new("RGBA", (W - 80, H - 80), (10, 10, 12, 210))
    bg.paste(Image.alpha_composite(bg.crop((40, 40, W - 40, H - 40)).convert("RGBA"), panel).convert("RGB"), (40, 40))
    # simpler: dark rect
    overlay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(overlay).rectangle((40, 40, W - 40, H - 40), fill=(8, 8, 10, 200))
    img = Image.alpha_composite(bg.convert("RGBA"), overlay).convert("RGB")
    d = ImageDraw.Draw(img)

    d.text((80, 80), "SPECIAL", font=fnt(22), fill=(220, 180, 90))
    d.text((80, 120), "クリスマスの", font=fnt(36), fill=(230, 230, 230))
    d.text((80, 175), "特別オードブル", font=fnt(52), fill=(255, 255, 255))

    # asymmetric mosaic
    blocks = [
        (80, 280, 700, 420, ITEMS_B[1], "¥3,000"),
        (800, 280, 360, 200, ITEMS_A[0], "¥2,000"),
        (800, 500, 360, 200, ITEMS_A[1], "¥2,000"),
        (80, 720, 360, 360, ITEMS_A[2], "¥2,000"),
        (460, 720, 700, 360, ITEMS_B[0], "¥3,000"),
        (80, 1110, 1080, 420, ITEMS_B[2], "¥3,000"),
    ]
    for x, y, w, h, (name, path), price in blocks:
        ph = cover(path, (w, h), sat=1.1, con=1.15)
        # bottom gradient text
        ph_rgba = ph.convert("RGBA")
        g = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        gd = ImageDraw.Draw(g)
        for i in range(100):
            gd.line([(0, h - 1 - i), (w, h - 1 - i)], fill=(0, 0, 0, int(210 * i / 100)))
        ph = Image.alpha_composite(ph_rgba, g).convert("RGB")
        img.paste(ph, (x, y))
        d = ImageDraw.Draw(img)
        d.text((x + 20, y + h - 70), price, font=fnt(20), fill=(255, 210, 120))
        d.text((x + 20, y + h - 42), name, font=fnt(26), fill=(255, 255, 255))

    d.text((80, 1580), "¥2,000 コース ／ ¥3,000 コース", font=fnt(28), fill=(255, 215, 120))
    d.text((80, 1630), "店内限定　数量限定", font=fnt(22), fill=(180, 180, 180))
    return img


def v08_hostess_menu():
    """ホスト/キャバ店内メニューボード風"""
    img = gradient((W, H), (25, 10, 20), (55, 15, 30))
    img = soft_bokeh(img, 16, [(255, 100, 140), (255, 200, 100)], 2).convert("RGB")
    d = ImageDraw.Draw(img)

    # top brand bar
    d.rectangle((0, 0, W, 160), fill=(255, 215, 120))
    center(d, "CHRISTMAS SPECIAL MENU", 35, fnt(22), (60, 30, 10))
    center(d, "特別オードブル", 75, fnt(48), (40, 15, 10))

    # list style with circular photos
    y = 200
    d.text((60, y), "▼ ¥2,000 コース", font=fnt(34), fill=(255, 215, 120))
    y += 70
    for name, path in ITEMS_A:
        ph = cover(path, (200, 200), sat=1.12)
        # circle
        mask = Image.new("L", (200, 200), 0)
        ImageDraw.Draw(mask).ellipse((0, 0, 199, 199), fill=255)
        circ = Image.new("RGBA", (200, 200), (0, 0, 0, 0))
        circ.paste(ph, (0, 0), mask)
        ring = Image.new("RGBA", img.size, (0, 0, 0, 0))
        ring.paste(circ, (60, y), circ)
        ImageDraw.Draw(ring).ellipse((56, y - 4, 264, y + 204), outline=(255, 215, 120, 255), width=4)
        img = Image.alpha_composite(img.convert("RGBA"), ring).convert("RGB")
        d = ImageDraw.Draw(img)
        d.text((300, y + 50), name, font=fnt(32), fill=(255, 245, 240))
        d.text((300, y + 110), "¥2,000 セット品", font=fnt(20), fill=(255, 180, 190))
        # divider
        d.line((300, y + 190, W - 60, y + 190), fill=(100, 50, 60), width=2)
        y += 220

    d.text((60, y + 10), "▼ ¥3,000 コース", font=fnt(34), fill=(255, 215, 120))
    y += 80
    for name, path in ITEMS_B:
        ph = cover(path, (200, 200), sat=1.12)
        mask = Image.new("L", (200, 200), 0)
        ImageDraw.Draw(mask).ellipse((0, 0, 199, 199), fill=255)
        circ = Image.new("RGBA", (200, 200), (0, 0, 0, 0))
        circ.paste(ph, (0, 0), mask)
        ring = Image.new("RGBA", img.size, (0, 0, 0, 0))
        ring.paste(circ, (60, y), circ)
        ImageDraw.Draw(ring).ellipse((56, y - 4, 264, y + 204), outline=(255, 120, 150, 255), width=4)
        img = Image.alpha_composite(img.convert("RGBA"), ring).convert("RGB")
        d = ImageDraw.Draw(img)
        d.text((300, y + 50), name, font=fnt(32), fill=(255, 245, 240))
        d.text((300, y + 110), "¥3,000 セット品", font=fnt(20), fill=(255, 180, 190))
        d.line((300, y + 190, W - 60, y + 190), fill=(100, 50, 60), width=2)
        y += 220
    return img


def v09_split_fire_ice():
    """左ホット／右クールの対比分割"""
    left = gradient((W // 2, H), (120, 10, 20), (40, 0, 10))
    right = gradient((W // 2, H), (10, 20, 50), (5, 8, 20))
    img = Image.new("RGB", (W, H))
    img.paste(left, (0, 0))
    img.paste(right, (W // 2, 0))
    img = glow_dots(img, 70, (255, 220, 150), 12)
    img = glow_dots(img, 50, (120, 200, 255), 13).convert("RGB")
    d = ImageDraw.Draw(img)

    # center banner
    d.rectangle((0, 0, W, 180), fill=(0, 0, 0))
    center(d, "クリスマス限定　特別オードブル", 55, fnt(40), (255, 255, 255))
    center(d, "キャバクラ店内メニュー", 120, fnt(24), (255, 215, 120))

    # left 2000
    center(d, "¥2,000", 220, fnt(52), (255, 220, 150), 0, W // 2)
    center(d, "COURSE", 290, fnt(20), (255, 180, 180), 0, W // 2)
    y = 340
    for name, path in ITEMS_A:
        ph = cover(path, (520, 300), sat=1.15)
        img.paste(ph, (50, y))
        d.rectangle((50, y, 570, y + 300), outline=(255, 200, 100), width=3)
        draw_wrapped(d, name, 50, y + 310, fnt(22), (255, 245, 240), 520)
        y += 400

    # right 3000
    center(d, "¥3,000", 220, fnt(52), (150, 220, 255), W // 2, W)
    center(d, "COURSE", 290, fnt(20), (160, 200, 255), W // 2, W)
    y = 340
    for name, path in ITEMS_B:
        ph = cover(path, (520, 300), sat=1.1, bri=1.05)
        img.paste(ph, (W // 2 + 50, y))
        d.rectangle((W // 2 + 50, y, W - 50, y + 300), outline=(120, 200, 255), width=3)
        draw_wrapped(d, name, W // 2 + 50, y + 310, fnt(22), (230, 240, 255), 520)
        y += 400

    d.rectangle((0, H - 60, W, H), fill=(255, 215, 120))
    center(d, "数量限定　なくなり次第終了", H - 42, fnt(22), (30, 10, 10))
    return img


def v10_sparkle_poster():
    """キラキラ全面ポスター・価格超大"""
    img = gradient((W, H), (15, 0, 25), (70, 0, 35))
    img = soft_bokeh(img, 30, [(255, 50, 120), (255, 200, 80), (255, 255, 255), (180, 100, 255)], 99)
    img = glow_dots(img, 160, (255, 230, 160), 77).convert("RGB")
    d = ImageDraw.Draw(img)

    for i in range(8):
        star(d, 70 + i * 150, 55, 12, (255, 220, 100))

    center(d, "今夜だけの", 90, fnt(28), (255, 200, 220))
    center(d, "特別オードブル", 140, fnt(60), (255, 255, 255))

    # giant prices side by side
    d.rounded_rectangle((40, 240, 600, 420), 24, fill=(255, 40, 120))
    d.rounded_rectangle((640, 240, 1200, 420), 24, fill=(255, 200, 60))
    center(d, "¥2,000", 280, fnt(64), (255, 255, 255), 40, 600)
    center(d, "コース", 360, fnt(28), (255, 230, 240), 40, 600)
    center(d, "¥3,000", 280, fnt(64), (40, 20, 10), 640, 1200)
    center(d, "コース", 360, fnt(28), (80, 40, 10), 640, 1200)

    # 3+3 grid dense
    y = 460
    for items, ring in ((ITEMS_A, (255, 80, 140)), (ITEMS_B, (255, 210, 80))):
        for i, (name, path) in enumerate(items):
            ph = cover(path, (360, 320), sat=1.18, con=1.15)
            x = 40 + i * 390
            d.rectangle((x - 2, y - 2, x + 362, y + 322), outline=ring, width=4)
            img.paste(ph, (x, y))
            d.rectangle((x, y + 320, x + 360, y + 390), fill=(0, 0, 0))
            draw_wrapped(d, name, x + 6, y + 335, fnt(22), (255, 255, 255), 348)
        y += 520

    d.rectangle((0, H - 80, W, H), fill=(0, 0, 0))
    center(d, "★ キャバクラ店内限定 ★ なくなり次第終了 ★", H - 52, fnt(24), (255, 215, 120))
    return img


VARIANTS = [
    ("01_night_glam", "ナイトグラム（黒金赤）", v01_night_glam),
    ("02_pink_cabaret", "ピンクキャバ", v02_pink_cabaret),
    ("03_gold_luxury", "ゴールドラグジュアリー", v03_gold_black_luxury),
    ("04_red_carpet", "レッドカーペット", v04_red_carpet),
    ("05_ice_white", "ホワイトクリスマス", v05_ice_white_xmas),
    ("06_neon_board", "ネオン看板", v06_neon_board),
    ("07_magazine_dark", "ダークマガジン", v07_magazine_dark),
    ("08_hostess_menu", "店内メニューボード", v08_hostess_menu),
    ("09_fire_ice", "ファイア＆アイス分割", v09_split_fire_ice),
    ("10_sparkle", "キラキラポスター", v10_sparkle_poster),
]


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    ART.mkdir(parents=True, exist_ok=True)
    # clean old
    for p in OUT.glob("*.png"):
        p.unlink()
    for p in ART.glob("*.png"):
        p.unlink()

    thumbs = []
    for key, label, fn in VARIANTS:
        print("building", key)
        im = fn()
        im.save(OUT / f"{key}.png", "PNG", optimize=True)
        small = im.resize((496, 702), Image.Resampling.LANCZOS)
        small.save(ART / f"{key}.png", "PNG", optimize=True)
        thumb = im.resize((260, 368), Image.Resampling.LANCZOS)
        canvas = Image.new("RGB", (260, 410), (15, 15, 18))
        canvas.paste(thumb, (0, 0))
        td = ImageDraw.Draw(canvas)
        td.text((8, 378), f"{key[:2]} {label}", font=fnt(15), fill=(240, 240, 240))
        thumbs.append(canvas)
        print(" ", label)

    sheet = Image.new("RGB", (20 + 260 * 5, 20 + 410 * 2), (10, 10, 12))
    for i, t in enumerate(thumbs):
        r, c = divmod(i, 5)
        sheet.paste(t, (20 + c * 260, 20 + r * 410))
    sheet.save(ART / "contact_sheet.png", "PNG")
    sheet.save(OUT / "contact_sheet.png", "PNG")
    print("done", ART)


if __name__ == "__main__":
    main()
