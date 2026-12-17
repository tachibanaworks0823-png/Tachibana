#!/usr/bin/env python3
"""クリスマスイベントのフライヤー見本を10種つくる。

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
    "maru": "maru-500.ttf",
    "maru_b": "maru-700.ttf",
    "maru_black": "maru-900.ttf",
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
# ガルバ向け・かわいいクリスマスイベント
# ---------------------------------------------------------------------------

def heart_image(size: int, fill) -> Image.Image:
    scale = 4
    s = max(8, size * scale)
    im = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    pts = []
    for i in range(90):
        t = i / 90 * 2 * math.pi
        x = 16 * math.sin(t) ** 3
        y = -(13 * math.cos(t) - 5 * math.cos(2 * t) - 2 * math.cos(3 * t) - math.cos(4 * t))
        pts.append((s / 2 + x * s / 42, s * 0.54 + y * s / 42))
    d.polygon(pts, fill=fill)
    return crop_alpha(im.resize((size, size), Image.Resampling.LANCZOS), 0)


HOT = (255, 77, 141, 255)
HOT_DEEP = (214, 40, 104, 255)
BUBBLE = (255, 143, 186, 255)
ROSE = (176, 48, 96, 255)
INK = (92, 42, 62, 255)
WHITE = (255, 255, 255, 255)
CREAM = (255, 248, 244, 255)
RED = (220, 48, 72, 255)
MINT = (255, 255, 255, 255)
LAV = (168, 120, 214, 255)
TEAL = (64, 168, 156, 255)


def outlined(fill_im: Image.Image, line_im: Image.Image, radius: int) -> Image.Image:
    pad = max(1, radius)
    canvas = Image.new("RGBA", (fill_im.width + pad * 2, fill_im.height + pad * 2), (0, 0, 0, 0))
    for deg in range(0, 360, 30):
        dx = int(round(math.cos(math.radians(deg)) * radius))
        dy = int(round(math.sin(math.radians(deg)) * radius))
        canvas.alpha_composite(line_im, (pad + dx, pad + dy))
    canvas.alpha_composite(fill_im, (pad, pad))
    return canvas


def maru_line(text: str, size: int, fill, outline=None, stroke: int = 0, tracking: int = 0) -> Image.Image:
    im = render(text, "maru_black", size, fill, tracking=tracking, features=LINING)
    if outline is None or stroke <= 0:
        return im
    back = render(text, "maru_black", size, outline, tracking=tracking, features=LINING)
    return outlined(im, back, stroke)


def event_title(size: int, fill, outline, stroke: int) -> Image.Image:
    return column(
        [
            maru_line("クリスマス", size, fill, outline, stroke, tracking=u(1)),
            u(0),
            maru_line("イベント", size, fill, outline, stroke, tracking=u(6)),
        ]
    )


def tile_hearts(base: Image.Image, color, step: int, heart: int) -> None:
    glyph = heart_image(heart, color)
    layer = Image.new("RGBA", base.size, (0, 0, 0, 0))
    row_i = 0
    y = 0
    while y < H:
        shift = step // 2 if row_i % 2 else 0
        x = -step + shift
        while x < W:
            layer.alpha_composite(glyph, (x, y))
            x += step
        y += step
        row_i += 1
    base.alpha_composite(layer)


def polka(base: Image.Image, color, step: int, radius: int) -> None:
    layer = Image.new("RGBA", base.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    row_i = 0
    y = step // 2
    while y < H:
        shift = step // 2 if row_i % 2 else 0
        x = shift
        while x < W:
            d.ellipse((x - radius, y - radius, x + radius, y + radius), fill=color)
            x += step
        y += step
        row_i += 1
    base.alpha_composite(layer)


def gingham(base: Image.Image, color, cell: int) -> None:
    layer = Image.new("RGBA", base.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    for y in range(0, H, cell):
        for x in range(0, W, cell):
            if ((x // cell) + (y // cell)) % 2 == 0:
                d.rectangle((x, y, x + cell, y + cell), fill=color)
    base.alpha_composite(layer)


def sparkle(size: int, color) -> Image.Image:
    im = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    c = size / 2
    arm = size * 0.46
    waist = max(1.5, size * 0.07)
    d.polygon(
        [
            (c, c - arm),
            (c + waist, c - waist),
            (c + arm, c),
            (c + waist, c + waist),
            (c, c + arm),
            (c - waist, c + waist),
            (c - arm, c),
            (c - waist, c - waist),
        ],
        fill=color,
    )
    return im


def scatter_sparkles(base: Image.Image, color, n: int, seed: int, rmin: int, rmax: int) -> None:
    rng = random.Random(seed)
    for _ in range(n):
        s = rng.randint(rmin, rmax)
        im = sparkle(s, color)
        blit(base, im, rng.randint(0, W - s), rng.randint(0, H - s), quiet=True)


def _down(im: Image.Image, w: int, h: int) -> Image.Image:
    return im.resize((w, h), Image.Resampling.LANCZOS)


def _eyes(d, cx, cy, scale, ink):
    ew, eh = int(scale * 0.09), int(scale * 0.12)
    gap = int(scale * 0.13)
    for side in (-1, 1):
        x = cx + side * gap - ew // 2
        d.ellipse((x, cy - eh // 2, x + ew, cy + eh // 2), fill=ink)
        d.ellipse((x + ew * 0.45, cy - eh * 0.28, x + ew * 0.78, cy - eh * 0.02), fill=WHITE)


def _blush(d, cx, cy, scale, color):
    r = int(scale * 0.07)
    gap = int(scale * 0.24)
    for side in (-1, 1):
        x = cx + side * gap
        d.ellipse((x - r, cy - r // 2, x + r, cy + r), fill=color)


def bunny(height: int, fur, inner, hat_red, with_hat=True) -> Image.Image:
    s = max(height * 2, 200)
    im = Image.new("RGBA", (s, int(s * 1.05)), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    ink = (72, 42, 54, 255)
    ear_w, ear_h = int(s * 0.20), int(s * 0.46)
    for cx in (int(s * 0.30), int(s * 0.70)):
        d.ellipse((cx - ear_w // 2, int(s * 0.02), cx + ear_w // 2, int(s * 0.02) + ear_h), fill=fur)
        iw = int(ear_w * 0.46)
        d.ellipse(
            (cx - iw // 2, int(s * 0.10), cx + iw // 2, int(s * 0.10) + int(ear_h * 0.62)),
            fill=inner,
        )
    head = (int(s * 0.08), int(s * 0.30), int(s * 0.92), int(s * 0.98))
    d.ellipse(head, fill=fur)
    cx, cy = s // 2, int(s * 0.60)
    _eyes(d, cx, int(s * 0.58), s, ink)
    d.ellipse((cx - int(s * 0.035), int(s * 0.66), cx + int(s * 0.035), int(s * 0.71)), fill=inner)
    d.arc((cx - int(s * 0.07), int(s * 0.68), cx + int(s * 0.07), int(s * 0.78)), 20, 160, fill=ink, width=max(3, s // 80))
    _blush(d, cx, int(s * 0.72), s, (255, 150, 180, 150))
    if with_hat:
        d.ellipse((int(s * 0.18), int(s * 0.30), int(s * 0.82), int(s * 0.48)), fill=WHITE)
        d.polygon(
            [(int(s * 0.24), int(s * 0.38)), (int(s * 0.70), int(s * 0.34)), (int(s * 0.86), int(s * 0.02))],
            fill=hat_red,
        )
        d.ellipse((int(s * 0.74), int(s * 0.00), int(s * 0.96), int(s * 0.16)), fill=WHITE)
    out = _down(im, int(height / 1.05), height)
    return crop_alpha(out, 1)


def kitty(height: int, fur, inner, nose) -> Image.Image:
    s = max(height * 2, 200)
    im = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    ink = (72, 42, 54, 255)
    d.polygon([(int(s * 0.18), int(s * 0.34)), (int(s * 0.08), int(s * 0.08)), (int(s * 0.40), int(s * 0.22))], fill=fur)
    d.polygon([(int(s * 0.82), int(s * 0.34)), (int(s * 0.92), int(s * 0.08)), (int(s * 0.60), int(s * 0.22))], fill=fur)
    d.polygon([(int(s * 0.20), int(s * 0.30)), (int(s * 0.14), int(s * 0.14)), (int(s * 0.36), int(s * 0.24))], fill=inner)
    d.polygon([(int(s * 0.80), int(s * 0.30)), (int(s * 0.86), int(s * 0.14)), (int(s * 0.64), int(s * 0.24))], fill=inner)
    d.ellipse((int(s * 0.10), int(s * 0.22), int(s * 0.90), int(s * 0.96)), fill=fur)
    cx = s // 2
    _eyes(d, cx, int(s * 0.52), s, ink)
    d.polygon(
        [(cx, int(s * 0.60)), (cx - int(s * 0.04), int(s * 0.66)), (cx + int(s * 0.04), int(s * 0.66))],
        fill=nose,
    )
    d.arc((cx - int(s * 0.08), int(s * 0.64), cx + int(s * 0.08), int(s * 0.76)), 15, 165, fill=ink, width=max(3, s // 80))
    _blush(d, cx, int(s * 0.68), s, (255, 150, 180, 140))
    whisker = ink[:3] + (180,)
    for side in (-1, 1):
        y0 = int(s * 0.66)
        x0 = cx + side * int(s * 0.08)
        x1 = cx + side * int(s * 0.40)
        d.line((x0, y0, x1, y0 - int(s * 0.05)), fill=whisker, width=max(2, s // 120))
        d.line((x0, y0 + int(s * 0.03), x1, y0 + int(s * 0.04)), fill=whisker, width=max(2, s // 120))
    out = _down(im, height, height)
    return crop_alpha(out, 1)


def bear(height: int, fur, snout, inner) -> Image.Image:
    s = max(height * 2, 200)
    im = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    ink = (72, 42, 54, 255)
    er = int(s * 0.16)
    for cx in (int(s * 0.24), int(s * 0.76)):
        d.ellipse((cx - er, int(s * 0.08), cx + er, int(s * 0.08) + er * 2), fill=fur)
        ir = int(er * 0.55)
        d.ellipse((cx - ir, int(s * 0.14), cx + ir, int(s * 0.14) + ir * 2), fill=inner)
    d.ellipse((int(s * 0.10), int(s * 0.20), int(s * 0.90), int(s * 0.96)), fill=fur)
    cx = s // 2
    d.ellipse((int(s * 0.30), int(s * 0.52), int(s * 0.70), int(s * 0.84)), fill=snout)
    _eyes(d, cx, int(s * 0.46), s, ink)
    d.ellipse((cx - int(s * 0.045), int(s * 0.58), cx + int(s * 0.045), int(s * 0.66)), fill=inner)
    d.arc((cx - int(s * 0.07), int(s * 0.64), cx + int(s * 0.07), int(s * 0.74)), 10, 170, fill=ink, width=max(3, s // 80))
    _blush(d, cx, int(s * 0.62), s, (255, 150, 180, 120))
    out = _down(im, height, height)
    return crop_alpha(out, 1)


def bow(width: int, color, knot) -> Image.Image:
    h = int(width * 0.62)
    scale = 3
    im = Image.new("RGBA", (width * scale, h * scale), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    w, hh = im.size
    cy = hh // 2
    loop_w = int(w * 0.42)
    d.ellipse((0, int(hh * 0.08), loop_w, hh - int(hh * 0.08)), fill=color)
    d.ellipse((w - loop_w, int(hh * 0.08), w - 1, hh - int(hh * 0.08)), fill=color)
    d.polygon([(int(w * 0.18), cy), (int(w * 0.02), hh - 2), (int(w * 0.28), int(hh * 0.72))], fill=color)
    d.polygon([(int(w * 0.82), cy), (w - int(w * 0.02), hh - 2), (int(w * 0.72), int(hh * 0.72))], fill=color)
    kw = int(w * 0.16)
    d.ellipse((w // 2 - kw // 2, cy - kw // 2, w // 2 + kw // 2, cy + kw // 2), fill=knot)
    return crop_alpha(_down(im, width, h), 1)


def date_chips(bg, fg, outline=None) -> Image.Image:
    chips = []
    for md, jp, _en in DATES:
        day = str(int(md.split(".")[1]))
        block = column(
            [
                maru_line(f"12/{day}", u(52), fg),
                u(0),
                maru_line(jp, u(36), fg),
            ]
        )
        pad_x, pad_y = u(34), u(16)
        w, h = block.width + pad_x * 2, block.height + pad_y * 2
        chip = Image.new("RGBA", (w + 8, h + 8), (0, 0, 0, 0))
        d = ImageDraw.Draw(chip)
        if outline:
            d.rounded_rectangle((1, 1, w + 6, h + 6), radius=(h + 6) // 2, fill=outline)
        d.rounded_rectangle((4, 4, w + 3, h + 3), radius=h // 2, fill=bg)
        chip.alpha_composite(block, ((chip.width - block.width) // 2, (chip.height - block.height) // 2))
        chips.append(chip)
    return row(chips, u(14))


def offer_banner(base: Image.Image, color, fg) -> None:
    band = u(210)
    d = ImageDraw.Draw(base)
    top = H - band
    d.rectangle((0, top + u(28), W, H), fill=color)
    r = u(26)
    x = -r
    while x < W + r:
        d.ellipse((x, top, x + r * 2, top + r * 2), fill=color)
        x += r * 2
    label = maru_line("オードブルあり", u(46), fg, WHITE, u(4), tracking=u(2))
    blit(base, label, (W - label.width) / 2, top + (band - label.height) / 2 + u(8))


def stack_filled(base, title, dates, mascot_builder, bottom_reserved: int) -> None:
    gap = u(12)
    top = u(48)
    room = H - bottom_reserved - top - title.height - dates.height - gap * 3
    room = max(u(320), room)
    mascot = mascot_builder(room)
    if mascot.width > W - u(80):
        scale = (W - u(80)) / mascot.width
        mascot = mascot.resize((int(mascot.width * scale), int(mascot.height * scale)), Image.Resampling.LANCZOS)
    if dates.width > W - u(48):
        scale = (W - u(48)) / dates.width
        dates = dates.resize((int(dates.width * scale), int(dates.height * scale)), Image.Resampling.LANCZOS)
    y = top
    blit(base, title, (W - title.width) / 2, y)
    y += title.height + gap
    blit(base, mascot, (W - mascot.width) / 2, y)
    y += mascot.height + gap
    blit(base, dates, (W - dates.width) / 2, y)


def flyer_bunny() -> Image.Image:
    print("bunny")
    base = Image.new("RGBA", (W, H), HOT)
    tile_hearts(base, (255, 255, 255, 55), u(78), u(26))
    scatter_sparkles(base, (255, 255, 255, 210), 14, 3, u(16), u(34))
    title = event_title(u(86), WHITE, HOT_DEEP, u(7))
    dates = date_chips(WHITE, HOT_DEEP)
    def build(h):
        face = bunny(h, WHITE, BUBBLE, RED, True)
        return face
    stack_filled(base, title, dates, build, u(230))
    offer_banner(base, HOT_DEEP, WHITE)
    return finish(base, edge=HOT_DEEP)


def flyer_kitty() -> Image.Image:
    print("kitty")
    base = vgradient(W, H, [(0, (255, 214, 228)), (1, (255, 176, 204))]).convert("RGBA")
    polka(base, (255, 255, 255, 90), u(54), u(10))
    title = event_title(u(82), WHITE, ROSE, u(7))
    dates = date_chips(ROSE, WHITE)
    def build(h):
        return kitty(int(h * 0.92), WHITE, (255, 196, 214, 255), HOT)
    stack_filled(base, title, dates, build, u(230))
    offer_banner(base, ROSE, WHITE)
    return finish(base, edge=ROSE)


def flyer_bear() -> Image.Image:
    print("bear")
    base = Image.new("RGBA", (W, H), (255, 244, 236, 255))
    tile_hearts(base, (255, 170, 180, 70), u(84), u(24))
    title = event_title(u(80), RED, WHITE, u(7))
    dates = date_chips(RED, WHITE)
    def build(h):
        face = bear(int(h * 0.92), (150, 96, 72, 255), (236, 206, 180, 255), (214, 120, 120, 255))
        hat = bunny(int(h * 0.01), WHITE, BUBBLE, RED, True)  # unused, keep signature simple
        del hat
        return face
    stack_filled(base, title, dates, build, u(230))
    offer_banner(base, RED, WHITE)
    return finish(base, edge=RED)


def flyer_ribbon_bunny() -> Image.Image:
    print("ribbon-bunny")
    base = vgradient(W, H, [(0, (244, 228, 255)), (1, (224, 196, 246))]).convert("RGBA")
    scatter_sparkles(base, (255, 255, 255, 220), 16, 5, u(14), u(30))
    title = event_title(u(78), WHITE, LAV, u(7))
    ribbon = bow(u(220), (255, 120, 170, 255), WHITE)
    dates = date_chips(WHITE, LAV, (210, 170, 240, 255))
    def build(h):
        face = bunny(int(h * 0.78), WHITE, (230, 190, 255, 255), (255, 120, 170, 255), False)
        group_h = face.height + ribbon.height // 3
        canvas = Image.new("RGBA", (max(face.width, ribbon.width), face.height + u(10)), (0, 0, 0, 0))
        canvas.alpha_composite(face, ((canvas.width - face.width) // 2, u(10)))
        canvas.alpha_composite(ribbon, ((canvas.width - ribbon.width) // 2, 0))
        return canvas
    stack_filled(base, title, dates, build, u(230))
    offer_banner(base, LAV, WHITE)
    return finish(base, edge=LAV)


def flyer_gingham() -> Image.Image:
    print("gingham")
    base = Image.new("RGBA", (W, H), (255, 228, 236, 255))
    gingham(base, (255, 182, 206, 255), u(48))
    # white card so the pattern doesn't eat the type
    d = ImageDraw.Draw(base)
    m = u(36)
    d.rounded_rectangle((m, m, W - m, H - m), radius=u(36), fill=(255, 250, 252, 245))
    title = event_title(u(76), HOT, WHITE, u(6))
    dates = date_chips(HOT, WHITE)
    def build(h):
        return kitty(int(h * 0.9), (255, 214, 226, 255), WHITE, HOT)
    stack_filled(base, title, dates, build, u(70))
    # offer sits inside the card, not a full-bleed banner
    offer = maru_line("オードブルあり", u(40), WHITE, HOT, u(4), tracking=u(2))
    pill_im = pill(offer, HOT, HOT, u(36), u(12))
    blit(base, pill_im, (W - pill_im.width) / 2, H - u(150))
    return finish(base, edge=HOT)


def flyer_hearts() -> Image.Image:
    print("hearts")
    base = Image.new("RGBA", (W, H), (255, 246, 250, 255))
    tile_hearts(base, (255, 170, 196, 80), u(70), u(28))
    title = event_title(u(78), HOT_DEEP, WHITE, u(7))
    tones = (HOT, (255, 122, 162, 255), (255, 96, 150, 255))
    heart_size = u(430)
    hearts = []
    for (md, jp, _en), tone in zip(DATES, tones):
        day = str(int(md.split(".")[1]))
        label = column(
            [
                maru_line(day, u(78), WHITE),
                maru_line(jp, u(32), WHITE),
            ]
        )
        hrt = heart_image(heart_size, tone)
        canvas = Image.new("RGBA", hrt.size, (0, 0, 0, 0))
        canvas.alpha_composite(hrt, (0, 0))
        canvas.alpha_composite(label, ((hrt.width - label.width) // 2, int(hrt.height * 0.36)))
        hearts.append(canvas)
    dates = row(hearts, u(4))
    if dates.width > W - u(24):
        scale = (W - u(24)) / dates.width
        dates = dates.resize((int(dates.width * scale), int(dates.height * scale)), Image.Resampling.LANCZOS)
    gap = u(28)
    y = u(36)
    blit(base, title, (W - title.width) / 2, y)
    y += title.height + gap
    face_h = H - u(250) - dates.height - y - gap
    face = bunny(max(u(280), face_h), WHITE, BUBBLE, RED, True)
    blit(base, face, (W - face.width) / 2, y)
    blit(base, dates, (W - dates.width) / 2, y + face.height + gap)
    offer_banner(base, HOT, WHITE)
    return finish(base, edge=HOT)


def flyer_side() -> Image.Image:
    print("side")
    base = Image.new("RGBA", (W, H), (255, 228, 240, 255))
    polka(base, (255, 255, 255, 150), u(42), u(9))
    d = ImageDraw.Draw(base)
    d.rounded_rectangle((u(22), u(22), W - u(22), H - u(22)), radius=u(36), outline=HOT, width=u(10))
    title = event_title(u(78), HOT_DEEP, WHITE, u(6))
    dates = date_chips(HOT, WHITE)
    def build(h):
        return kitty(int(h * 0.92), WHITE, (255, 196, 214, 255), HOT)
    stack_filled(base, title, dates, build, u(250))
    offer_banner(base, HOT, WHITE)
    return finish(base, edge=HOT)


def flyer_pop() -> Image.Image:
    print("pop")
    base = vgradient(W, H, [(0, (255, 120, 170)), (0.5, (255, 90, 150)), (1, (214, 70, 170))]).convert("RGBA")
    scatter_sparkles(base, (255, 255, 255, 230), 22, 9, u(18), u(40))
    tile_hearts(base, (255, 255, 255, 40), u(90), u(30))
    title = event_title(u(84), WHITE, (150, 20, 80, 255), u(8))
    dates = date_chips(WHITE, HOT_DEEP)
    def build(h):
        return bear(int(h * 0.9), (255, 214, 170, 255), WHITE, HOT)
    stack_filled(base, title, dates, build, u(230))
    offer_banner(base, (150, 20, 90, 255), WHITE)
    return finish(base, edge=(150, 20, 90, 255))


def flyer_tall() -> Image.Image:
    print("tall")
    base = Image.new("RGBA", (W, H), (255, 214, 230, 255))
    tile_hearts(base, (255, 255, 255, 90), u(72), u(26))
    title = event_title(u(80), WHITE, HOT_DEEP, u(7))
    dates = date_chips(WHITE, HOT_DEEP)
    def build(h):
        return bear(int(h * 0.92), (255, 186, 206, 255), WHITE, HOT)
    stack_filled(base, title, dates, build, u(230))
    offer_banner(base, HOT_DEEP, WHITE)
    return finish(base, edge=HOT_DEEP)


def flyer_classic() -> Image.Image:
    print("classic")
    base = Image.new("RGBA", (W, H), HOT)
    tile_hearts(base, (255, 255, 255, 50), u(72), u(24))
    d = ImageDraw.Draw(base)
    m = u(28)
    d.rounded_rectangle((m, m, W - m, H - m), radius=u(42), fill=(255, 250, 252, 255))
    title = event_title(u(72), HOT, WHITE, u(6))
    bow_im = bow(u(180), HOT, WHITE)
    dates = date_chips(HOT, WHITE)
    def build(h):
        face = bunny(int(h * 0.86), (255, 236, 242, 255), HOT, RED, True)
        return face
    # manual so the bow sits on the title
    gap = u(8)
    top = m + u(36)
    bottom = H - m - u(36)
    # measure
    face_h = bottom - top - title.height - bow_im.height // 2 - dates.height - u(150) - gap * 3
    face_h = max(u(300), face_h)
    face = build(face_h)
    y = top
    blit(base, bow_im, (W - bow_im.width) / 2, y)
    y += bow_im.height // 2
    blit(base, title, (W - title.width) / 2, y)
    y += title.height + gap
    blit(base, face, (W - face.width) / 2, y)
    y += face.height + gap
    blit(base, dates, (W - dates.width) / 2, y)
    y += dates.height + u(16)
    offer = pill(maru_line("オードブルあり", u(34), WHITE), HOT, HOT, u(32), u(12))
    blit(base, offer, (W - offer.width) / 2, min(y, bottom - offer.height))
    return finish(base, edge=HOT_DEEP)


FLYERS = (
    ("01_bunny", "うさサンタ", flyer_bunny),
    ("02_kitty", "ねこ", flyer_kitty),
    ("03_bear", "くま", flyer_bear),
    ("04_ribbon", "リボン", flyer_ribbon_bunny),
    ("05_gingham", "ギンガム", flyer_gingham),
    ("06_hearts", "ハート", flyer_hearts),
    ("07_side", "ドット", flyer_side),
    ("08_pop", "ポップ", flyer_pop),
    ("09_tall", "ピンクくま", flyer_tall),
    ("10_classic", "クラシック", flyer_classic),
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
    sheet = Image.new("RGB", (sheet_w, sheet_h), (255, 244, 248))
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
        draw.text((x, y + thumb_h + 8), label, font=label_font, fill=(140, 64, 88))
    sheet.save(dest, "PNG", optimize=True)


def build_pdf(paths: list[Path], dest: Path) -> None:
    pdf = pdfcanvas.Canvas(str(dest), pagesize=A4)
    pdf.setTitle("クリスマスイベント フライヤー見本")
    pw, ph = A4
    for path in paths:
        pdf.drawImage(str(path), 0, 0, pw, ph, preserveAspectRatio=True, anchor="c", mask="auto")
        pdf.showPage()
    pdf.save()


def check_glyphs() -> None:
    needed = "クリスマスイベントオードブルあり木金土月日（）・"
    fnt = font("mincho", 64)
    missing = [ch for ch in needed if fnt.getbbox(ch) is None]
    if missing:
        print("missing glyphs:", "".join(missing))


def main() -> None:
    t0 = time.time()
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    for old in OUT_DIR.glob("*"):
        if old.suffix.lower() in {".png", ".pdf"}:
            old.unlink()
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
    pdf_path = OUT_DIR / "christmas-event-flyers.pdf"
    build_pdf([p for p, _ in saved], pdf_path)
    print(f"contact {contact}")
    print(f"pdf {pdf_path}")
    print(f"done in {time.time() - t0:.1f}s  size {W}x{H}")


if __name__ == "__main__":
    main()
