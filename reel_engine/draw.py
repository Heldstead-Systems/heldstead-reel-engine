"""Low level drawing helpers: palette, fonts, text fit, icons, background."""

from __future__ import annotations

import math
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

W, H = 1080, 1920
MARGIN = 84
CONTENT_W = W - 2 * MARGIN
CONTENT_TOP = 300
CONTENT_BOTTOM = 1500
FOOTER_Y = 1560
FPS = 30

FONT_DIR = Path(__file__).resolve().parent.parent / "assets" / "fonts"
BRAND_DIR = Path(__file__).resolve().parent.parent / "brand"
MARK_PATH = BRAND_DIR / "heldstead-mark.png"

# Heldstead brand colours.
BRAND_NAVY = "#0E1F33"
BRAND_OFFWHITE = "#F5F1E8"
BRAND_AMBER = "#F0A500"
BRAND_DARK_AMBER = "#B57A00"
BRAND_SLATE = "#5C6F84"
FONT_FILES = {
    "medium": "barlow/Barlow-Medium.ttf",
    "semibold": "barlow/Barlow-SemiBold.ttf",
    "bold": "barlow/Barlow-Bold.ttf",
    "extrabold": "barlow/Barlow-ExtraBold.ttf",
    "mono": "space-mono/SpaceMono-Regular.ttf",
    "monobold": "space-mono/SpaceMono-Bold.ttf",
}

DEFAULT_THEME = {
    "bg_top": BRAND_NAVY,          # Ink Navy
    "bg_bottom": "#0A1828",       # Ink Navy, a shade deeper for the gradient
    "text": BRAND_OFFWHITE,        # Off-white text
    "body": BRAND_OFFWHITE,        # Off-white body text
    "muted": BRAND_SLATE,          # Slate footnotes
    "accent": BRAND_AMBER,         # Amber highlights
    "secondary": BRAND_DARK_AMBER,  # Dark Amber secondary lines
    "accent_ink": BRAND_NAVY,      # Ink Navy on amber fills
    "card": "#132A40",
    "card_featured": "#183451",
    "border": "#294666",
    "track": "#1B334C",
    "glow": "#1E4A80",
}


def hex_to_rgb(value: str) -> tuple[int, int, int]:
    value = value.strip().lstrip("#")
    if len(value) == 3:
        value = "".join(c * 2 for c in value)
    if len(value) != 6:
        raise ValueError(f"Bad colour: {value!r}")
    return tuple(int(value[i : i + 2], 16) for i in (0, 2, 4))  # type: ignore[return-value]


def mix(a: tuple[int, int, int], b: tuple[int, int, int], f: float) -> tuple[int, int, int]:
    return tuple(int(round(a[i] + (b[i] - a[i]) * f)) for i in range(3))  # type: ignore[return-value]


def rgba(rgb: tuple[int, int, int], alpha: int = 255) -> tuple[int, int, int, int]:
    return (rgb[0], rgb[1], rgb[2], alpha)


def resolve_theme(overrides: dict | None = None) -> dict[str, tuple[int, int, int]]:
    theme = dict(DEFAULT_THEME)
    if overrides:
        theme.update({k: v for k, v in overrides.items() if v})
    return {k: hex_to_rgb(v) for k, v in theme.items()}


@lru_cache(maxsize=256)
def font(weight: str, size: int) -> ImageFont.FreeTypeFont:
    path = FONT_DIR / FONT_FILES[weight]
    if not path.exists():
        raise FileNotFoundError(f"Font missing: {path}. Keep the assets/fonts folder in the repo.")
    return ImageFont.truetype(str(path), int(size))


def clamp(x: float, lo: float = 0.0, hi: float = 1.0) -> float:
    return max(lo, min(hi, x))


def ease_out(x: float) -> float:
    x = clamp(x)
    return 1.0 - (1.0 - x) ** 3


def ease_in_out(x: float) -> float:
    x = clamp(x)
    return 3 * x * x - 2 * x * x * x


def progress(t: float, start: float, length: float) -> float:
    """Linear 0..1 progress of t through [start, start + length]."""
    if length <= 0:
        return 1.0 if t >= start else 0.0
    return clamp((t - start) / length)


def wrap_text(text: str, fnt: ImageFont.FreeTypeFont, max_width: float) -> list[str]:
    """Greedy word wrap. Long single words are split by character."""
    lines: list[str] = []
    for paragraph in str(text).split("\n"):
        words = paragraph.split()
        if not words:
            lines.append("")
            continue
        current = words[0]
        for word in words[1:]:
            trial = current + " " + word
            if fnt.getlength(trial) <= max_width:
                current = trial
            else:
                lines.append(current)
                current = word
        lines.append(current)
    # Hard split any line that is still too wide (single long word).
    out: list[str] = []
    for line in lines:
        while fnt.getlength(line) > max_width and len(line) > 1:
            cut = len(line)
            while cut > 1 and fnt.getlength(line[:cut]) > max_width:
                cut -= 1
            out.append(line[:cut])
            line = line[cut:]
        out.append(line)
    return out


def fit_text(
    text: str,
    weight: str,
    max_width: float,
    start_size: int,
    min_size: int,
    max_lines: int,
    step: int = 2,
) -> tuple[ImageFont.FreeTypeFont, list[str], int]:
    """Find the largest font size where text wraps into max_lines."""
    size = start_size
    while True:
        fnt = font(weight, size)
        lines = wrap_text(text, fnt, max_width)
        if len(lines) <= max_lines or size <= min_size:
            if len(lines) > max_lines:
                # Keep only max_lines lines, with an ellipsis on the last one.
                keep = lines[:max_lines]
                last = keep[-1].rstrip()
                while last and fnt.getlength(last + "...") > max_width:
                    last = last[:-1].rstrip()
                keep[-1] = last + "..."
                lines = keep
            return fnt, lines, size
        size -= step


def line_height(size: int, spacing: float) -> int:
    return int(round(size * spacing))


def draw_lines(
    draw: ImageDraw.ImageDraw,
    lines: list[str],
    fnt: ImageFont.FreeTypeFont,
    x: float,
    y: float,
    fill: tuple,
    spacing: float,
    max_chars: int | None = None,
    anchor_x: str = "l",
) -> float:
    """Draw wrapped lines from y (top). Returns the next y below the block.

    max_chars limits how many characters are drawn in total (typewriter).
    anchor_x: "l" left, "m" centre, "r" right. x is the anchor point.
    """
    lh = line_height(fnt.size, spacing)
    remaining = max_chars
    for i, line in enumerate(lines):
        shown = line
        if remaining is not None:
            if remaining <= 0:
                break
            shown = line[:remaining]
            remaining -= len(line) + 1
        if shown:
            draw.text((x, y + i * lh), shown, font=fnt, fill=fill, anchor=anchor_x + "a")
    return y + len(lines) * lh


def draw_tracked(
    draw: ImageDraw.ImageDraw,
    text: str,
    xy: tuple[float, float],
    fnt: ImageFont.FreeTypeFont,
    fill: tuple,
    tracking: float = 4.0,
    anchor: str = "l",
) -> float:
    """Draw text with extra letter spacing. Returns the drawn width."""
    widths = [fnt.getlength(ch) for ch in text]
    total = sum(widths) + tracking * max(0, len(text) - 1)
    x, y = xy
    if anchor == "m":
        x -= total / 2
    elif anchor == "r":
        x -= total
    for ch, w in zip(text, widths):
        draw.text((x, y), ch, font=fnt, fill=fill, anchor="la")
        x += w + tracking
    return total


def fade_paste(dest: Image.Image, src: Image.Image, xy: tuple[float, float], alpha: float = 1.0) -> None:
    """Alpha-composite src onto RGBA dest at xy with an extra fade factor."""
    alpha = clamp(alpha)
    if alpha <= 0:
        return
    if alpha < 0.999:
        src = src.copy()
        src.putalpha(src.getchannel("A").point(lambda v: int(v * alpha)))
    dest.alpha_composite(src, (int(round(xy[0])), int(round(xy[1]))))


@lru_cache(maxsize=8)
def make_background(theme_items: tuple) -> Image.Image:
    """Dark navy gradient with a soft glow and a faint grid. Cached per theme."""
    theme = dict(theme_items)
    small = Image.new("RGB", (1, 96))
    top, bottom = theme["bg_top"], theme["bg_bottom"]
    for y in range(96):
        small.putpixel((0, y), mix(top, bottom, y / 95.0))
    bg = small.resize((W, H), Image.BICUBIC)

    # Soft accent-tinted glow, top right.
    size = 1500
    grad = Image.radial_gradient("L").resize((size, size), Image.BICUBIC)
    mask = grad.point(lambda v: int(((255 - v) / 255.0) ** 2 * 0.34 * 255))
    glow = Image.new("RGB", (size, size), theme["glow"])
    bg.paste(glow, (W - 980, -520), mask)

    # Small accent glow, bottom left.
    size2 = 1100
    grad2 = Image.radial_gradient("L").resize((size2, size2), Image.BICUBIC)
    mask2 = grad2.point(lambda v: int(((255 - v) / 255.0) ** 2 * 0.10 * 255))
    glow2 = Image.new("RGB", (size2, size2), theme["accent"])
    bg.paste(glow2, (-520, H - 760), mask2)

    # Faint grid so flat areas do not look empty.
    grid = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    gdraw = ImageDraw.Draw(grid)
    for x in range(0, W + 1, 90):
        gdraw.line([(x, 0), (x, H)], fill=(255, 255, 255, 9), width=1)
    for y in range(0, H + 1, 90):
        gdraw.line([(0, y), (W, y)], fill=(255, 255, 255, 9), width=1)
    return Image.alpha_composite(bg.convert("RGBA"), grid).convert("RGB")


def _draw_mark_shapes(draw: ImageDraw.ImageDraw, x: float, y: float, size: float) -> None:
    """Draw the Heldstead mark (rounded navy square, off-white H bars, amber bar)."""
    s = size / 1024.0
    draw.rounded_rectangle([x, y, x + size - 1, y + size - 1], radius=max(1, int(round(224 * s))), fill=BRAND_NAVY)
    draw.rounded_rectangle([x + 252 * s, y + 272 * s, x + 344 * s, y + 752 * s], radius=max(1, int(round(46 * s))), fill=BRAND_OFFWHITE)
    draw.rounded_rectangle([x + 680 * s, y + 272 * s, x + 772 * s, y + 752 * s], radius=max(1, int(round(46 * s))), fill=BRAND_OFFWHITE)
    draw.rectangle([x + 300 * s, y + 466 * s, x + 724 * s, y + 558 * s], fill=BRAND_AMBER)


@lru_cache(maxsize=16)
def mark_image(size: int) -> Image.Image:
    """The Heldstead mark as an RGBA image at the requested pixel size."""
    size = int(size)
    if MARK_PATH.exists():
        img = Image.open(MARK_PATH).convert("RGBA")
        if img.size != (size, size):
            img = img.resize((size, size), Image.LANCZOS)
        return img
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    _draw_mark_shapes(ImageDraw.Draw(img), 0, 0, size)
    return img


def draw_mark(draw: ImageDraw.ImageDraw, x: float, y: float, size: float) -> None:
    """Draw the Heldstead mark onto an ImageDraw surface (used for the end card)."""
    _draw_mark_shapes(draw, x, y, size)


def paste_mark(dest: Image.Image, xy: tuple[float, float], size: int) -> None:
    """Paste the Heldstead mark onto an RGB or RGBA image."""
    img = mark_image(int(size))
    dest.paste(img, (int(round(xy[0])), int(round(xy[1]))), img)


def draw_icon(
    draw: ImageDraw.ImageDraw,
    name: str,
    cx: float,
    cy: float,
    size: float,
    color: tuple,
    width: int = 7,
) -> None:
    """Simple line icons drawn with Pillow primitives, centred on (cx, cy)."""
    h = size / 2.0
    lw = width
    if name == "chat":
        draw.rounded_rectangle([cx - h, cy - h * 0.82, cx + h, cy + h * 0.55], radius=h * 0.45, outline=color, width=lw)
        draw.line([(cx - h * 0.5, cy + h * 0.55), (cx - h * 0.62, cy + h * 0.98), (cx - h * 0.05, cy + h * 0.55)], fill=color, width=lw, joint="curve")
        for dx in (-0.42, 0.0, 0.42):
            draw.ellipse([cx + dx * h - 4, cy - h * 0.16 - 4, cx + dx * h + 4, cy - h * 0.16 + 4], fill=color)
    elif name == "calendar":
        draw.rounded_rectangle([cx - h * 0.9, cy - h * 0.72, cx + h * 0.9, cy + h * 0.9], radius=h * 0.2, outline=color, width=lw)
        draw.line([(cx - h * 0.9, cy - h * 0.22), (cx + h * 0.9, cy - h * 0.22)], fill=color, width=lw)
        draw.line([(cx - h * 0.42, cy - h * 0.98), (cx - h * 0.42, cy - h * 0.58)], fill=color, width=lw)
        draw.line([(cx + h * 0.42, cy - h * 0.98), (cx + h * 0.42, cy - h * 0.58)], fill=color, width=lw)
        draw.ellipse([cx - 7, cy + h * 0.28 - 7, cx + 7, cy + h * 0.28 + 7], fill=color)
    elif name in ("doc", "invoice"):
        x0, y0, x1, y1 = cx - h * 0.66, cy - h * 0.92, cx + h * 0.66, cy + h * 0.92
        draw.line([(x0, y0), (x1 - h * 0.34, y0), (x1, y0 + h * 0.34), (x1, y1), (x0, y1), (x0, y0)], fill=color, width=lw, joint="curve")
        draw.line([(x1 - h * 0.34, y0), (x1 - h * 0.34, y0 + h * 0.34), (x1, y0 + h * 0.34)], fill=color, width=lw, joint="curve")
        for fy in (0.02, 0.32, 0.6):
            draw.line([(cx - h * 0.34, cy + h * fy), (cx + h * 0.36, cy + h * fy)], fill=color, width=lw)
    elif name == "bell":
        draw.arc([cx - h * 0.72, cy - h * 0.9, cx + h * 0.72, cy + h * 0.54], start=180, end=360, fill=color, width=lw)
        draw.line([(cx - h * 0.72, cy - h * 0.18), (cx - h * 0.72, cy + h * 0.48), (cx - h * 0.98, cy + h * 0.74), (cx + h * 0.98, cy + h * 0.74), (cx + h * 0.72, cy + h * 0.48), (cx + h * 0.72, cy - h * 0.18)], fill=color, width=lw, joint="curve")
        draw.arc([cx - h * 0.28, cy + h * 0.7, cx + h * 0.28, cy + h * 1.12], start=0, end=180, fill=color, width=lw)
    elif name == "globe":
        draw.ellipse([cx - h * 0.92, cy - h * 0.92, cx + h * 0.92, cy + h * 0.92], outline=color, width=lw)
        draw.ellipse([cx - h * 0.42, cy - h * 0.92, cx + h * 0.42, cy + h * 0.92], outline=color, width=lw)
        draw.line([(cx - h * 0.92, cy), (cx + h * 0.92, cy)], fill=color, width=lw)
    elif name == "search":
        draw.ellipse([cx - h * 0.9, cy - h * 0.9, cx + h * 0.34, cy + h * 0.34], outline=color, width=lw)
        draw.line([(cx + h * 0.2, cy + h * 0.2), (cx + h * 0.9, cy + h * 0.9)], fill=color, width=lw + 2)
    elif name == "check":
        draw.line([(cx - h * 0.8, cy + h * 0.05), (cx - h * 0.2, cy + h * 0.62), (cx + h * 0.85, cy - h * 0.6)], fill=color, width=lw + 2, joint="curve")
    elif name == "clock":
        draw.ellipse([cx - h * 0.92, cy - h * 0.92, cx + h * 0.92, cy + h * 0.92], outline=color, width=lw)
        draw.line([(cx, cy - h * 0.55), (cx, cy), (cx + h * 0.42, cy + h * 0.3)], fill=color, width=lw, joint="curve")
    elif name == "mail":
        draw.rounded_rectangle([cx - h * 0.95, cy - h * 0.68, cx + h * 0.95, cy + h * 0.68], radius=h * 0.18, outline=color, width=lw)
        draw.line([(cx - h * 0.9, cy - h * 0.6), (cx, cy + h * 0.1), (cx + h * 0.9, cy - h * 0.6)], fill=color, width=lw, joint="curve")
    elif name == "rand":
        r = h * 0.86
        draw.ellipse([cx - r, cy - r, cx + r, cy + r], outline=color, width=lw)
        f = font("monobold", int(size * 0.62))
        draw.text((cx, cy - 2), "R", font=f, fill=color, anchor="mm")
    elif name == "person":
        draw.ellipse([cx - h * 0.42, cy - h * 0.9, cx + h * 0.42, cy - h * 0.06], outline=color, width=lw)
        draw.arc([cx - h * 0.9, cy - h * 0.05, cx + h * 0.9, cy + h * 1.6], start=180, end=360, fill=color, width=lw)
    else:
        # Unknown icon: draw a filled dot so the layout stays intact.
        draw.ellipse([cx - 12, cy - 12, cx + 12, cy + 12], fill=color)


def pop_scale(alpha: float) -> float:
    """Small overshoot for box pop-in (0 -> 1)."""
    alpha = clamp(alpha)
    c1 = 1.70158
    c3 = c1 + 1
    return 1 + c3 * (alpha - 1) ** 3 + c1 * (alpha - 1) ** 2


def pulse(t: float, period: float = 1.6) -> float:
    return 0.5 + 0.5 * math.sin(2 * math.pi * t / period)
