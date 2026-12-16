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
# 10 flyers — cute Christmas event
# ---------------------------------------------------------------------------

PINK = (232, 98, 132, 255)
PINK_SOFT = (255, 186, 204, 255)
ROSE = (168, 64, 96, 255)
INK = (98, 52, 68, 255)
WHITE = (255, 255, 255, 255)
MINT = (78, 168, 146, 255)
MINT_DEEP = (46, 122, 108, 255)
LAV = (132, 104, 186, 255)
PEACH = (214, 96, 86, 255)
SKY = (58, 112, 168, 255)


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
    out = im.resize((size, size), Image.Resampling.LANCZOS)
    return crop_alpha(out, 0)


def event_title(size: int, fill, gap: int | None = None) -> Image.Image:
    gap = u(2) if gap is None else gap
    return column(
        [
            render("クリスマス", "gothic_black", size, fill, tracking=u(1)),
            gap,
            render("イベント", "gothic_black", size, fill, tracking=u(4)),
        ]
    )


def offer_pill(bg, fg, size=34) -> Image.Image:
    return pill(
        render("オードブルあり", "gothic_black", u(size), fg, tracking=u(2)),
        bg,
        bg,
        u(40),
        u(16),
    )


def date_bubbles(fill, num_c, dow_c, diameter: int) -> Image.Image:
    bubbles = []
    for md, jp, _en in DATES:
        m, d = md.split(".")
        label = column(
            [
                render(f"{int(m)}/{int(d)}", "gothic_black", u(34), num_c, features=LINING),
                u(2),
                render(jp, "gothic_b", u(26), dow_c),
            ]
        )
        bub = Image.new("RGBA", (diameter, diameter), (0, 0, 0, 0))
        ImageDraw.Draw(bub).ellipse((3, 3, diameter - 4, diameter - 4), fill=fill)
        bub.alpha_composite(label, ((diameter - label.width) // 2, (diameter - label.height) // 2))
        bubbles.append(bub)
    return row(bubbles, u(24))


def scatter_hearts(base, color, n, seed, rmin, rmax) -> None:
    rng = random.Random(seed)
    for _ in range(n):
        r = rng.randint(rmin, rmax)
        im = heart_image(r, color)
        x = rng.randint(-20, W - 10)
        y = rng.randint(-20, H - 10)
        blit(base, im, x, y, quiet=True)


def scatter_stars(base, color, n, seed, rmin, rmax) -> None:
    rng = random.Random(seed)
    for _ in range(n):
        r = rng.randint(rmin, rmax)
        im = star_image(r, max(3, r // 2), color)
        blit(base, im, rng.randint(0, W), rng.randint(0, H), quiet=True)


def round_frame(base, margin, radius, color, width=4) -> None:
    d = ImageDraw.Draw(base)
    d.rounded_rectangle(
        (margin, margin, W - 1 - margin, H - 1 - margin),
        radius=radius,
        outline=color,
        width=width,
    )


def flyer_strawberry() -> Image.Image:
    print("strawberry")
    base = vgradient(W, H, [(0, (255, 236, 242)), (1, (255, 210, 222))]).convert("RGBA")
    scatter_hearts(base, (255, 170, 190, 90), 14, 1, u(18), u(46))
    place_zones(
        base,
        W / 2,
        u(120),
        H - u(120),
        [
            heart_image(u(54), PINK),
            u(12),
            event_title(u(78), ROSE),
        ],
        [date_bubbles(WHITE, ROSE, PINK, u(250))],
        [offer_pill(PINK, WHITE, 36), u(14), render("12月24日・25日・26日", "gothic", u(24), INK)],
    )
    round_frame(base, u(36), u(36), PINK, 4)
    return finish(base, edge=(255, 180, 198))


def flyer_mint() -> Image.Image:
    print("mint")
    base = vgradient(W, H, [(0, (236, 250, 246)), (1, (214, 238, 228))]).convert("RGBA")
    blit(base, snow_layer(7), 0, 0, quiet=True)
    title = event_title(u(72), MINT_DEEP)
    card = Image.new("RGBA", (title.width + u(80), title.height + u(56)), (0, 0, 0, 0))
    ImageDraw.Draw(card).rounded_rectangle((0, 0, card.width - 1, card.height - 1), radius=u(28), fill=WHITE)
    card.alpha_composite(title, ((card.width - title.width) // 2, (card.height - title.height) // 2))
    place_zones(
        base,
        W / 2,
        u(110),
        H - u(110),
        [star_image(u(22), u(9), MINT), u(16), card],
        [inline_dates(MINT_DEEP, MINT, u(58), u(32), u(26), MINT)],
        [offer_pill(MINT, WHITE, 34)],
    )
    round_frame(base, u(34), u(40), MINT, 4)
    return finish(base, edge=(186, 220, 208))


def flyer_ribbon() -> Image.Image:
    print("ribbon")
    base = vgradient(W, H, [(0, (255, 248, 244)), (1, (255, 236, 228))]).convert("RGBA")
    band_h = u(560)
    d = ImageDraw.Draw(base)
    d.rectangle((0, 0, W, band_h), fill=(232, 96, 122, 255))
    d.polygon([(0, band_h), (W // 2, band_h + u(46)), (W, band_h)], fill=(232, 96, 122, 255))
    title = event_title(u(76), WHITE)
    blit(base, title, (W - title.width) / 2, u(150))
    lines = []
    for md, jp, _en in DATES:
        m, day = md.split(".")
        lines.append(
            row(
                [
                    heart_image(u(28), PINK),
                    render(f"{int(m)}月{int(day)}日（{jp}）", "gothic_b", u(40), INK, tracking=u(1)),
                ],
                u(16),
            )
        )
    block = column(spaced(lines, u(28)))
    offer = offer_pill((232, 96, 122, 255), WHITE, 34)
    group = column([block, u(36), offer])
    blit(base, group, (W - group.width) / 2, band_h + u(90) + max(0, (H - band_h - u(160) - group.height) / 2))
    return finish(base, edge=(232, 160, 176))


def flyer_lavender() -> Image.Image:
    print("lavender")
    base = vgradient(W, H, [(0, (244, 236, 255)), (1, (228, 214, 246))]).convert("RGBA")
    big = heart_image(u(520), (210, 180, 230, 70))
    blit(base, big, (W - big.width) / 2, u(180), quiet=True)
    scatter_stars(base, (180, 150, 220, 140), 18, 4, u(8), u(18))
    place_zones(
        base,
        W / 2,
        u(120),
        H - u(120),
        [event_title(u(74), LAV)],
        [date_bubbles((255, 255, 255, 230), LAV, (176, 120, 190, 255), u(246))],
        [offer_pill(LAV, WHITE, 34)],
    )
    round_frame(base, u(34), u(42), (180, 150, 214, 255), 4)
    return finish(base, edge=(200, 180, 224))


def flyer_candy() -> Image.Image:
    print("candy")
    base = Image.new("RGBA", (W, H), (255, 248, 250, 255))
    colors = ((255, 143, 171, 255), (120, 196, 176, 255), (176, 150, 224, 255))
    circles = []
    for (md, jp, _en), color in zip(DATES, colors):
        day = str(int(md.split(".")[1]))
        label = column(
            [
                render("12月", "gothic_b", u(22), WHITE),
                u(2),
                render(day, "gothic_black", u(92), WHITE, features=LINING),
                u(2),
                render(jp, "gothic_black", u(32), WHITE),
            ]
        )
        dia = u(340)
        bub = Image.new("RGBA", (dia, dia), (0, 0, 0, 0))
        ImageDraw.Draw(bub).ellipse((4, 4, dia - 5, dia - 5), fill=color)
        bub.alpha_composite(label, ((dia - label.width) // 2, (dia - label.height) // 2))
        circles.append(bub)
    place_zones(
        base,
        W / 2,
        u(100),
        H - u(90),
        [event_title(u(70), ROSE)],
        [column(spaced(circles, u(22)))],
        [offer_pill(ROSE, WHITE, 34)],
    )
    round_frame(base, u(28), u(32), PINK_SOFT, 3)
    return finish(base, edge=(255, 200, 214))


def flyer_sky() -> Image.Image:
    print("sky")
    base = vgradient(W, H, [(0, (226, 242, 255)), (1, (196, 224, 246))]).convert("RGBA")
    clouds = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    cd = ImageDraw.Draw(clouds)
    rng = random.Random(6)
    for _ in range(9):
        x = rng.randint(-40, W)
        y = rng.randint(40, H - 40)
        w = rng.randint(u(160), u(340))
        h = rng.randint(u(70), u(130))
        cd.ellipse((x, y, x + w, y + h), fill=(255, 255, 255, 150))
    blit(base, clouds.filter(ImageFilter.GaussianBlur(u(6))), 0, 0, quiet=True)
    cards = []
    for md, jp, _en in DATES:
        m, d = md.split(".")
        label = column(
            [
                render(f"{int(m)}/{int(d)}", "gothic_black", u(40), SKY, features=LINING),
                u(4),
                render(jp, "gothic_b", u(28), (120, 160, 200, 255)),
            ]
        )
        w, h = label.width + u(70), label.height + u(48)
        card = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        ImageDraw.Draw(card).rounded_rectangle((0, 0, w - 1, h - 1), radius=u(24), fill=WHITE)
        card.alpha_composite(label, ((w - label.width) // 2, (h - label.height) // 2))
        cards.append(card)
    place_zones(
        base,
        W / 2,
        u(110),
        H - u(110),
        [event_title(u(72), SKY)],
        [row(cards, u(18))],
        [offer_pill(SKY, WHITE, 34)],
    )
    round_frame(base, u(32), u(36), (140, 186, 220, 255), 4)
    return finish(base, edge=(170, 206, 230))


def flyer_peach() -> Image.Image:
    print("peach")
    base = vgradient(W, H, [(0, (255, 242, 232)), (1, (255, 220, 204))]).convert("RGBA")
    scatter_hearts(base, (255, 186, 160, 100), 10, 9, u(16), u(36))
    place_zones(
        base,
        W / 2,
        u(120),
        H - u(110),
        [
            render("Christmas", "script", u(96), PEACH),
            u(8),
            event_title(u(64), (150, 64, 62, 255)),
        ],
        [inline_dates((150, 64, 62, 255), PEACH, u(60), u(32), u(22), PEACH)],
        [offer_pill(PEACH, WHITE, 34)],
    )
    round_frame(base, u(34), u(40), (232, 140, 120, 255), 4)
    return finish(base, edge=(240, 190, 170))


def flyer_vertical_cute() -> Image.Image:
    print("vertical-cute")
    base = vgradient(W, H, [(0, (255, 236, 244)), (1, (255, 214, 226))]).convert("RGBA")
    scatter_hearts(base, (255, 170, 190, 80), 12, 8, u(16), u(40))
    title = vertical_text("クリスマスイベント", font("gothic_black", u(72)), ROSE, step=u(92))
    title_x = W - u(180) - title.width
    title_y = max(u(120), (H - title.height) // 2)
    blit(base, title, title_x, title_y)
    d = ImageDraw.Draw(base)
    line_x = title_x - u(36)
    d.line((line_x, title_y, line_x, title_y + title.height), fill=PINK, width=3)
    dates = []
    for md, jp, _en in DATES:
        m, day = md.split(".")
        dates.append(render(f"{int(m)}/{int(day)}  {jp}", "gothic_black", u(48), INK, features=LINING))
    block = column(
        [
            render("12月", "gothic_b", u(28), PINK, tracking=u(4)),
            u(16),
            column(spaced(dates, u(20))),
            u(28),
            offer_pill(PINK, WHITE, 30),
        ]
    )
    left_cx = line_x * 0.46
    y = title_y + (title.height - block.height) / 2
    blit(base, block, left_cx - block.width / 2, y)
    return finish(base, edge=(255, 180, 198))


def flyer_stickers() -> Image.Image:
    print("stickers")
    base = Image.new("RGBA", (W, H), (255, 252, 253, 255))
    scatter_stars(base, (255, 170, 190, 160), 10, 11, u(8), u(16))
    scatter_stars(base, (140, 196, 180, 160), 8, 12, u(8), u(14))
    colors = ((255, 228, 236, 255), (226, 246, 238, 255), (236, 228, 250, 255))
    inks = (ROSE, MINT_DEEP, LAV)
    angles = (-7, 5, -4)
    stickers = []
    for (md, jp, _en), bg, fg, ang in zip(DATES, colors, inks, angles):
        m, d = md.split(".")
        label = column(
            [
                render(f"{int(m)}/{int(d)}", "gothic_black", u(48), fg, features=LINING),
                u(6),
                render(jp, "gothic_black", u(36), fg),
            ]
        )
        w, h = u(390), u(240)
        card = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        ImageDraw.Draw(card).rounded_rectangle((2, 2, w - 3, h - 3), radius=u(28), fill=bg, outline=fg, width=3)
        card.alpha_composite(label, ((w - label.width) // 2, (h - label.height) // 2))
        stickers.append(crop_alpha(card.rotate(ang, expand=True, resample=Image.Resampling.BICUBIC), 2))
    place_zones(
        base,
        W / 2,
        u(90),
        H - u(90),
        [event_title(u(68), ROSE)],
        [column(spaced(stickers, u(16)))],
        [offer_pill(ROSE, WHITE, 34)],
    )
    return finish(base, edge=(255, 210, 220))


def flyer_cane() -> Image.Image:
    print("cane")
    base = Image.new("RGBA", (W, H), (255, 250, 250, 255))
    head = u(430)
    foot = u(280)
    d = ImageDraw.Draw(base)
    d.rectangle((0, 0, W, head), fill=(214, 64, 84, 255))
    d.rectangle((0, H - foot, W, H), fill=(214, 64, 84, 255))
    # soft candy stripes in the header
    stripe = Image.new("RGBA", (W, head), (0, 0, 0, 0))
    sd = ImageDraw.Draw(stripe)
    for i in range(-head, W, u(36)):
        sd.line((i, 0, i + head, head), fill=(255, 255, 255, 38), width=u(14))
    blit(base, stripe, 0, 0, quiet=True)
    title = event_title(u(64), WHITE)
    blit(base, title, (W - title.width) / 2, (head - title.height) / 2)
    cards = []
    for md, jp, _en in DATES:
        m, day = md.split(".")
        label = column(
            [
                render(f"{int(m)}/{int(day)}", "gothic_black", u(52), (214, 64, 84, 255), features=LINING),
                u(4),
                render(jp, "gothic_b", u(30), INK),
            ]
        )
        w, h = label.width + u(64), label.height + u(40)
        card = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        ImageDraw.Draw(card).rounded_rectangle(
            (1, 1, w - 2, h - 2), radius=u(22), fill=WHITE, outline=(214, 64, 84, 255), width=3
        )
        card.alpha_composite(label, ((w - label.width) // 2, (h - label.height) // 2))
        cards.append(card)
    row_im = row(cards, u(16))
    mid_top = head + u(30)
    mid_bot = H - foot - u(20)
    blit(base, row_im, (W - row_im.width) / 2, mid_top + (mid_bot - mid_top - row_im.height) / 2)
    offer = render("オードブルあり", "gothic_black", u(40), WHITE, tracking=u(3))
    blit(base, offer, (W - offer.width) / 2, H - foot + (foot - offer.height) / 2)
    return finish(base, edge=(214, 120, 130))


FLYERS = (
    ("01_strawberry", "いちご", flyer_strawberry),
    ("02_mint", "ミント", flyer_mint),
    ("03_ribbon", "リボン", flyer_ribbon),
    ("04_lavender", "ラベンダー", flyer_lavender),
    ("05_candy", "キャンディ", flyer_candy),
    ("06_sky", "そら", flyer_sky),
    ("07_peach", "ピーチ", flyer_peach),
    ("08_vertical", "縦書き", flyer_vertical_cute),
    ("09_stickers", "ステッカー", flyer_stickers),
    ("10_cane", "赤白", flyer_cane),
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
