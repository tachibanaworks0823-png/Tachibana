#!/usr/bin/env python3
"""キャバクラ張り出し用・クリスマス限定特別オードブル A4 フライヤー"""

from pathlib import Path

from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont
from reportlab.lib.pagesizes import A4
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas

ROOT = Path(__file__).resolve().parent
ASSETS = ROOT / "assets"
OUT_PDF = ROOT / "クリスマス限定特別オードブル_フライヤー.pdf"
OUT_PREVIEW = ROOT / "クリスマス限定特別オードブル_フライヤー_preview.png"

FONT_PATH = "/usr/share/fonts/truetype/wqy/wqy-microhei.ttc"
pdfmetrics.registerFont(TTFont("JP", FONT_PATH, subfontIndex=0))

# A4 points
PAGE_W, PAGE_H = A4

# Palette — cabaret night + Christmas (deep black, crimson, gold)
BG = (12, 8, 10)
PANEL = (28, 12, 16)
PANEL_EDGE = (90, 28, 38)
CRIMSON = (168, 28, 48)
CRIMSON_BRIGHT = (210, 45, 70)
GOLD = (212, 175, 95)
GOLD_LIGHT = (242, 220, 160)
CREAM = (250, 244, 236)
MUTED = (180, 160, 150)

ITEMS_2000 = [
    ("カプレーゼ", ASSETS / "01-caprese.jpg"),
    ("生ハムとたまごのピッツァ風", ASSETS / "02-prosciutto-egg-pizza.jpg"),
    ("生ハムとクリームチーズ", ASSETS / "03-prosciutto-cream-cheese.jpg"),
]
ITEMS_3000 = [
    ("海老のカクテル", ASSETS / "04-shrimp-cocktail.jpg"),
    ("ローストビーフ", ASSETS / "05-roast-beef.jpg"),
    ("いちご盛り", ASSETS / "06-strawberry.jpg"),
]


def load_font(size: float) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(FONT_PATH, size=size, index=0)


def cover_crop(path: Path, size: tuple[int, int]) -> Image.Image:
    """Center-crop to fill target size."""
    img = Image.open(path).convert("RGB")
    tw, th = size
    sw, sh = img.size
    scale = max(tw / sw, th / sh)
    nw, nh = int(sw * scale + 0.5), int(sh * scale + 0.5)
    img = img.resize((nw, nh), Image.Resampling.LANCZOS)
    left = (nw - tw) // 2
    top = (nh - th) // 2
    img = img.crop((left, top, left + tw, top + th))
    # Slight warmth / contrast for print punch
    img = ImageEnhance.Color(img).enhance(1.08)
    img = ImageEnhance.Contrast(img).enhance(1.06)
    return img


def rounded_mask(size: tuple[int, int], radius: int) -> Image.Image:
    mask = Image.new("L", size, 0)
    d = ImageDraw.Draw(mask)
    d.rounded_rectangle((0, 0, size[0] - 1, size[1] - 1), radius=radius, fill=255)
    return mask


def draw_vignette(base: Image.Image) -> None:
    w, h = base.size
    overlay = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(overlay)
    for i in range(90):
        alpha = int(70 * (i / 90) ** 1.6)
        d.rectangle((i, i, w - 1 - i, h - 1 - i), outline=(0, 0, 0, alpha))
    base.alpha_composite(overlay)


def draw_gold_line(d: ImageDraw.ImageDraw, y: int, x0: int, x1: int, width: int = 2) -> None:
    d.line([(x0, y), (x1, y)], fill=GOLD + (220,), width=width)
    d.line([(x0, y + width + 1), (x1, y + width + 1)], fill=CRIMSON + (120,), width=1)


def text_size(font: ImageFont.FreeTypeFont, text: str) -> tuple[int, int]:
    bbox = font.getbbox(text)
    return bbox[2] - bbox[0], bbox[3] - bbox[1]


def fit_text(
    draw: ImageDraw.ImageDraw,
    text: str,
    font: ImageFont.FreeTypeFont,
    box: tuple[int, int, int, int],
    fill,
) -> None:
    x0, y0, x1, y1 = box
    max_w = x1 - x0
    # Wrap by characters for Japanese
    lines: list[str] = []
    current = ""
    for ch in text:
        trial = current + ch
        if text_size(font, trial)[0] <= max_w:
            current = trial
        else:
            if current:
                lines.append(current)
            current = ch
    if current:
        lines.append(current)
    line_h = text_size(font, "あ")[1] + 6
    total_h = line_h * len(lines)
    y = y0 + max(0, (y1 - y0 - total_h) // 2)
    for line in lines:
        tw, _ = text_size(font, line)
        x = x0 + (max_w - tw) // 2
        draw.text((x, y), line, font=font, fill=fill)
        y += line_h


def build_preview(scale: int = 3) -> Image.Image:
    """Compose high-res RGB preview (A4 @ scale*72 dpi approx via points*scale)."""
    w, h = int(PAGE_W * scale), int(PAGE_H * scale)
    img = Image.new("RGBA", (w, h), BG + (255,))
    d = ImageDraw.Draw(img, "RGBA")

    # Soft radial glow behind header
    glow = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    cx, cy = w // 2, int(h * 0.12)
    for r, a in ((int(380 * scale / 3), 50), (int(260 * scale / 3), 70), (int(140 * scale / 3), 90)):
        gd.ellipse((cx - r, cy - r // 2, cx + r, cy + r // 2), fill=(CRIMSON[0], 20, 30, a))
    img = Image.alpha_composite(img, glow.filter(ImageFilter.GaussianBlur(40)))
    d = ImageDraw.Draw(img, "RGBA")

    margin = int(22 * scale)
    content_w = w - margin * 2

    # Top accent bar
    d.rectangle((0, 0, w, int(8 * scale)), fill=CRIMSON + (255,))
    d.rectangle((0, int(8 * scale), w, int(11 * scale)), fill=GOLD + (255,))

    # Header
    eyebrow = load_font(12 * scale)
    title = load_font(36 * scale)
    sub = load_font(12 * scale)
    price_font = load_font(34 * scale)
    price_label = load_font(13 * scale)
    item_font = load_font(12 * scale)
    foot_font = load_font(10 * scale)

    ey = "CHRISTMAS LIMITED SPECIAL"
    ew, eh = text_size(eyebrow, ey)
    d.text(((w - ew) // 2, int(28 * scale)), ey, font=eyebrow, fill=GOLD)

    # Decorative diamonds
    star_y = int(34 * scale)
    for sx in (margin + int(20 * scale), w - margin - int(20 * scale)):
        d.polygon(
            [
                (sx, star_y - 6 * scale),
                (sx + 5 * scale, star_y),
                (sx, star_y + 6 * scale),
                (sx - 5 * scale, star_y),
            ],
            fill=GOLD,
        )

    main = "クリスマス限定"
    mw, mh = text_size(title, main)
    d.text(((w - mw) // 2, int(48 * scale)), main, font=title, fill=CREAM)

    main2 = "特別オードブル"
    m2w, m2h = text_size(title, main2)
    d.text(((w - m2w) // 2, int(48 * scale) + mh + int(4 * scale)), main2, font=title, fill=GOLD_LIGHT)

    tag = "店内限定　｜　今夜の席を華やかに"
    tw, th = text_size(sub, tag)
    tag_y = int(48 * scale) + mh + m2h + int(14 * scale)
    d.text(((w - tw) // 2, tag_y), tag, font=sub, fill=MUTED)

    draw_gold_line(d, tag_y + th + int(12 * scale), margin + int(40 * scale), w - margin - int(40 * scale), width=2)

    # Two course panels
    panel_top = tag_y + th + int(24 * scale)
    gap = int(14 * scale)
    panel_w = (content_w - gap) // 2
    panel_h = h - panel_top - margin - int(34 * scale)

    courses = [
        ("¥2,000", "コース", ITEMS_2000, margin),
        ("¥3,000", "コース", ITEMS_3000, margin + panel_w + gap),
    ]

    photo_pad = int(12 * scale)
    header_h = int(64 * scale)
    name_h = int(38 * scale)
    inner_gap = int(10 * scale)
    usable = panel_h - header_h - photo_pad * 2 - inner_gap * 2
    cell_h = usable // 3
    photo_h = cell_h - name_h
    photo_w = panel_w - photo_pad * 2

    for price, label, items, px in courses:
        # Panel background
        panel = Image.new("RGBA", (panel_w, panel_h), PANEL + (245,))
        pd = ImageDraw.Draw(panel, "RGBA")
        # Border
        pd.rounded_rectangle(
            (0, 0, panel_w - 1, panel_h - 1),
            radius=int(10 * scale),
            outline=PANEL_EDGE + (255,),
            width=max(2, scale),
        )
        pd.rounded_rectangle(
            (int(3 * scale), int(3 * scale), panel_w - 1 - int(3 * scale), panel_h - 1 - int(3 * scale)),
            radius=int(8 * scale),
            outline=GOLD + (90,),
            width=1,
        )
        # Price header band
        pd.rectangle((0, 0, panel_w, header_h), fill=CRIMSON + (255,))
        pd.rectangle((0, header_h - int(3 * scale), panel_w, header_h), fill=GOLD + (255,))

        pw, ph = text_size(price_font, price)
        pd.text(((panel_w - pw) // 2, int(8 * scale)), price, font=price_font, fill=CREAM)
        lw, lh = text_size(price_label, label)
        pd.text(((panel_w - lw) // 2, int(8 * scale) + ph + int(2 * scale)), label, font=price_label, fill=GOLD_LIGHT)

        y = header_h + photo_pad
        for name, path in items:
            photo = cover_crop(path, (photo_w, photo_h))
            photo_rgba = photo.convert("RGBA")
            mask = rounded_mask((photo_w, photo_h), radius=int(6 * scale))
            framed = Image.new("RGBA", (photo_w, photo_h), (0, 0, 0, 0))
            framed.paste(photo_rgba, (0, 0), mask)
            # Gold thin frame
            fd = ImageDraw.Draw(framed, "RGBA")
            fd.rounded_rectangle(
                (0, 0, photo_w - 1, photo_h - 1),
                radius=int(6 * scale),
                outline=GOLD + (160,),
                width=max(1, scale // 2),
            )
            panel.alpha_composite(framed, (photo_pad, y))
            name_box = (
                photo_pad,
                y + photo_h + int(4 * scale),
                panel_w - photo_pad,
                y + photo_h + name_h - int(2 * scale),
            )
            fit_text(pd, name, item_font, name_box, CREAM)
            y += cell_h + inner_gap

        img.alpha_composite(panel, (px, panel_top))

    # Footer
    foot = "※写真はイメージです　｜　数量限定・なくなり次第終了"
    fw, fh = text_size(foot_font, foot)
    d = ImageDraw.Draw(img, "RGBA")
    d.text(((w - fw) // 2, h - margin - fh), foot, font=foot_font, fill=MUTED)

    # Bottom accent
    d.rectangle((0, h - int(8 * scale), w, h), fill=CRIMSON + (255,))
    d.rectangle((0, h - int(11 * scale), w, h - int(8 * scale)), fill=GOLD + (255,))

    draw_vignette(img)
    return img.convert("RGB")


def export_pdf(preview: Image.Image) -> None:
    """Embed the composed preview into a true A4 PDF."""
    c = canvas.Canvas(str(OUT_PDF), pagesize=A4)
    c.drawImage(ImageReader(preview), 0, 0, width=PAGE_W, height=PAGE_H, preserveAspectRatio=False, mask="auto")
    c.showPage()
    c.save()


def main() -> None:
    preview = build_preview(scale=3)
    preview.save(OUT_PREVIEW, "PNG", optimize=True)
    export_pdf(preview)
    print(f"Wrote {OUT_PDF}")
    print(f"Wrote {OUT_PREVIEW}")


if __name__ == "__main__":
    main()
