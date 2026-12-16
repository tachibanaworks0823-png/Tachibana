#!/usr/bin/env python3
"""ガールズラウンジのフライヤー見本を10種つくる。

入れる情報は指定のあったものだけ。
日程は 2026-12-24（木）・25（金）・26（土）。オードブルあり。
"""

from __future__ import annotations

import math
import random
import time
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas as pdfcanvas

DPI = 200
W = round(210 * DPI / 25.4)
H = round(297 * DPI / 25.4)
REF_W = 1654

FONT_DIR = Path("/tmp/flyer-fonts")
OUT_DIR = Path(__file__).resolve().parent / "flyers"

DATES = (
    ("12.24", "木", "THU"),
    ("12.25", "金", "FRI"),
    ("12.26", "土", "SAT"),
)

METAL = (
    (0.00, (132, 96, 46)),
    (0.32, (236, 214, 158)),
    (0.50, (168, 128, 64)),
    (0.70, (250, 240, 210)),
    (1.00, (146, 108, 52)),
)

_FONTS: dict[tuple[str, int], ImageFont.FreeTypeFont] = {}
FONT_FILES = {
    "mincho": "shippori-500.ttf",
    "mincho_b": "shippori-700.ttf",
    "mincho_black": "shippori-800.ttf",
    "gothic": "gothic-500.ttf",
    "gothic_b": "gothic-700.ttf",
    "gothic_black": "gothic-900.ttf",
    "serif": "cormorant-500.ttf",
    "serif_b": "cormorant-600.ttf",
    "serif_i": "cormorant-italic.ttf",
    "cinzel": "cinzel-500.ttf",
    "cinzel_b": "cinzel-700.ttf",
    "script": "vibes.ttf",
}


def u(n: float) -> int:
    return max(1, int(round(n * W / REF_W)))


def font(key: str, size: int) -> ImageFont.FreeTypeFont:
    size = max(8, int(size))
    cache_key = (key, size)
    if cache_key not in _FONTS:
        _FONTS[cache_key] = ImageFont.truetype(str(FONT_DIR / FONT_FILES[key]), size)
    return _FONTS[cache_key]


def mix(c1, c2, t: float):
    return tuple(int(a + (b - a) * t) for a, b in zip(c1, c2))


def vgradient(w: int, h: int, stops) -> Image.Image:
    stops = sorted(stops, key=lambda s: s[0])
    col = Image.new("RGB", (1, max(1, h)))
    px = col.load()
    for y in range(col.height):
        t = 0 if col.height == 1 else y / (col.height - 1)
        color = stops[-1][1]
        for (p0, c0), (p1, c1) in zip(stops, stops[1:]):
            if p0 <= t <= p1:
                u_t = 0 if p1 == p0 else (t - p0) / (p1 - p0)
                color = mix(c0, c1, u_t)
                break
        else:
            if t < stops[0][0]:
                color = stops[0][1]
        px[0, y] = color
    return col.resize((max(1, w), max(1, h)), Image.Resampling.BILINEAR)


def rgradient(w, h, inner, outer, cx=0.5, cy=0.42, power=1.05) -> Image.Image:
    sw, sh = max(2, w // 4), max(2, h // 4)
    img = Image.new("RGB", (sw, sh))
    px = img.load()
    ccx, ccy = (sw - 1) * cx, (sh - 1) * cy
    maxr = math.hypot(max(ccx, sw - 1 - ccx), max(ccy, sh - 1 - ccy)) or 1
    for y in range(sh):
        for x in range(sw):
            r = min(1.0, (math.hypot(x - ccx, y - ccy) / maxr) ** power)
            px[x, y] = mix(inner, outer, r)
    return img.resize((w, h), Image.Resampling.BILINEAR)


def noise_image(size, sigma=30) -> Image.Image:
    if hasattr(Image, "effect_noise"):
        return Image.effect_noise(size, sigma)
    raw = random.Random(sigma).randbytes(size[0] * size[1])
    return Image.frombytes("L", size, raw)


def crop_alpha(img: Image.Image, pad: int = 0) -> Image.Image:
    bbox = img.getchannel("A").getbbox()
    if not bbox:
        return img
    l, t, r, b = bbox
    l = max(0, l - pad)
    t = max(0, t - pad)
    r = min(img.width, r + pad)
    b = min(img.height, b + pad)
    return img.crop((l, t, r, b))


def text_image(text: str, fnt, fill, tracking: int = 0, features=None) -> Image.Image:
    if not text:
        return Image.new("RGBA", (1, 1), (0, 0, 0, 0))
    tracking = int(tracking)
    pad = max(12, int(getattr(fnt, "size", 32)))
    width_est = int(sum(fnt.getlength(ch) for ch in text) + tracking * (len(text) - 1) + pad * 3)
    height_est = int(fnt.size * 3.2 + pad * 2)
    img = Image.new("RGBA", (max(width_est, 4), max(height_est, 4)), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    extra = {"features": features} if features else {}
    x = pad
    y = pad
    for ch in text:
        draw.text((x, y), ch, font=fnt, fill=fill, anchor="lt", **extra)
        x += fnt.getlength(ch) + tracking
    return crop_alpha(img, 1)


def tint_vertical(img: Image.Image, stops=METAL) -> Image.Image:
    grad = vgradient(img.width, img.height, stops).convert("RGBA")
    grad.putalpha(img.getchannel("A"))
    return grad


def render(
    text: str,
    font_key: str,
    size: int,
    fill=(255, 255, 255, 255),
    tracking: int = 0,
    max_w: int | None = None,
    metal: bool = False,
    shadow: bool = False,
    features=None,
) -> Image.Image:
    size = int(size)
    tracking = int(tracking)
    while True:
        im = text_image(
            text,
            font(font_key, size),
            (255, 255, 255, 255) if metal else fill,
            tracking,
            features=features,
        )
        if max_w is None or im.width <= max_w or size <= 14:
            break
        size -= 2
        tracking = max(0, int(tracking * 0.92))
    if metal:
        im = tint_vertical(im)
    if shadow:
        im = with_shadow(im, blur=max(2, u(8)), dy=u(3))
    return im


def with_shadow(img: Image.Image, blur: int = 8, color=(0, 0, 0, 130), dy: int = 3) -> Image.Image:
    pad = blur * 4
    canvas = Image.new("RGBA", (img.width + pad * 2, img.height + pad * 2), (0, 0, 0, 0))
    alpha = img.getchannel("A")
    solid = Image.new("RGBA", img.size, color)
    solid.putalpha(alpha.point(lambda p: p * color[3] // 255))
    canvas.alpha_composite(solid, (pad, pad + dy))
    blurred = canvas.filter(ImageFilter.GaussianBlur(blur))
    blurred.alpha_composite(img, (pad, pad))
    return blurred


def with_glow(img: Image.Image, color, blur: int = 16) -> Image.Image:
    pad = blur * 4
    canvas = Image.new("RGBA", (img.width + pad * 2, img.height + pad * 2), (0, 0, 0, 0))
    alpha = img.getchannel("A")
    for radius, strength in ((blur, 100), (max(2, blur // 2), 170)):
        solid = Image.new("RGBA", img.size, color[:3] + (255,))
        solid.putalpha(alpha.point(lambda p, s=strength: p * s // 255))
        layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
        layer.alpha_composite(solid, (pad, pad))
        layer = layer.filter(ImageFilter.GaussianBlur(radius))
        canvas = Image.alpha_composite(canvas, layer)
    canvas.alpha_composite(img, (pad, pad))
    return canvas


def vertical_text(text: str, fnt, fill, step: int | None = None) -> Image.Image:
    glyphs = []
    for ch in text:
        g = text_image(ch, fnt, fill, 0)
        if ch == "ー":
            g = crop_alpha(g.rotate(90, expand=True, resample=Image.Resampling.BICUBIC), 1)
        glyphs.append(g)
    max_w = max(g.width for g in glyphs)
    natural = max(g.height for g in glyphs)
    step = int(step or (natural + max(4, int(fnt.size * 0.06))))
    step = max(step, natural)
    canvas = Image.new("RGBA", (max_w, step * len(glyphs)), (0, 0, 0, 0))
    for i, g in enumerate(glyphs):
        canvas.alpha_composite(g, ((max_w - g.width) // 2, i * step + (step - g.height) // 2))
    return canvas


def blit(base: Image.Image, im: Image.Image, x: float, y: float, margin: int = 24, quiet: bool = False) -> None:
    x, y = int(round(x)), int(round(y))
    if not quiet:
        bb = im.getchannel("A").getbbox()
        if bb:
            l, t, r, b = bb
            ax1, ay1, ax2, ay2 = x + l, y + t, x + r, y + b
            if ax1 < margin or ay1 < margin or ax2 > base.width - margin or ay2 > base.height - margin:
                print(f"  margin  x={ax1} y={ay1} x2={ax2} y2={ay2} canvas={base.size}")
    src_l = max(0, -x)
    src_t = max(0, -y)
    src_r = min(im.width, base.width - x)
    src_b = min(im.height, base.height - y)
    if src_r <= src_l or src_b <= src_t:
        print("  dropped layer")
        return
    piece = im.crop((src_l, src_t, src_r, src_b)) if (src_l, src_t, src_r, src_b) != (0, 0, im.width, im.height) else im
    base.alpha_composite(piece, (x + src_l, y + src_t))


def column(items, align="center") -> Image.Image:
    total = 0
    max_w = 1
    for it in items:
        if isinstance(it, int):
            total += it
        else:
            total += it.height
            max_w = max(max_w, it.width)
    canvas = Image.new("RGBA", (max_w, max(1, total)), (0, 0, 0, 0))
    y = 0
    for it in items:
        if isinstance(it, int):
            y += it
            continue
        if align == "center":
            x = (max_w - it.width) // 2
        elif align == "right":
            x = max_w - it.width
        else:
            x = 0
        canvas.alpha_composite(it, (x, y))
        y += it.height
    return canvas


def row(images, gap: int, align="center") -> Image.Image:
    if not images:
        return Image.new("RGBA", (1, 1), (0, 0, 0, 0))
    h = max(im.height for im in images)
    w = sum(im.width for im in images) + gap * (len(images) - 1)
    canvas = Image.new("RGBA", (max(1, w), max(1, h)), (0, 0, 0, 0))
    x = 0
    for im in images:
        if align == "center":
            y = (h - im.height) // 2
        elif align == "bottom":
            y = h - im.height
        else:
            y = 0
        canvas.alpha_composite(im, (x, y))
        x += im.width + gap
    return canvas


def spaced(items, gap: int):
    out = []
    for i, it in enumerate(items):
        if i:
            out.append(gap)
        out.append(it)
    return out


def place_stack(base, items, cx, top, bottom, bias=0.46) -> float:
    total = sum(it if isinstance(it, int) else it.height for it in items)
    avail = bottom - top
    if total > avail + 2:
        print(f"  overflow {total - avail}px  total={total} avail={avail}")
    y = top + max(0, (avail - total) * bias)
    for it in items:
        if isinstance(it, int):
            y += it
        else:
            blit(base, it, cx - it.width / 2, y)
            y += it.height
    return y


def rule_image(width: int, color, weight: int = 1, diamond_size: int = 0) -> Image.Image:
    h = max(u(14), diamond_size * 2 + 2)
    im = Image.new("RGBA", (width, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    cy = h // 2
    if diamond_size:
        gap = diamond_size + u(10)
        d.line((0, cy, width // 2 - gap, cy), fill=color, width=weight)
        d.line((width // 2 + gap, cy, width - 1, cy), fill=color, width=weight)
        c = width // 2
        s = diamond_size
        d.polygon([(c, cy - s), (c + s, cy), (c, cy + s), (c - s, cy)], fill=color)
    else:
        d.line((0, cy, width - 1, cy), fill=color, width=weight)
    return im


def diamond(size: int, color) -> Image.Image:
    im = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    c = size / 2
    s = size / 2 - 0.5
    d.polygon([(c, c - s), (c + s, c), (c, c + s), (c - s, c)], fill=color)
    return im


def corners(draw, box, color, length, width):
    l, t, r, b = box
    pairs = (
        ((l, t), (l + length, t)),
        ((l, t), (l, t + length)),
        ((r, t), (r - length, t)),
        ((r, t), (r, t + length)),
        ((l, b), (l + length, b)),
        ((l, b), (l, b - length)),
        ((r, b), (r - length, b)),
        ((r, b), (r, b - length)),
    )
    for a, c in pairs:
        draw.line((a, c), fill=color, width=width)


def star_image(r_out: int, r_in: int, fill) -> Image.Image:
    scale = 4
    pad = 4
    radius = int(r_out * scale)
    img = Image.new("RGBA", (radius * 2 + pad * 2, radius * 2 + pad * 2), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    cx = cy = radius + pad
    pts = []
    for i in range(10):
        r = radius if i % 2 == 0 else int(r_in / max(1, r_out) * radius)
        a = -math.pi / 2 + i * math.pi / 5
        pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    d.polygon(pts, fill=fill)
    img = img.resize((max(1, img.width // scale), max(1, img.height // scale)), Image.Resampling.LANCZOS)
    return crop_alpha(img, 1)


def ring_image(size: int, color, outer_w: int = 3, inner_inset: int = 14) -> Image.Image:
    scale = 3
    s = size * scale
    im = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.ellipse((scale, scale, s - 1 - scale, s - 1 - scale), outline=color, width=outer_w * scale)
    inset = inner_inset * scale
    d.ellipse((inset, inset, s - 1 - inset, s - 1 - inset), outline=color, width=max(1, scale))
    return im.resize((size, size), Image.Resampling.LANCZOS)


def seal(char: str, diameter: int, fill, text_fill, angle: float = -11) -> Image.Image:
    scale = 4
    s = diameter * scale
    im = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.ellipse((0, 0, s - 1, s - 1), fill=fill)
    inset = int(s * 0.075)
    d.ellipse((inset, inset, s - 1 - inset, s - 1 - inset), outline=text_fill, width=max(2, scale * 2))
    im = im.resize((diameter, diameter), Image.Resampling.LANCZOS)
    ch = render(char, "mincho_black", int(diameter * 0.46), text_fill)
    im.alpha_composite(ch, ((diameter - ch.width) // 2, (diameter - ch.height) // 2 - int(diameter * 0.02)))
    return crop_alpha(im.rotate(angle, expand=True, resample=Image.Resampling.BICUBIC), 0)


def pill(text_im: Image.Image, fill, outline, pad_x: int, pad_y: int) -> Image.Image:
    w = text_im.width + pad_x * 2
    h = text_im.height + pad_y * 2
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((1, 1, w - 2, h - 2), radius=h // 2, fill=fill, outline=outline, width=2)
    im.alpha_composite(text_im, ((w - text_im.width) // 2, (h - text_im.height) // 2))
    return im


def date_card(w, h, md, en, jp, accent, main, fill, outline, radius=16) -> Image.Image:
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((2, 2, w - 3, h - 3), radius=radius, fill=fill, outline=outline, width=2)
    block = column(
        [
            render(en, "cinzel", u(20), accent, tracking=u(3)),
            u(8),
            render(md.replace(".", "/"), "serif", u(68), main, features=LINING),
            u(4),
            render(jp, "mincho_b", u(34), accent),
        ]
    )
    im.alpha_composite(block, ((w - block.width) // 2, (h - block.height) // 2))
    return im


def inline_dates(num_fill, jp_fill, num_size, jp_size, gap, sep_color=None) -> Image.Image:
    groups = []
    for i, (md, jp, _en) in enumerate(DATES):
        if i and sep_color is not None:
            groups.append(diamond(u(8), sep_color))
        m, d = md.split(".")
        groups.append(
            column(
                [
                    render(f"{int(m)}/{int(d)}", "serif", num_size, num_fill, features=LINING),
                    u(2),
                    render(jp, "mincho_b", jp_size, jp_fill),
                ]
            )
        )
    return row(groups, gap)


def jp_date_lines(fill, size, gap) -> Image.Image:
    lines = []
    for md, jp, _en in DATES:
        m, d = md.split(".")
        lines.append(render(f"{int(m)}月{int(d)}日（{jp}）", "mincho", size, fill, tracking=u(2)))
    return column(spaced(lines, gap))


def horizontal_dates(num_fill, jp_fill, num_size, gap) -> Image.Image:
    rows = []
    for md, jp, _en in DATES:
        num = render(md.replace(".", "/"), "serif", num_size, num_fill, features=LINING)
        dow = render(f"（{jp}）", "mincho", int(num_size * 0.46), jp_fill)
        rows.append(row([num, dow], u(12), align="bottom"))
    return column(spaced(rows, gap), align="center")


def fixed_box(im: Image.Image, width: int, align: str = "center") -> Image.Image:
    canvas = Image.new("RGBA", (width, im.height), (0, 0, 0, 0))
    if align == "right":
        x = width - im.width
    elif align == "left":
        x = 0
    else:
        x = (width - im.width) // 2
    canvas.alpha_composite(im, (x, 0))
    return canvas


LINING = ["lnum", "tnum"]


def stack_h(items) -> int:
    return sum(it if isinstance(it, int) else it.height for it in items)


def place_zones(base, cx, top, bottom, header, middle, footer, gap=None) -> None:
    gap = u(40) if gap is None else gap
    hh, hm, hf = stack_h(header), stack_h(middle), stack_h(footer)
    avail = bottom - top
    if hh + hm + hf + gap * 2 > avail + 2:
        print(f"  zone overflow {hh + hm + hf + gap * 2 - avail}px")
    y = float(top)
    for it in header:
        if isinstance(it, int):
            y += it
        else:
            blit(base, it, cx - it.width / 2, y)
            y += it.height
    footer_y = bottom - hf
    mid_top = y + gap
    mid_bot = footer_y - gap
    mid_y = mid_top if hm >= mid_bot - mid_top else mid_top + (mid_bot - mid_top - hm) / 2
    for it in middle:
        if isinstance(it, int):
            mid_y += it
        else:
            blit(base, it, cx - it.width / 2, mid_y)
            mid_y += it.height
    fy = float(footer_y)
    for it in footer:
        if isinstance(it, int):
            fy += it
        else:
            blit(base, it, cx - it.width / 2, fy)
            fy += it.height


def apply_vignette(img: Image.Image, color, strength: float, inner: float) -> Image.Image:
    sw, sh = max(2, img.width // 4), max(2, img.height // 4)
    mask = Image.new("L", (sw, sh), 0)
    px = mask.load()
    cx, cy = (sw - 1) / 2, (sh - 1) / 2
    maxr = math.hypot(cx, cy) or 1
    for y in range(sh):
        for x in range(sw):
            r = math.hypot(x - cx, y - cy) / maxr
            if r <= inner:
                v = 0
            else:
                v = int(255 * min(1, (r - inner) / (1 - inner)) * strength)
            px[x, y] = v
    mask = mask.resize(img.size, Image.Resampling.BILINEAR)
    stain = Image.new("RGB", img.size, color)
    return Image.composite(stain, img.convert("RGB"), mask)


def finish(img: Image.Image, vignette=None, edge=(255, 255, 255)) -> Image.Image:
    rgb = img.convert("RGB")
    if vignette:
        rgb = apply_vignette(rgb, vignette["color"], vignette["strength"], vignette["inner"])
    d = ImageDraw.Draw(rgb)
    d.rectangle((0, 0, rgb.width - 1, rgb.height - 1), outline=edge, width=1)
    return rgb


def bokeh(color, n, seed, rmin, rmax, amin, amax, blur) -> Image.Image:
    rng = random.Random(seed)
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    for _ in range(n):
        x = rng.randint(-40, W + 40)
        y = rng.randint(-40, H + 40)
        r = rng.randint(rmin, rmax)
        a = rng.randint(amin, amax)
        d.ellipse((x - r, y - r, x + r, y + r), fill=color[:3] + (a,))
    return layer.filter(ImageFilter.GaussianBlur(blur))


def snow_layer(seed=24) -> Image.Image:
    rng = random.Random(seed)
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    for _ in range(120):
        x = rng.randint(0, W)
        y = rng.randint(0, int(H * 0.9))
        r = rng.choice((1, 1, 1, 2, 2, 3))
        fade = 1 - (y / H) * 0.65
        a = int(rng.randint(40, 150) * fade)
        d.ellipse((x - r, y - r, x + r, y + r), fill=(255, 255, 255, a))
    return layer


def paper_bg() -> Image.Image:
    base = vgradient(W, H, [(0, (249, 244, 236)), (1, (238, 230, 216))])
    n = noise_image((W // 3, H // 3), 42).resize((W, H), Image.Resampling.BILINEAR)
    tint = ImageOps.colorize(n, (230, 214, 192), (252, 247, 239))
    return Image.blend(base, tint, 0.35).convert("RGBA")


# ---------------------------------------------------------------------------
# 10 flyers
# ---------------------------------------------------------------------------

GOLD = (224, 196, 140, 255)
GOLD_SOFT = (196, 168, 112, 255)
CREAM = (246, 241, 232, 255)
CREAM_DIM = (198, 186, 166, 255)


def flyer_noir() -> Image.Image:
    print("noir")
    base = rgradient(W, H, (34, 28, 22), (6, 5, 4), cy=0.36).convert("RGBA")
    inner = u(86)
    cards = [
        date_card(
            u(372),
            u(268),
            md,
            en,
            jp,
            GOLD,
            CREAM,
            (255, 248, 236, 14),
            GOLD,
            radius=u(8),
        )
        for md, jp, en in DATES
    ]
    place_zones(
        base,
        W / 2,
        inner,
        H - inner,
        [
            render("GIRLS LOUNGE", "cinzel", u(24), GOLD, tracking=u(8)),
            u(18),
            rule_image(u(340), GOLD, diamond_size=u(4)),
            u(26),
            render("ガールズラウンジ", "mincho_black", u(104), CREAM, tracking=u(6), max_w=W - u(220), shadow=True),
            u(6),
            render("Christmas", "serif_i", u(58), GOLD),
            u(8),
            render("3 NIGHTS", "cinzel", u(18), CREAM_DIM, tracking=u(6)),
        ],
        [row(cards, u(22))],
        [
            rule_image(u(260), GOLD, diamond_size=u(4)),
            u(22),
            render("オードブルあり", "mincho_b", u(46), CREAM, tracking=u(8)),
            u(10),
            render("クリスマス3日間", "gothic", u(24), CREAM_DIM, tracking=u(4)),
        ],
    )
    d = ImageDraw.Draw(base)
    m1, m2 = u(46), u(64)
    d.rectangle((m1, m1, W - 1 - m1, H - 1 - m1), outline=GOLD, width=2)
    d.rectangle((m2, m2, W - 1 - m2, H - 1 - m2), outline=GOLD_SOFT, width=1)
    corners(d, (m2, m2, W - m2, H - m2), GOLD, u(36), 2)
    return finish(base, {"color": (0, 0, 0), "strength": 0.5, "inner": 0.64}, edge=(48, 40, 30))


def flyer_burgundy() -> Image.Image:
    print("burgundy")
    base = rgradient(W, H, (132, 40, 60), (36, 8, 16), cy=0.34, power=1.15).convert("RGBA")
    blit(base, bokeh((255, 190, 180), 7, 3, u(90), u(220), 16, 32, u(16)), 0, 0, quiet=True)
    size = u(500)
    medal = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    medal.alpha_composite(ring_image(size, GOLD, outer_w=3, inner_inset=16), (0, 0))
    mark = column(
        [
            star_image(u(28), u(12), (245, 226, 176, 255)),
            u(12),
            render("聖夜", "mincho_black", u(72), CREAM, tracking=u(8)),
        ]
    )
    medal.alpha_composite(mark, ((size - mark.width) // 2, (size - mark.height) // 2))
    place_stack(
        base,
        [
            render("GIRLS LOUNGE", "cinzel", u(22), GOLD, tracking=u(8)),
            u(22),
            medal,
            u(28),
            render("ガールズラウンジ", "mincho_black", u(86), CREAM, tracking=u(6), max_w=W - u(180), shadow=True),
            u(18),
            inline_dates(CREAM, GOLD, u(52), u(30), u(28), GOLD),
            u(26),
            rule_image(u(220), GOLD, diamond_size=u(4)),
            u(18),
            render("オードブルあり", "mincho_b", u(42), CREAM, tracking=u(6)),
            u(8),
            render("クリスマス3日間", "gothic", u(22), (236, 206, 196, 255), tracking=u(3)),
        ],
        W / 2,
        u(78),
        H - u(78),
        bias=0.42,
    )
    return finish(base, {"color": (20, 0, 6), "strength": 0.45, "inner": 0.7}, edge=(70, 24, 34))


def flyer_ivory() -> Image.Image:
    print("ivory")
    base = paper_bg()
    ink = (36, 28, 24, 255)
    wine = (122, 42, 54, 255)
    gold = (150, 124, 78, 255)
    dates = jp_date_lines(ink, u(40), u(18))
    stamp = seal("祝", u(118), wine, (249, 244, 236, 255), angle=-12)
    date_row = row([dates, stamp], u(36))
    place_stack(
        base,
        [
            render("GIRLS LOUNGE", "cinzel", u(20), ink, tracking=u(7)),
            u(16),
            rule_image(u(180), gold),
            u(28),
            render("ご案内", "mincho", u(28), wine, tracking=u(10)),
            u(20),
            render("Christmas", "script", u(92), wine),
            u(4),
            render("ガールズラウンジ", "mincho_black", u(78), ink, tracking=u(4), max_w=W - u(240)),
            u(22),
            rule_image(u(120), gold, diamond_size=u(3)),
            u(22),
            date_row,
            u(26),
            rule_image(u(120), gold, diamond_size=u(3)),
            u(22),
            render("オードブルあり", "mincho_b", u(36), wine, tracking=u(6)),
            u(12),
            render("クリスマスの3日間、ご用意しております", "mincho", u(24), ink, tracking=u(1), max_w=W - u(220)),
        ],
        W / 2,
        u(96),
        H - u(96),
        bias=0.5,
    )
    d = ImageDraw.Draw(base)
    m1, m2 = u(48), u(62)
    d.rectangle((m1, m1, W - 1 - m1, H - 1 - m1), outline=ink, width=2)
    d.rectangle((m2, m2, W - 1 - m2, H - 1 - m2), outline=gold, width=1)
    return finish(base, {"color": (214, 198, 174), "strength": 0.28, "inner": 0.72}, edge=(214, 204, 188))


def flyer_neon() -> Image.Image:
    print("neon")
    base = vgradient(W, H, [(0, (10, 8, 18)), (1, (6, 4, 10))]).convert("RGBA")
    pink = (255, 55, 140, 255)
    violet = (150, 90, 255, 255)
    white = (255, 255, 255, 255)
    x = u(108)
    y = u(128)
    eyebrow = render("GIRLS LOUNGE", "cinzel", u(22), (230, 220, 235, 255), tracking=u(7))
    blit(base, eyebrow, x, y)
    y += eyebrow.height + u(28)
    for line in ("ガールズ", "ラウンジ"):
        im = render(line, "gothic_black", u(132), white, tracking=u(2))
        im = with_glow(im, pink, blur=u(16))
        blit(base, im, x - u(40), y)
        y += im.height - u(18)
    y += u(20)
    line_color = (255, 70, 160, 255)
    glow = Image.new("RGBA", (u(520), u(28)), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    gd.line((0, u(14), u(519), u(14)), fill=line_color, width=u(6))
    glow = glow.filter(ImageFilter.GaussianBlur(u(6)))
    gd = ImageDraw.Draw(glow)
    gd.line((0, u(14), u(519), u(14)), fill=line_color, width=2)
    blit(base, glow, x, y)
    y += u(48)
    sub = render("CHRISTMAS  3 NIGHTS", "cinzel", u(20), violet, tracking=u(4))
    blit(base, sub, x, y)
    bar_h = u(168)
    groups = []
    for md, jp, en in DATES:
        day = str(int(md.split(".")[1]))
        num = with_glow(render(day, "gothic_black", u(196), white), pink, blur=u(14))
        groups.append(
            column(
                [
                    num,
                    u(2),
                    render(jp, "gothic_b", u(36), (255, 186, 214, 255)),
                    u(2),
                    render(en, "cinzel", u(18), (176, 166, 198, 255), tracking=u(2)),
                ]
            )
        )
    dates = row(groups, u(48))
    month = render("12月", "gothic_b", u(28), (255, 186, 214, 255), tracking=u(6))
    block = column([month, u(8), dates])
    remain_top = y + sub.height + u(24)
    remain_bot = H - bar_h - u(48)
    if block.width > W - x - u(80):
        scale = (W - x - u(80)) / block.width
        block = block.resize((int(block.width * scale), int(block.height * scale)), Image.Resampling.LANCZOS)
    dates_y = remain_top + u(64)
    if dates_y + block.height > remain_bot:
        dates_y = max(remain_top, remain_bot - block.height)
    blit(base, block, x, dates_y)

    d = ImageDraw.Draw(base)
    d.rectangle((0, H - bar_h, W, H), fill=(14, 6, 16, 255))
    d.line((0, H - bar_h, W, H - bar_h), fill=pink, width=2)
    offer = render("オードブルあり", "gothic_black", u(40), white, tracking=u(6))
    note = render("12/24  木    12/25  金    12/26  土", "gothic", u(22), (255, 190, 214, 255), tracking=u(1))
    block = column([offer, u(8), note])
    blit(base, block, (W - block.width) / 2, H - bar_h + (bar_h - block.height) / 2)
    d = ImageDraw.Draw(base)
    d.rectangle((u(36), u(36), W - 1 - u(36), H - bar_h - u(28)), outline=(255, 70, 160, 90), width=1)
    return finish(base, {"color": (0, 0, 0), "strength": 0.35, "inner": 0.75}, edge=(40, 16, 32))


def flyer_blush() -> Image.Image:
    print("blush")
    base = vgradient(W, H, [(0, (250, 240, 234)), (0.55, (243, 220, 214)), (1, (232, 196, 192))]).convert("RGBA")
    ink = (62, 40, 42, 255)
    rose = (156, 78, 90, 255)
    place_zones(
        base,
        W / 2,
        u(120),
        H - u(120),
        [
            render("GIRLS LOUNGE", "cinzel", u(20), rose, tracking=u(8)),
            u(22),
            render("Christmas", "script", u(108), rose),
            u(6),
            render("ガールズラウンジ", "mincho_black", u(84), ink, tracking=u(5), max_w=W - u(200)),
            u(16),
            rule_image(u(180), rose, diamond_size=u(3)),
        ],
        [inline_dates(ink, rose, u(64), u(34), u(28), rose)],
        [
            pill(
                render("オードブルあり", "mincho_b", u(34), (255, 248, 246, 255), tracking=u(4)),
                rose,
                rose,
                u(36),
                u(14),
            ),
            u(16),
            render("クリスマス3日間", "mincho", u(24), ink, tracking=u(4)),
        ],
    )
    d = ImageDraw.Draw(base)
    m = u(44)
    d.rectangle((m, m, W - 1 - m, H - 1 - m), outline=rose, width=1)
    d.rectangle((m + u(10), m + u(10), W - 1 - m - u(10), H - 1 - m - u(10)), outline=(176, 112, 118, 150), width=1)
    return finish(base, {"color": (196, 150, 146), "strength": 0.22, "inner": 0.75}, edge=(214, 180, 176))


def flyer_midnight() -> Image.Image:
    print("midnight")
    base = rgradient(W, H, (22, 48, 88), (5, 10, 22), cy=0.32).convert("RGBA")
    blit(base, snow_layer(26), 0, 0, quiet=True)
    ice = (232, 240, 248, 255)
    gold = (214, 196, 160, 255)
    cards = [
        date_card(
            u(372),
            u(280),
            md,
            en,
            jp,
            gold,
            ice,
            (255, 255, 255, 26),
            (230, 238, 246, 150),
            radius=u(18),
        )
        for md, jp, en in DATES
    ]
    place_zones(
        base,
        W / 2,
        u(100),
        H - u(100),
        [
            star_image(u(16), u(7), gold),
            u(16),
            render("DECEMBER", "cinzel", u(20), gold, tracking=u(8)),
            u(18),
            render("ガールズラウンジ", "mincho_black", u(92), ice, tracking=u(5), max_w=W - u(200), shadow=True),
            u(8),
            render("クリスマス3日間", "gothic", u(26), (186, 206, 224, 255), tracking=u(4)),
        ],
        [row(cards, u(22))],
        [
            rule_image(u(240), gold, diamond_size=u(4)),
            u(20),
            render("オードブルあり", "mincho_b", u(44), ice, tracking=u(6)),
        ],
    )
    d = ImageDraw.Draw(base)
    m = u(42)
    d.rectangle((m, m, W - 1 - m, H - 1 - m), outline=(214, 206, 190, 140), width=1)
    return finish(base, {"color": (0, 0, 0), "strength": 0.5, "inner": 0.66}, edge=(16, 28, 48))


def flyer_numerals() -> Image.Image:
    print("numerals")
    base = Image.new("RGBA", (W, H), (8, 8, 8, 255))
    band_h = u(300)
    d = ImageDraw.Draw(base)
    d.rectangle((0, H - band_h, W, H), fill=(122, 24, 42, 255))
    d.line((0, H - band_h, W, H - band_h), fill=GOLD, width=2)
    rendered = []
    for md, jp, en in DATES:
        day = str(int(md.split(".")[1]))
        num = render(day, "serif", u(300), metal=True, features=LINING)
        side = column(
            [
                render(en, "cinzel", u(18), GOLD, tracking=u(3)),
                u(2),
                render(jp, "mincho_black", u(52), CREAM),
            ]
        )
        rendered.append((num, side))
    num_w = max(n.width for n, _s in rendered)
    rows = [row([fixed_box(n, num_w, "right"), s], u(28)) for n, s in rendered]
    header = column(
        [
            render("GIRLS LOUNGE", "cinzel", u(22), GOLD, tracking=u(8)),
            u(14),
            render("ガールズラウンジ", "mincho_b", u(52), CREAM, tracking=u(8)),
            u(16),
            render("12月", "mincho", u(32), GOLD, tracking=u(8)),
        ]
    )
    numbers = column(spaced(rows, u(18)))
    header_y = u(120)
    blit(base, header, (W - header.width) / 2, header_y)
    top = header_y + header.height + u(28)
    bottom = H - band_h - u(48)
    if numbers.height > bottom - top:
        scale = (bottom - top) / numbers.height
        numbers = numbers.resize((max(1, int(numbers.width * scale)), max(1, int(numbers.height * scale))), Image.Resampling.LANCZOS)
    blit(base, numbers, (W - numbers.width) / 2, top + max(0, (bottom - top - numbers.height) * 0.08))
    offer = render("オードブルあり", "mincho_black", u(58), CREAM, tracking=u(8))
    note = render("クリスマス3日間    24・25・26", "gothic", u(24), (244, 214, 206, 255), tracking=u(2))
    block = column([offer, u(12), note])
    blit(base, block, (W - block.width) / 2, H - band_h + (band_h - block.height) / 2)
    return finish(base, {"color": (0, 0, 0), "strength": 0.28, "inner": 0.8}, edge=(32, 16, 18))


def flyer_vertical() -> Image.Image:
    print("vertical")
    base = rgradient(W, H, (28, 22, 18), (8, 6, 5), cx=0.7, cy=0.45).convert("RGBA")
    vermillion = (186, 48, 40, 255)
    title_font = font("mincho_black", u(108))
    offer_font = font("mincho_b", u(42))
    title = vertical_text("ガールズラウンジ", title_font, CREAM, step=u(132))
    offer = vertical_text("オードブルあり", offer_font, GOLD, step=u(62))
    title_x = W - u(210) - title.width
    offer_x = title_x - u(36) - offer.width
    title_y = max(u(140), (H - title.height) // 2 - u(30))
    offer_y = title_y + u(20)
    blit(base, title, title_x, title_y)
    blit(base, offer, offer_x, offer_y)
    line_x = offer_x - u(48)
    d = ImageDraw.Draw(base)
    stamp = seal("宴", u(128), vermillion, CREAM, angle=-8)
    stamp_y = title_y + title.height + u(18)
    d.line((line_x, title_y, line_x, stamp_y), fill=vermillion, width=2)
    blit(base, stamp, line_x - stamp.width / 2, stamp_y)

    left_cx = line_x * 0.48
    block = column(
        [
            render("GIRLS LOUNGE", "cinzel", u(20), GOLD, tracking=u(5)),
            u(14),
            render("クリスマス", "mincho", u(28), CREAM_DIM, tracking=u(6)),
            u(22),
            horizontal_dates(CREAM, GOLD, u(68), u(18)),
            u(22),
            rule_image(u(160), GOLD, diamond_size=u(4)),
            u(16),
            render("3日間", "mincho_b", u(32), CREAM, tracking=u(8)),
        ]
    )
    top_limit = title_y
    bottom_limit = title_y + title.height
    y = top_limit + (bottom_limit - top_limit - block.height) / 2
    blit(base, block, left_cx - block.width / 2, y)

    return finish(base, {"color": (0, 0, 0), "strength": 0.48, "inner": 0.68}, edge=(40, 28, 24))


def flyer_split() -> Image.Image:
    print("split")
    left_w = int(W * 0.36)
    base = Image.new("RGBA", (W, H), (0, 0, 0, 255))
    left = Image.new("RGBA", (left_w, H), (10, 10, 12, 255))
    right = vgradient(W - left_w, H, [(0, (128, 32, 50)), (1, (72, 14, 28))]).convert("RGBA")
    base.paste(left, (0, 0))
    base.paste(right, (left_w, 0))
    d = ImageDraw.Draw(base)
    d.line((left_w, 0, left_w, H), fill=GOLD, width=u(3))

    spine = render("GIRLS LOUNGE", "cinzel", u(32), GOLD, tracking=u(8))
    spine = crop_alpha(spine.rotate(-90, expand=True, resample=Image.Resampling.BICUBIC), 2)
    if spine.height > H - u(160):
        spine = spine.resize((spine.width, H - u(160)), Image.Resampling.LANCZOS)
    blit(base, spine, (left_w - spine.width) / 2, (H - spine.height) / 2)

    cx = left_w + (W - left_w) / 2
    max_w = W - left_w - u(100)
    place_stack(
        base,
        [
            render("CHRISTMAS", "cinzel", u(20), GOLD, tracking=u(6)),
            u(16),
            render("ガールズラウンジ", "mincho_black", u(72), CREAM, tracking=u(2), max_w=max_w, shadow=True),
            u(14),
            render("3日間", "gothic", u(22), (244, 214, 206, 255), tracking=u(6)),
            u(28),
            horizontal_dates(CREAM, GOLD, u(64), u(16)),
            u(32),
            pill(
                render("オードブルあり", "mincho_b", u(32), (72, 14, 28, 255), tracking=u(3)),
                GOLD,
                GOLD,
                u(28),
                u(12),
            ),
        ],
        cx,
        u(140),
        H - u(140),
        bias=0.46,
    )
    return finish(base, {"color": (0, 0, 0), "strength": 0.25, "inner": 0.78}, edge=(40, 16, 20))


def flyer_deco() -> Image.Image:
    print("deco")
    base = rgradient(W, H, (24, 20, 16), (8, 7, 6), cy=0.4).convert("RGBA")
    burst = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    bd = ImageDraw.Draw(burst)
    cx, cy, radius = W / 2, H * 0.40, u(760)
    rays = 48
    for i in range(rays):
        a0 = -math.pi / 2 + i * 2 * math.pi / rays
        a1 = a0 + (2 * math.pi / rays) * 0.16
        bd.polygon(
            [
                (cx, cy),
                (cx + radius * math.cos(a0), cy + radius * math.sin(a0)),
                (cx + radius * math.cos(a1), cy + radius * math.sin(a1)),
            ],
            fill=(212, 176, 96, 28),
        )
    blit(base, burst, 0, 0, quiet=True)

    boxes = []
    for md, jp, _en in DATES:
        bw, bh = u(380), u(430)
        im = Image.new("RGBA", (bw, bh), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        d.rectangle((1, 1, bw - 2, bh - 2), outline=GOLD, width=2)
        d.rectangle((u(12), u(12), bw - 1 - u(12), bh - 1 - u(12)), outline=GOLD_SOFT, width=1)
        day = str(int(md.split(".")[1]))
        block = column(
            [
                render("12月", "mincho_b", u(26), GOLD, tracking=u(2)),
                u(8),
                render(day, "serif", u(108), metal=True, features=LINING),
                u(6),
                render(jp, "mincho_b", u(36), CREAM),
            ]
        )
        im.alpha_composite(block, ((bw - block.width) // 2, (bh - block.height) // 2))
        boxes.append(im)

    place_stack(
        base,
        [
            render("GIRLS LOUNGE", "cinzel", u(22), GOLD, tracking=u(8)),
            u(16),
            render("ガールズラウンジ", "mincho_black", u(80), metal=True, tracking=u(6), max_w=W - u(240)),
            u(8),
            render("CHRISTMAS", "serif_i", u(42), CREAM),
            u(20),
            row(boxes, u(24)),
            u(24),
            rule_image(u(280), GOLD, diamond_size=u(5)),
            u(16),
            render("オードブルあり", "mincho_b", u(40), CREAM, tracking=u(8)),
            u(8),
            render("3 NIGHTS", "cinzel", u(18), GOLD, tracking=u(5)),
        ],
        W / 2,
        u(92),
        H - u(92),
        bias=0.48,
    )
    d = ImageDraw.Draw(base)
    m = u(40)
    ins = u(14)
    d.rectangle((m, m, W - 1 - m, H - 1 - m), outline=GOLD, width=2)
    d.rectangle((m + ins, m + ins, W - 1 - m - ins, H - 1 - m - ins), outline=GOLD_SOFT, width=1)
    s = u(9)
    for px, py in ((m, m), (W - m, m), (m, H - m), (W - m, H - m)):
        d.rectangle((px - s, py - s, px + s, py + s), outline=GOLD, width=2)
    return finish(base, {"color": (0, 0, 0), "strength": 0.42, "inner": 0.7}, edge=(48, 40, 28))


FLYERS = (
    ("01_noir-gold", "黒金クラシック", flyer_noir),
    ("02_burgundy", "ボルドー", flyer_burgundy),
    ("03_ivory-invitation", "アイボリー招待状", flyer_ivory),
    ("04_neon", "ネオン", flyer_neon),
    ("05_blush", "ブラッシュ", flyer_blush),
    ("06_midnight", "ミッドナイト", flyer_midnight),
    ("07_big-numerals", "ビッグナンバー", flyer_numerals),
    ("08_vertical", "縦書き", flyer_vertical),
    ("09_split", "スプリット", flyer_split),
    ("10_art-deco", "アールデコ", flyer_deco),
)


def contact_sheet(paths_and_names: list[tuple[Path, str]], dest: Path) -> None:
    cols = 5
    thumb_w = 420
    pad = 28
    caption_h = 44
    thumb_h = int(thumb_w * H / W)
    rows = math.ceil(len(paths_and_names) / cols)
    sheet_w = pad + cols * (thumb_w + pad)
    sheet_h = pad + rows * (thumb_h + caption_h + pad)
    sheet = Image.new("RGB", (sheet_w, sheet_h), (22, 20, 18))
    draw = ImageDraw.Draw(sheet)
    label_font = font("gothic_b", 22)
    for i, (path, name) in enumerate(paths_and_names):
        im = Image.open(path).convert("RGB")
        im.thumbnail((thumb_w, thumb_h), Image.Resampling.LANCZOS)
        c = i % cols
        r = i // cols
        x = pad + c * (thumb_w + pad)
        y = pad + r * (thumb_h + caption_h + pad)
        sheet.paste(im, (x + (thumb_w - im.width) // 2, y))
        label = f"{i + 1}  {name}"
        draw.text((x, y + thumb_h + 8), label, font=label_font, fill=(236, 226, 206))
    sheet.save(dest, "PNG", optimize=True)


def build_pdf(paths: list[Path], dest: Path) -> None:
    pdf = pdfcanvas.Canvas(str(dest), pagesize=A4)
    pdf.setTitle("ガールズラウンジ フライヤー見本")
    pw, ph = A4
    for path in paths:
        pdf.drawImage(str(path), 0, 0, pw, ph, preserveAspectRatio=True, anchor="c", mask="auto")
        pdf.showPage()
    pdf.save()


def check_glyphs() -> None:
    needed = "ガールズラウンジクリスマスオードブルあり木金土月日用意三間聖夜宴祝案内をごしております（）・"
    fnt = font("mincho", 64)
    missing = [ch for ch in needed if fnt.getbbox(ch) is None]
    if missing:
        print("missing glyphs:", "".join(missing))


def main() -> None:
    t0 = time.time()
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    check_glyphs()
    saved: list[tuple[Path, str]] = []
    for slug, name, builder in FLYERS:
        image = builder()
        path = OUT_DIR / f"{slug}.png"
        image.save(path, "PNG", optimize=True)
        saved.append((path, name))
        print(f"  wrote {path.name}  {image.size}")
    contact = OUT_DIR / "00_contact-sheet.png"
    contact_sheet(saved, contact)
    pdf_path = OUT_DIR / "girls-lounge-flyers.pdf"
    build_pdf([p for p, _ in saved], pdf_path)
    print(f"contact {contact}")
    print(f"pdf {pdf_path}")
    print(f"done in {time.time() - t0:.1f}s  size {W}x{H}")


if __name__ == "__main__":
    main()
