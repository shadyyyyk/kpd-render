from __future__ import annotations

import argparse
import io
import json
import os
import sys
import threading
import time
import traceback
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

try:
    import requests
except Exception:
    requests = None

try:
    from PIL import Image, ImageDraw, ImageFilter, ImageFont
except Exception as exc:
    print("[kpd-render] Pillow не установлен: python -m pip install Pillow", file=sys.stderr)
    raise SystemExit(1) from exc

RENDER_VERSION = "1.0"
CARD_WIDTH = 1000
PAGE_MAX_Y = 2450
PAGE_IMAGE_HEIGHT = 2520
PAD_X = 40
CONTENT_WIDTH = CARD_WIDTH - PAD_X * 2


DARK_THEME = {
    "bg_top": (10, 16, 29),
    "bg_bottom": (16, 27, 45),
    "panel": (21, 32, 51),
    "panel_alt": (25, 38, 60),
    "panel_deep": (17, 26, 43),
    "panel_border": (40, 56, 81),
    "text": (243, 247, 252),
    "text_soft": (178, 191, 212),
    "muted": (119, 138, 166),
    "green": (46, 204, 113),
    "red": (237, 66, 69),
    "blue": (88, 101, 242),
    "amber": (245, 166, 35),
    "gold": (241, 196, 15),
    "gray": (149, 165, 166),
    "purple": (155, 89, 182),
    "roster_panel": (17, 26, 43),
    "roster_row_even": (21, 32, 51),
    "roster_row_odd": (25, 38, 60),
    "shadow_color": (0, 0, 0),
    "shadow_opacity": 85,
    "glow_accent_alpha": 44,
    "glow_blue_alpha": 26,
    "badge_fill": (71, 85, 105),
    "badge_text": (243, 247, 252),
}

LIGHT_THEME = {
    "bg_top": (255, 255, 255),
    "bg_bottom": (241, 244, 250),
    "panel": (255, 255, 255),
    "panel_alt": (247, 249, 252),
    "panel_deep": (244, 247, 252),
    "panel_border": (227, 232, 241),
    "text": (27, 36, 51),
    "text_soft": (75, 85, 104),
    "muted": (145, 156, 173),
    "green": (31, 157, 88),
    "red": (216, 56, 60),
    "blue": (74, 88, 214),
    "amber": (201, 122, 14),
    "gold": (184, 138, 10),
    "gray": (118, 132, 138),
    "purple": (126, 78, 160),
    "roster_panel": (255, 255, 255),
    "roster_row_even": (247, 249, 252),
    "roster_row_odd": (244, 247, 252),
    "shadow_color": (19, 37, 66),
    "shadow_opacity": 15,
    "glow_accent_alpha": 16,
    "glow_blue_alpha": 9,
    "badge_fill": (203, 213, 225),
    "badge_text": (27, 36, 51),
}

THEME_NAMES = ("dark", "light")
THEME = "dark"
BG_TOP = DARK_THEME["bg_top"]
BG_BOTTOM = DARK_THEME["bg_bottom"]
PANEL = DARK_THEME["panel"]
PANEL_ALT = DARK_THEME["panel_alt"]
PANEL_DEEP = DARK_THEME["panel_deep"]
PANEL_BORDER = DARK_THEME["panel_border"]
TEXT = DARK_THEME["text"]
TEXT_SOFT = DARK_THEME["text_soft"]
MUTED = DARK_THEME["muted"]
GREEN = DARK_THEME["green"]
RED = DARK_THEME["red"]
BLUE = DARK_THEME["blue"]
AMBER = DARK_THEME["amber"]
GOLD = DARK_THEME["gold"]
GRAY = DARK_THEME["gray"]
PURPLE = DARK_THEME["purple"]
ROSTER_PANEL = DARK_THEME["roster_panel"]
ROSTER_ROW_EVEN = DARK_THEME["roster_row_even"]
ROSTER_ROW_ODD = DARK_THEME["roster_row_odd"]
SHADOW_COLOR = DARK_THEME["shadow_color"]
SHADOW_OPACITY = DARK_THEME["shadow_opacity"]
GLOW_ACCENT_ALPHA = DARK_THEME["glow_accent_alpha"]
GLOW_BLUE_ALPHA = DARK_THEME["glow_blue_alpha"]
BADGE_FILL = DARK_THEME["badge_fill"]
BADGE_TEXT = DARK_THEME["badge_text"]

ACCENT_EMBED = {
    "green": 0x2ECC71,
    "red": 0xED4245,
    "blue": 0x5865F2,
    "amber": 0xF5A623,
    "gold": 0xF1C40F,
    "gray": 0x95A5A6,
    "purple": 0x9B59B6,
}
ACCENT_COLORS = {
    "green": GREEN,
    "red": RED,
    "blue": BLUE,
    "amber": AMBER,
    "gold": GOLD,
    "gray": GRAY,
    "purple": PURPLE,
}


def normalize_theme(theme_name: Any) -> str:
    name = str(theme_name or "dark").strip().lower()
    return name if name in THEME_NAMES else "dark"


def apply_theme(theme_name: Any = "dark") -> str:
    global THEME, BG_TOP, BG_BOTTOM, PANEL, PANEL_ALT, PANEL_DEEP, PANEL_BORDER
    global TEXT, TEXT_SOFT, MUTED, GREEN, RED, BLUE, AMBER, GOLD, GRAY, PURPLE
    global ROSTER_PANEL, ROSTER_ROW_EVEN, ROSTER_ROW_ODD
    global SHADOW_COLOR, SHADOW_OPACITY, GLOW_ACCENT_ALPHA, GLOW_BLUE_ALPHA
    global BADGE_FILL, BADGE_TEXT
    name = normalize_theme(theme_name)
    palette = LIGHT_THEME if name == "light" else DARK_THEME
    THEME = name
    BG_TOP = palette["bg_top"]
    BG_BOTTOM = palette["bg_bottom"]
    PANEL = palette["panel"]
    PANEL_ALT = palette["panel_alt"]
    PANEL_DEEP = palette["panel_deep"]
    PANEL_BORDER = palette["panel_border"]
    TEXT = palette["text"]
    TEXT_SOFT = palette["text_soft"]
    MUTED = palette["muted"]
    GREEN = palette["green"]
    RED = palette["red"]
    BLUE = palette["blue"]
    AMBER = palette["amber"]
    GOLD = palette["gold"]
    GRAY = palette["gray"]
    PURPLE = palette["purple"]
    ROSTER_PANEL = palette["roster_panel"]
    ROSTER_ROW_EVEN = palette["roster_row_even"]
    ROSTER_ROW_ODD = palette["roster_row_odd"]
    SHADOW_COLOR = palette["shadow_color"]
    SHADOW_OPACITY = palette["shadow_opacity"]
    GLOW_ACCENT_ALPHA = palette["glow_accent_alpha"]
    GLOW_BLUE_ALPHA = palette["glow_blue_alpha"]
    BADGE_FILL = palette["badge_fill"]
    BADGE_TEXT = palette["badge_text"]
    ACCENT_COLORS.update(
        {
            "green": GREEN,
            "red": RED,
            "blue": BLUE,
            "amber": AMBER,
            "gold": GOLD,
            "gray": GRAY,
            "purple": PURPLE,
        }
    )
    return name


if getattr(sys, "frozen", False):
    SAMPLE_ROOT = Path(sys.executable).resolve().parent
else:
    SAMPLE_ROOT = Path(__file__).resolve().parent


def find_font_file() -> str:
    candidates = [
        SAMPLE_ROOT.parent / "resource" / "fonts" / "EagleSans.ttf",
        SAMPLE_ROOT / "resource" / "fonts" / "EagleSans.ttf",
        SAMPLE_ROOT.parent / "EagleSans.ttf",
        SAMPLE_ROOT / "EagleSans.ttf",
    ]
    for path in candidates:
        if path.is_file():
            return str(path)
    for fallback in (
        r"C:\Windows\Fonts\arialbd.ttf",
        r"C:\Windows\Fonts\segoeuib.ttf",
        r"C:\Windows\Fonts\tahomabd.ttf",
    ):
        if os.path.isfile(fallback):
            return fallback
    raise FileNotFoundError("Не найден EagleSans.ttf (ожидается в moonloader/resource/fonts)")


FONT_PATH = find_font_file()
_font_cache: dict[int, ImageFont.FreeTypeFont] = {}
_font_lock = threading.Lock()


def get_font(size: int) -> ImageFont.FreeTypeFont:
    size = int(size)
    with _font_lock:
        cached = _font_cache.get(size)
        if cached is None:
            cached = ImageFont.truetype(FONT_PATH, size)
            _font_cache[size] = cached
        return cached


def tint(color: tuple[int, int, int], base: tuple[int, int, int], alpha: float) -> tuple[int, int, int]:
    return tuple(int(color[i] * alpha + base[i] * (1.0 - alpha)) for i in range(3))


def soft_shadow(image: Image.Image, box: tuple[float, float, float, float], radius: int, blur: int = 8, dy: int = 6, opacity: int | None = None, color: tuple[int, int, int] | None = None) -> None:
    x1, y1, x2, y2 = box
    w = int(round(x2 - x1))
    h = int(round(y2 - y1))
    if w <= 0 or h <= 0:
        return
    if opacity is None:
        opacity = SHADOW_OPACITY
    if color is None:
        color = SHADOW_COLOR
    pad = blur * 3
    mask = Image.new("L", (w + pad * 2, h + pad * 2), 0)
    ImageDraw.Draw(mask).rounded_rectangle((pad, pad, pad + w, pad + h), radius=radius, fill=opacity)
    mask = mask.filter(ImageFilter.GaussianBlur(blur))
    layer = Image.new("RGB", mask.size, color)
    image.paste(layer, (int(round(x1 - pad)), int(round(y1 - pad + dy))), mask)


def text_width(draw: ImageDraw.ImageDraw, text: str, size: int) -> float:
    return float(draw.textlength(text, font=get_font(size)))


def fit_text(draw: ImageDraw.ImageDraw, text: str, size: int, max_width: float) -> str:
    text = str(text or "")
    if max_width <= 0:
        return ""
    if text_width(draw, text, size) <= max_width:
        return text
    ellipsis = "…"
    ell_w = text_width(draw, ellipsis, size)
    lo, hi = 0, len(text)
    while lo < hi:
        mid = (lo + hi + 1) // 2
        if text_width(draw, text[:mid] + ellipsis, size) <= max_width:
            lo = mid
        else:
            hi = mid - 1
    trimmed = text[:lo].rstrip()
    if not trimmed:

        return ellipsis if ell_w <= max_width else ""
    return trimmed + ellipsis


def wrap_text(draw: ImageDraw.ImageDraw, text: str, size: int, max_width: float) -> list[str]:
    text = str(text or "").replace("\r\n", "\n").replace("\r", "\n")
    lines: list[str] = []
    for raw_paragraph in text.split("\n"):
        paragraph = raw_paragraph.strip()
        if not paragraph:
            lines.append("")
            continue
        words = paragraph.split()
        current = ""
        for word in words:
            candidate = word if not current else current + " " + word
            if text_width(draw, candidate, size) <= max_width:
                current = candidate
            else:
                if current:
                    lines.append(current)
                if text_width(draw, word, size) > max_width:

                    part = ""
                    for ch in word:
                        if text_width(draw, part + ch, size) <= max_width:
                            part += ch
                        else:
                            if part:
                                lines.append(part)
                            part = ch
                    current = part
                else:
                    current = word
        if current:
            lines.append(current)
    return lines or [""]


def fmt_int(value: Any) -> str:
    try:
        number = int(round(float(value or 0)))
    except Exception:
        number = 0
    return f"{number:,}".replace(",", " ")


def fmt_compact(value: Any) -> str:
    try:
        number = float(value or 0)
    except Exception:
        number = 0.0
    negative = number < 0
    absolute = abs(number)
    if absolute >= 1_000_000_000:
        scaled, suffix = absolute / 1_000_000_000, "kkk"
    elif absolute >= 1_000_000:
        scaled, suffix = absolute / 1_000_000, "kk"
    elif absolute >= 1_000:
        scaled, suffix = absolute / 1_000, "k"
    else:
        return ("-" if negative else "") + str(int(absolute // 1))
    label = f"{scaled:.2f}"
    if label.endswith(".00"):
        label = label[:-3]
    else:
        label = label.rstrip("0").rstrip(".")
    return ("-" if negative else "") + label + suffix


def fmt_kd(kills: Any, deaths: Any) -> str:
    try:
        k = float(kills or 0)
        d = float(deaths or 0)
    except Exception:
        k, d = 0.0, 0.0
    if d == 0:
        return fmt_int(k)
    label = f"{k / d:.1f}"
    if label.endswith(".0"):
        label = label[:-2]
    return label


def fmt_players_count(count: int) -> str:
    n = abs(int(count))
    if n % 10 == 1 and n % 100 != 11:
        word = "игрок"
    elif 2 <= n % 10 <= 4 and not 12 <= n % 100 <= 14:
        word = "игрока"
    else:
        word = "игроков"
    return f"{int(count)} {word}"


def fmt_server(value: Any) -> str:
    text = str(value or "").strip()
    return text or "Unknown"


def fmt_sender(value: Any) -> str:
    text = str(value or "").strip()
    return text or "Unknown"


def display_date(value: Any) -> str:
    text = str(value or "").strip()
    if not text:
        return time.strftime("%d.%m.%Y • %H:%M")
    if " " in text:
        date_part, time_part = text.rsplit(" ", 1)
        if ":" in time_part:
            return f"{date_part} • {time_part}"
    return text


def to_number(value: Any, default: float = 0.0) -> float:
    try:
        return float(value)
    except Exception:
        return default


def to_int(value: Any, default: int = 0) -> int:
    try:
        return int(round(float(value)))
    except Exception:
        return default


_bg_cache: dict[tuple[str, tuple[int, int, int]], Image.Image] = {}
_bg_lock = threading.Lock()


def make_background(accent: tuple[int, int, int]) -> Image.Image:
    key = (THEME, accent)
    with _bg_lock:
        cached = _bg_cache.get(key)
        if cached is not None:
            return cached.copy()

    width, height = CARD_WIDTH, PAGE_IMAGE_HEIGHT
    image = Image.new("RGB", (width, height), BG_TOP)
    draw = ImageDraw.Draw(image)
    for y in range(height):
        t = y / max(height - 1, 1)
        color = tuple(int(BG_TOP[i] + (BG_BOTTOM[i] - BG_TOP[i]) * t) for i in range(3))
        draw.line((0, y, width, y), fill=color)

    overlay = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    odraw = ImageDraw.Draw(overlay)
    odraw.ellipse((width - 380, -330, width + 300, 350), fill=accent + (GLOW_ACCENT_ALPHA,))
    odraw.ellipse((-260, height - 680, 420, height + 180), fill=(65, 105, 225, GLOW_BLUE_ALPHA))
    overlay = overlay.filter(ImageFilter.GaussianBlur(118))
    image = Image.alpha_composite(image.convert("RGBA"), overlay).convert("RGB")

    with _bg_lock:
        _bg_cache[key] = image
    return image.copy()


class Page:
    def __init__(self, accent: tuple[int, int, int], header_label: str, date_text: str, incomplete: bool = False):
        self.accent = accent
        self.img = make_background(accent)
        self.draw = ImageDraw.Draw(self.img)
        self.y = 0
        self._draw_header(header_label, date_text, incomplete)

    def _draw_header(self, header_label: str, date_text: str, incomplete: bool) -> None:
        d = self.draw
        box = (PAD_X, 26, PAD_X + 64, 56)
        d.rounded_rectangle(box, radius=10, fill=BADGE_FILL)
        d.text((PAD_X + 32, 41), "kpd", font=get_font(17), fill=BADGE_TEXT, anchor="mm")
        d.text((PAD_X + 80, 41), header_label, font=get_font(15), fill=TEXT_SOFT, anchor="lm")

        date_w = text_width(d, date_text, 16)
        d.text((CARD_WIDTH - PAD_X, 41), date_text, font=get_font(16), fill=MUTED, anchor="rm")

        if incomplete:
            pill_text = "НЕПОЛНЫЙ КАПТ"
            pill_w = text_width(d, pill_text, 12) + 24
            px2 = CARD_WIDTH - PAD_X - date_w - 14
            px1 = px2 - pill_w
            d.rounded_rectangle((px1, 28, px2, 54), radius=13, fill=tint(AMBER, PANEL, 0.22), outline=AMBER, width=1)
            d.text(((px1 + px2) / 2, 41), pill_text, font=get_font(12), fill=AMBER, anchor="mm")

        self.y = 88

    def can_fit(self, height: float) -> bool:
        return self.y + height <= PAGE_MAX_Y

    def panel(self, x: float, y: float, w: float, h: float, fill=None, outline=None, radius: int = 20, width: int = 1) -> None:
        if fill is None:
            fill = PANEL
        if outline is None:
            outline = PANEL_BORDER
        if radius >= 16 and h >= 40:
            soft_shadow(self.img, (x, y, x + w, y + h), radius)
        self.draw.rounded_rectangle((x, y, x + w, y + h), radius=radius, fill=fill, outline=outline, width=width)

    def text(self, x: float, y: float, text: str, size: int, fill=None, anchor: str = "la") -> None:
        if fill is None:
            fill = TEXT
        self.draw.text((x, y), str(text), font=get_font(size), fill=fill, anchor=anchor)

    def finish(self, footer_left: str, footer_right: str, page_index: int, page_total: int) -> Image.Image:
        d = self.draw
        line_y = self.y + 8
        d.line((PAD_X, line_y, CARD_WIDTH - PAD_X, line_y), fill=PANEL_BORDER, width=1)
        d.text((PAD_X, line_y + 26), footer_left, font=get_font(16), fill=MUTED, anchor="lm")
        right_text = footer_right
        if page_total > 1:
            right_text = f"{footer_right}  •  {page_index}/{page_total}"
        d.text((CARD_WIDTH - PAD_X, line_y + 26), right_text, font=get_font(16), fill=MUTED, anchor="rm")
        crop_height = min(line_y + 52, self.img.height)
        return self.img.crop((0, 0, CARD_WIDTH, crop_height))


class CardBuilder:
    def __init__(
        self,
        accent: tuple[int, int, int],
        header_label: str,
        date_text: str,
        footer_left: str,
        footer_right: str = "ronaldo mods",
        incomplete: bool = False,
    ):
        self.accent = accent
        self.header_label = header_label
        self.date_text = date_text
        self.footer_left = footer_left
        self.footer_right = footer_right
        self.incomplete = incomplete
        self.pages: list[Page] = []
        self.page = self.add_page()

    def add_page(self) -> Page:
        page = Page(self.accent, self.header_label, self.date_text, self.incomplete)
        self.pages.append(page)
        self.page = page
        return page

    def ensure(self, height: float) -> Page:
        if not self.page.can_fit(height):
            return self.add_page()
        return self.page

    def finalize(self) -> list[Image.Image]:
        total = len(self.pages)
        return [
            page.finish(self.footer_left, self.footer_right, index, total)
            for index, page in enumerate(self.pages, 1)
        ]


def draw_icon(draw: ImageDraw.ImageDraw, cx: float, cy: float, kind: str, color: tuple[int, int, int]) -> None:
    white = color
    if kind == "money":
        draw.ellipse((cx - 17, cy - 17, cx + 17, cy + 17), outline=white, width=4)
        draw.text((cx, cy), "$", font=get_font(22), fill=white, anchor="mm")
    elif kind == "warning":
        draw.polygon([(cx, cy - 19), (cx + 20, cy + 16), (cx - 20, cy + 16)], outline=white, width=4)
        draw.line((cx, cy - 8, cx, cy + 4), fill=white, width=4)
        draw.ellipse((cx - 2.5, cy + 8, cx + 2.5, cy + 13), fill=white)
    elif kind == "info":
        draw.ellipse((cx - 18, cy - 18, cx + 18, cy + 18), outline=white, width=4)
        draw.ellipse((cx - 2.5, cy - 11, cx + 2.5, cy - 6), fill=white)
        draw.line((cx, cy - 3, cx, cy + 11), fill=white, width=4)
    elif kind == "chart":
        for i, (dx, h) in enumerate(((-14, 16), (0, 28), (14, 22))):
            draw.rounded_rectangle((cx + dx - 5, cy + 14 - h, cx + dx + 5, cy + 14), radius=3, fill=white)
    elif kind == "map":
        draw.ellipse((cx - 15, cy - 19, cx + 15, cy + 11), outline=white, width=4)
        draw.polygon([(cx - 10, cy + 5), (cx, cy + 20), (cx + 10, cy + 5)], fill=white)
        draw.ellipse((cx - 5, cy - 12, cx + 5, cy - 2), fill=PANEL)
    elif kind == "sale":
        draw.line((cx - 18, cy - 8, cx + 18, cy - 8), fill=white, width=4)
        draw.polygon([(cx + 8, cy - 15), (cx + 20, cy - 8), (cx + 8, cy - 1)], fill=white)
        draw.line((cx + 18, cy + 8, cx - 18, cy + 8), fill=white, width=4)
        draw.polygon([(cx - 8, cy + 1), (cx - 20, cy + 8), (cx - 8, cy + 15)], fill=white)
    elif kind == "bell":
        draw.ellipse((cx - 14, cy - 17, cx + 14, cy + 11), outline=white, width=4)
        draw.rectangle((cx - 19, cy + 7, cx + 19, cy + 12), fill=white)
        draw.ellipse((cx - 4, cy + 14, cx + 4, cy + 21), fill=white)
    elif kind == "calendar":
        draw.rounded_rectangle((cx - 18, cy - 14, cx + 18, cy + 18), radius=5, outline=white, width=4)
        draw.line((cx - 18, cy - 3, cx + 18, cy - 3), fill=white, width=3)
        draw.line((cx - 9, cy - 20, cx - 9, cy - 10), fill=white, width=4)
        draw.line((cx + 9, cy - 20, cx + 9, cy - 10), fill=white, width=4)
        for gx in (-8, 0, 8):
            draw.ellipse((cx + gx - 2, cy + 4, cx + gx + 2, cy + 8), fill=white)
    elif kind == "check":
        draw.ellipse((cx - 19, cy - 19, cx + 19, cy + 19), outline=white, width=4)
        draw.line((cx - 9, cy + 1, cx - 2, cy + 8), fill=white, width=4)
        draw.line((cx - 2, cy + 8, cx + 11, cy - 7), fill=white, width=4)
    elif kind == "war":
        draw.line((cx - 16, cy - 16, cx + 16, cy + 16), fill=white, width=4)
        draw.line((cx + 16, cy - 16, cx - 16, cy + 16), fill=white, width=4)
        draw.line((cx - 16, cy + 16, cx - 8, cy + 8), fill=white, width=4)
        draw.line((cx + 16, cy + 16, cx + 8, cy + 8), fill=white, width=4)
    else:
        draw.ellipse((cx - 17, cy - 17, cx + 17, cy + 17), outline=white, width=4)
        draw.ellipse((cx - 5, cy - 5, cx + 5, cy + 5), fill=white)


def draw_hero(page: Page, title: str, subtitle: str, icon: str, accent: tuple[int, int, int]) -> None:
    d = page.draw
    y = page.y
    tile = (PAD_X, y, PAD_X + 68, y + 68)
    d.rounded_rectangle(tile, radius=18, fill=tint(accent, PANEL, 0.24), outline=tint(accent, PANEL, 0.55), width=1)
    draw_icon(d, PAD_X + 34, y + 34, icon, accent)
    title_fit = fit_text(d, title, 36, CARD_WIDTH - PAD_X * 2 - 92)
    d.text((PAD_X + 88, y + 8), title_fit, font=get_font(36), fill=TEXT, anchor="la")
    if subtitle:
        sub_fit = fit_text(d, subtitle, 19, CARD_WIDTH - PAD_X * 2 - 92)
        d.text((PAD_X + 88, y + 56), sub_fit, font=get_font(19), fill=TEXT_SOFT, anchor="la")
    page.y = y + 96


def draw_chips(page: Page, chips: list[tuple[str, tuple[int, int, int], tuple[int, int, int]]]) -> None:
    if not chips:
        return
    d = page.draw
    x = PAD_X
    y = page.y
    h = 32
    gap = 8
    for text, fg, bg in chips:
        tw = text_width(d, text, 15)
        w = tw + 24
        if x + w > CARD_WIDTH - PAD_X + 0.5 and x > PAD_X:
            x = PAD_X
            y += h + gap
        d.rounded_rectangle((x, y, x + w, y + h), radius=16, fill=bg, outline=tint(fg, bg, 0.55), width=1)
        d.text((x + w / 2, y + h / 2), text, font=get_font(15), fill=fg, anchor="mm")
        x += w + gap
    page.y = y + h + 14


def draw_info_cards(page: Page, items: list[dict[str, Any]], accent: tuple[int, int, int], height: int = 122) -> None:
    if not items:
        return
    d = page.draw
    columns = len(items)
    gap = 14
    width = (CONTENT_WIDTH - gap * (columns - 1)) / columns
    y = page.y
    for index, item in enumerate(items):
        x = PAD_X + index * (width + gap)
        page.panel(x, y, width, height, fill=PANEL, outline=PANEL_BORDER, radius=18)
        label = str(item.get("label", "")).upper()
        d.text((x + 20, y + 24), label, font=get_font(13), fill=MUTED, anchor="lm")
        value_color = item.get("color") or item.get("value_color") or TEXT
        value_text = fit_text(d, str(item.get("value", "—")), int(item.get("value_size", 30)), width - 40)
        d.text((x + 20, y + 62), value_text, font=get_font(int(item.get("value_size", 30))), fill=value_color, anchor="lm")
        if item.get("sub"):
            sub_text = fit_text(d, str(item["sub"]), 17, width - 40)
            d.text((x + 20, y + 96), sub_text, font=get_font(17), fill=TEXT_SOFT, anchor="lm")
    page.y = y + height + 16


def draw_quote_panel(page: Page, text: str, accent: tuple[int, int, int], caption: str = "СООБЩЕНИЕ СЕРВЕРА") -> None:
    d = page.draw
    lines = wrap_text(d, text, 19, CONTENT_WIDTH - 56)
    panel_h = 42 + len(lines) * 27 + 18
    y = page.y
    page.panel(PAD_X, y, CONTENT_WIDTH, panel_h, fill=PANEL_DEEP, outline=PANEL_BORDER, radius=18)
    d.rounded_rectangle((PAD_X + 14, y + 16, PAD_X + 19, y + panel_h - 16), radius=2, fill=accent)
    d.text((PAD_X + 34, y + 24), caption, font=get_font(13), fill=MUTED, anchor="lm")
    line_y = y + 48
    for line in lines:
        d.text((PAD_X + 34, line_y), line, font=get_font(19), fill=TEXT_SOFT, anchor="la")
        line_y += 27
    page.y = y + panel_h + 14


def draw_empty_panel(page: Page, title: str = "Данных нет", subtitle: str = "За выбранный период записей не найдено") -> None:
    d = page.draw
    height = 112
    y = page.y
    page.panel(PAD_X, y, CONTENT_WIDTH, height, fill=PANEL_DEEP, outline=PANEL_BORDER, radius=18)
    cx = CARD_WIDTH / 2
    d.ellipse((cx - 19, y + 16, cx + 19, y + 54), outline=MUTED, width=3)
    d.line((cx - 8, y + 35, cx + 8, y + 35), fill=MUTED, width=3)
    d.text((cx, y + 72), title, font=get_font(22), fill=TEXT_SOFT, anchor="mm")
    d.text((cx, y + 96), subtitle, font=get_font(15), fill=MUTED, anchor="mm")
    page.y = y + height + 14


def draw_section_header(
    page: Page,
    title: str,
    color: tuple[int, int, int],
    count_text: str = "",
    right_text: str = "",
    right_color: tuple[int, int, int] | None = None,
    continued: bool = False,
) -> None:
    if right_color is None:
        right_color = GOLD
    d = page.draw
    y = page.y
    cy = y + 20
    d.ellipse((PAD_X + 4, cy - 4, PAD_X + 12, cy + 4), fill=color)
    title_text = title + ("  (продолжение)" if continued else "")
    tw = text_width(d, title_text, 25)
    d.text((PAD_X + 26, cy), title_text, font=get_font(25), fill=TEXT, anchor="lm")
    pill_tw = text_width(d, right_text, 14) if right_text else 0
    pill_w = (pill_tw + 24) if right_text else 0
    px1 = CARD_WIDTH - PAD_X - pill_w
    if count_text and PAD_X + 26 + tw + 12 + text_width(d, count_text, 16) < px1 - 12:
        d.text((PAD_X + 26 + tw + 12, cy), count_text, font=get_font(16), fill=MUTED, anchor="lm")

    if right_text:
        d.rounded_rectangle((px1, cy - 15, px1 + pill_w, cy + 15), radius=15, fill=tint(right_color, PANEL, 0.2), outline=right_color, width=1)
        d.text((px1 + pill_w / 2, cy), right_text, font=get_font(14), fill=right_color, anchor="mm")
    page.y = y + 44


def draw_table_header(page: Page, columns: list[dict[str, Any]], font_size: int = 13) -> None:
    d = page.draw
    y = page.y + 16
    for col in columns:
        text = str(col.get("label", ""))
        x = col["x"]
        align = col.get("align", "l")
        if align == "l":
            anchor = "lm"
        elif align == "c":
            anchor = "mm"
        else:
            anchor = "rm"
        d.text((x, y), text, font=get_font(font_size), fill=MUTED, anchor=anchor)
    page.y += 32


def draw_table_row(page: Page, y: float, height: float, fill=None, outline=None) -> None:
    if fill is None:
        fill = PANEL
    if outline is None:
        outline = PANEL_BORDER
    page.draw.rounded_rectangle((PAD_X, y, CARD_WIDTH - PAD_X, y + height), radius=12, fill=fill, outline=outline, width=2 if outline else 1)


def draw_war_hero(page: Page, card: dict[str, Any]) -> str:
    d = page.draw
    y = page.y
    height = 252
    page.panel(PAD_X, y, CONTENT_WIDTH, height, fill=PANEL, outline=PANEL_BORDER, radius=24)
    my_score = to_int(card.get("team_score"))
    enemy_score = to_int(card.get("enemy_score"))
    if my_score > enemy_score:
        result_key, result_text = "green", "ПОБЕДА"
    elif my_score < enemy_score:
        result_key, result_text = "red", "ПОРАЖЕНИЕ"
    else:
        result_key, result_text = "gray", "НИЧЬЯ"
    result_color = ACCENT_COLORS[result_key]


    my_fam = fit_text(d, str(card.get("my_fam") or "Моя семья"), 32, 330)
    enemy_fam = fit_text(d, str(card.get("enemy_fam") or "Unknown"), 32, 330)
    title_y = y + 46
    d.ellipse((PAD_X + 31, title_y - 3, PAD_X + 37, title_y + 3), fill=GREEN)
    d.text((PAD_X + 48, title_y), my_fam, font=get_font(32), fill=TEXT, anchor="lm")
    d.ellipse((CARD_WIDTH - PAD_X - 37, title_y - 3, CARD_WIDTH - PAD_X - 31, title_y + 3), fill=RED)
    d.text((CARD_WIDTH - PAD_X - 48, title_y), enemy_fam, font=get_font(32), fill=TEXT, anchor="rm")


    score_font = get_font(84)
    colon_font = get_font(58)
    w1 = d.textlength(str(my_score), font=score_font)
    wc = d.textlength(":", font=colon_font)
    w2 = d.textlength(str(enemy_score), font=score_font)
    gap = 18
    total_w = w1 + wc + w2 + gap * 2
    start_x = (CARD_WIDTH - total_w) / 2
    score_y = y + 126
    d.text((start_x, score_y), str(my_score), font=score_font, fill=TEXT, anchor="lm")
    d.text((start_x + w1 + gap, score_y - 4), ":", font=colon_font, fill=MUTED, anchor="lm")
    enemy_x = start_x + w1 + gap + wc + gap
    d.text((enemy_x, score_y), str(enemy_score), font=score_font, fill=TEXT, anchor="lm")
    bar_y = score_y + 44
    d.rounded_rectangle((start_x + 2, bar_y, start_x + w1 - 2, bar_y + 5), radius=2, fill=GREEN)
    d.rounded_rectangle((enemy_x + 2, bar_y, enemy_x + w2 - 2, bar_y + 5), radius=2, fill=RED)


    pill_text = result_text
    pill_w = text_width(d, pill_text, 16) + 34
    px1 = (CARD_WIDTH - pill_w) / 2
    py = y + 186
    pill_fill = tint(result_color, PANEL, 0.14)
    pill_outline = tint(result_color, PANEL, 0.45)
    d.rounded_rectangle((px1, py, px1 + pill_w, py + 32), radius=16, fill=pill_fill, outline=pill_outline, width=1)
    d.text((CARD_WIDTH / 2, py + 16), pill_text, font=get_font(16), fill=result_color, anchor="mm")

    if result_key == "green":
        caption = f"{my_fam} победили {enemy_fam}"
    elif result_key == "red":
        caption = f"{enemy_fam} победили {my_fam}"
    else:
        caption = f"{my_fam} и {enemy_fam} сыграли вничью"
    caption_fit = fit_text(d, caption, 17, CONTENT_WIDTH - 60)
    d.text((CARD_WIDTH / 2, y + 232), caption_fit, font=get_font(17), fill=TEXT_SOFT, anchor="mm")

    page.y = y + height + 18
    return result_key


def roster_rows(players: Any) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    if not isinstance(players, list):
        return rows
    for entry in players:
        if not isinstance(entry, dict):
            continue
        rows.append(
            {
                "nick": str(entry.get("nick") or "Unknown"),
                "kills": to_int(entry.get("kills")),
                "deaths": to_int(entry.get("deaths")),
            }
        )
    rows.sort(key=lambda row: (-row["kills"], row["nick"].lower()))
    return rows


def draw_war_rosters(
    builder: CardBuilder,
    team_title: str,
    team_rows: list[dict[str, Any]],
    enemy_title: str,
    enemy_rows: list[dict[str, Any]],
) -> None:
    table_gap = 12
    table_w = (CONTENT_WIDTH - table_gap) / 2
    table_x = [PAD_X, PAD_X + table_w + table_gap]
    inner_pad = 10
    row_w = table_w - inner_pad * 2
    rank_x = inner_pad + 10
    nick_x = inner_pad + 44
    kills_x = inner_pad + row_w - 144
    deaths_x = inner_pad + row_w - 80
    kd_x = inner_pad + row_w - 20
    nick_maxw = kills_x - nick_x - 30
    row_height = 32
    row_gap = 4
    row_step = row_height + row_gap
    row_font = 15
    label_font = 12
    title_font = 23
    top_inset = 108
    bottom_pad = 10

    sides = [
        {
            "title": team_title,
            "color": GREEN,
            "rows": team_rows,
            "empty": "Состав семьи не попал в статистику",
        },
        {
            "title": enemy_title,
            "color": RED,
            "rows": enemy_rows,
            "empty": "Состав семьи не попал в статистику",
        },
    ]

    def capacity(top_y: float) -> int:
        available = PAGE_MAX_Y - (top_y + top_inset) - bottom_pad
        return max(1, int(available // row_step))

    first_capacity = capacity(builder.page.y)
    next_capacity = capacity(88)

    def pages_needed(count: int) -> int:
        if count <= 0:
            return 1
        if count <= first_capacity:
            return 1
        return 1 + (count - first_capacity + next_capacity - 1) // next_capacity

    total_pages = max([1] + [pages_needed(len(side["rows"])) for side in sides])

    def split_rows(rows: list[dict[str, Any]]) -> list[list[tuple[int, dict[str, Any]]]]:
        result: list[list[tuple[int, dict[str, Any]]]] = [[] for _ in range(total_pages)]
        count = len(rows)
        if count == 0 or total_pages == 0:
            return result
        needed = pages_needed(count)
        if needed == 1 or total_pages == 1:
            result[0] = list(enumerate(rows))
            return result
        offset = 0
        for page_idx in range(total_pages):
            remaining_pages = total_pages - page_idx
            limit = first_capacity if page_idx == 0 else next_capacity
            target = (count - offset + remaining_pages - 1) // remaining_pages
            take = min(target, limit, count - offset)
            result[page_idx] = list(enumerate(rows[offset : offset + take], start=offset))
            offset += take
            if offset >= count:
                break
        return result

    split_sides = [split_rows(side["rows"]) for side in sides]

    for page_idx in range(total_pages):
        if page_idx > 0:
            page = builder.add_page()
        else:
            page = builder.page
        d = page.draw
        chunks = [split_sides[0][page_idx], split_sides[1][page_idx]]
        shown_rows = max(len(chunks[0]), len(chunks[1]), 1)
        panel_h = top_inset + shown_rows * row_step + 6
        top = page.y
        rows_top = top + top_inset

        for side_idx, side in enumerate(sides):
            x0 = table_x[side_idx]
            all_rows = side["rows"]
            chunk = chunks[side_idx]
            color = side["color"]
            page.panel(x0, top, table_w, panel_h, fill=ROSTER_PANEL, outline=PANEL_BORDER, radius=18)

            title_cy = top + 28
            d.ellipse((x0 + 18, title_cy - 4, x0 + 26, title_cy + 4), fill=color)
            count_text = fmt_players_count(len(all_rows))
            count_w = text_width(d, count_text, 14)
            d.text((x0 + table_w - 18, title_cy + 2), count_text, font=get_font(14), fill=MUTED, anchor="rm")
            title_maxw = table_w - 36 - 18 - count_w - 14
            title_text = fit_text(d, side["title"], title_font, max(title_maxw, 60))
            d.text((x0 + 36, title_cy), title_text, font=get_font(title_font), fill=TEXT, anchor="lm")

            if chunk and page_idx > 0:
                d.text((x0 + 18, top + 61), "Продолжение", font=get_font(12), fill=MUTED, anchor="lm")

            d.line((x0 + 14, top + 82, x0 + table_w - 14, top + 82), fill=PANEL_BORDER, width=1)
            header_y = top + 94
            d.text((x0 + rank_x, header_y), "ПОЗ", font=get_font(label_font), fill=MUTED, anchor="lm")
            d.text((x0 + nick_x, header_y), "ИГРОК", font=get_font(label_font), fill=MUTED, anchor="lm")
            d.text((x0 + kills_x, header_y), "ФРАГИ", font=get_font(label_font), fill=MUTED, anchor="mm")
            d.text((x0 + deaths_x, header_y), "СМЕРТИ", font=get_font(label_font), fill=MUTED, anchor="mm")
            d.text((x0 + kd_x, header_y), "К/Д", font=get_font(label_font), fill=MUTED, anchor="mm")

            if not all_rows:
                message = side["empty"]
            elif not chunk:
                message = "Состав показан на предыдущей странице"
            else:
                message = ""
            if message:
                msg_fit = fit_text(d, message, 14, table_w - 40)
                msg_cy = rows_top + (shown_rows * row_step) / 2
                d.text((x0 + table_w / 2, msg_cy), msg_fit, font=get_font(14), fill=MUTED, anchor="mm")
                continue

            for slot, (row_index, row) in enumerate(chunk):
                y = rows_top + slot * row_step
                cy = y + row_height / 2
                fill = ROSTER_ROW_EVEN if row_index % 2 == 0 else ROSTER_ROW_ODD
                d.rounded_rectangle(
                    (x0 + inner_pad, y, x0 + inner_pad + row_w, y + row_height),
                    radius=10,
                    fill=fill,
                )
                d.text((x0 + rank_x, cy), f"{row_index + 1}.", font=get_font(13), fill=MUTED, anchor="lm")
                nick = fit_text(d, row["nick"], row_font, nick_maxw)
                d.text((x0 + nick_x, cy), nick, font=get_font(row_font), fill=TEXT, anchor="lm")
                d.text((x0 + kills_x, cy), str(row["kills"]), font=get_font(row_font), fill=TEXT, anchor="mm")
                d.text((x0 + deaths_x, cy), str(row["deaths"]), font=get_font(row_font), fill=TEXT_SOFT, anchor="mm")
                d.text(
                    (x0 + kd_x, cy),
                    fmt_kd(row["kills"], row["deaths"]),
                    font=get_font(row_font),
                    fill=ACCENT_COLORS["green"] if row["kills"] > row["deaths"] else TEXT_SOFT,
                    anchor="mm",
                )

        page.y = top + panel_h + 12


def render_war(card: dict[str, Any], include_rosters: bool) -> tuple[list[Image.Image], str]:
    server = fmt_server(card.get("server"))
    sender = fmt_sender(card.get("sender"))
    date_text = display_date(card.get("date"))
    incomplete = bool(card.get("incomplete"))


    my_score = to_int(card.get("team_score"))
    enemy_score = to_int(card.get("enemy_score"))
    probe = Image.new("RGB", (10, 10))
    _ = probe
    if my_score > enemy_score:
        accent_key = "green"
    elif my_score < enemy_score:
        accent_key = "red"
    else:
        accent_key = "gray"
    accent = ACCENT_COLORS[accent_key]

    builder = CardBuilder(
        accent=accent,
        header_label="FAMILY WAR",
        date_text=date_text,
        footer_left=f"Сервер {server}  •  Отправил {sender}",
        incomplete=incomplete,
    )
    page = builder.page
    draw_war_hero(page, card)
    page.y += 8

    if include_rosters:
        my_fam = str(card.get("my_fam") or "Моя семья")
        enemy_fam = str(card.get("enemy_fam") or "Unknown")
        draw_war_rosters(
            builder,
            my_fam,
            roster_rows(card.get("team_players")),
            enemy_fam,
            roster_rows(card.get("enemy_players")),
        )
    else:

        d = builder.page.draw
        y = builder.page.y + 4
        builder.page.panel(PAD_X, y, CONTENT_WIDTH, 58, fill=PANEL_DEEP, outline=PANEL_BORDER, radius=16)
        d.text((CARD_WIDTH / 2, y + 29), "Итог семейной войны", font=get_font(19), fill=TEXT_SOFT, anchor="mm")
        builder.page.y = y + 58 + 8

    return builder.finalize(), accent_key


def render_player_stats(card: dict[str, Any]) -> tuple[list[Image.Image], str]:
    side = str(card.get("side") or "team")
    is_team = side == "team"
    accent_key = "green" if is_team else "red"
    accent = ACCENT_COLORS[accent_key]
    server = fmt_server(card.get("server"))
    sender = fmt_sender(card.get("sender"))
    date_text = display_date(card.get("date"))
    filter_text = str(card.get("filter") or "не выбран").strip()

    players = card.get("players") if isinstance(card.get("players"), list) else []
    rows: list[dict[str, Any]] = []
    for entry in players:
        if not isinstance(entry, dict):
            continue
        rows.append(
            {
                "nick": str(entry.get("nick") or "Unknown"),
                "kills": to_int(entry.get("kills")),
                "deaths": to_int(entry.get("deaths")),
                "wars": to_int(entry.get("wars_played")),
            }
        )
    rows.sort(key=lambda row: (-row["kills"], row["nick"].lower()))

    title = "Статистика игроков"
    builder = CardBuilder(
        accent=accent,
        header_label="СТАТИСТИКА",
        date_text=date_text,
        footer_left=f"Сервер {server}  •  Отправил {sender}",
    )
    page = builder.page
    subtitle = f"Фильтр: {filter_text}"
    draw_hero(page, title, subtitle, "chart", accent)

    total_kills = sum(r["kills"] for r in rows)
    total_deaths = sum(r["deaths"] for r in rows)
    chips: list[tuple[str, tuple[int, int, int], tuple[int, int, int]]] = [
        (f"Игроков: {len(rows)}", TEXT_SOFT, PANEL),
        (f"Фраги: {total_kills}", TEXT_SOFT, PANEL),
        (f"Смерти: {total_deaths}", TEXT_SOFT, PANEL),
    ]
    if rows:
        draw_chips(page, chips)

    list_title = "Союзники" if is_team else "Оппоненты"
    list_color = GREEN if is_team else RED

    if not rows:
        draw_section_header(page, list_title, list_color)
        draw_empty_panel(page)
        return builder.finalize(), accent_key

    columns = [
        {"label": "ПОЗ", "x": PAD_X + 16, "align": "l"},
        {"label": "ИГРОК", "x": PAD_X + 62, "align": "l", "maxw": 430},
        {"label": "ФРАГИ", "x": 690, "align": "c"},
        {"label": "СМЕРТИ", "x": 790, "align": "c"},
        {"label": "К/Д", "x": 880, "align": "c"},
        {"label": "FW", "x": 946, "align": "c"},
    ]
    header_size = 13
    row_font = 18

    def start_section(page: Page, continued: bool) -> Page:
        draw_section_header(
            page,
            list_title,
            list_color,
            count_text=fmt_players_count(len(rows)),
            continued=continued,
        )
        draw_table_header(page, columns, header_size)
        return page

    page = builder.page
    if not page.can_fit(44 + 32 + 58):
        page = builder.add_page()
    page = start_section(page, False)

    row_height = 34
    for index, row in enumerate(rows):
        if not page.can_fit(row_height + 4):
            page = builder.add_page()
            page = start_section(page, True)
        d = page.draw
        y = page.y
        fill = PANEL if index % 2 == 0 else PANEL_ALT
        draw_table_row(page, y, row_height, fill=fill)
        cy = y + row_height / 2

        d.text((columns[0]["x"], cy), f"{index + 1}.", font=get_font(15), fill=MUTED, anchor="lm")
        nick = fit_text(d, row["nick"], row_font, columns[1]["maxw"])
        d.text((columns[1]["x"], cy), nick, font=get_font(row_font), fill=TEXT, anchor="lm")
        d.text((columns[2]["x"], cy), str(row["kills"]), font=get_font(row_font), fill=TEXT, anchor="mm")
        d.text((columns[3]["x"], cy), str(row["deaths"]), font=get_font(row_font), fill=TEXT_SOFT, anchor="mm")
        d.text((columns[4]["x"], cy), fmt_kd(row["kills"], row["deaths"]), font=get_font(row_font), fill=TEXT_SOFT, anchor="mm")
        d.text((columns[5]["x"], cy), str(row["wars"]), font=get_font(row_font), fill=TEXT_SOFT, anchor="mm")
        page.y = y + row_height + 4
    page.y += 10
    return builder.finalize(), accent_key


def render_income_stats(card: dict[str, Any]) -> tuple[list[Image.Image], str]:
    accent_key = "blue"
    accent = ACCENT_COLORS[accent_key]
    server = fmt_server(card.get("server"))
    sender = fmt_sender(card.get("sender"))
    date_text = display_date(card.get("date"))
    filter_text = str(card.get("filter") or "не выбран").strip()

    rows: list[dict[str, Any]] = []
    raw_rows = card.get("rows") if isinstance(card.get("rows"), list) else []
    for entry in raw_rows:
        if not isinstance(entry, dict):
            continue
        rows.append(
            {
                "nick": str(entry.get("nick") or "Unknown"),
                "money": to_number(entry.get("money")),
                "coins": to_number(entry.get("coins")),
                "count": to_int(entry.get("count")),
            }
        )

    builder = CardBuilder(
        accent=accent,
        header_label="ДОХОДЫ",
        date_text=date_text,
        footer_left=f"Сервер {server}  •  Отправил {sender}",
    )
    page = builder.page
    draw_hero(page, "Статистика доходов с территорий", f"Фильтр: {filter_text}", "money", accent)

    if rows:
        total_money = sum(r["money"] for r in rows)
        total_coins = sum(r["coins"] for r in rows)
        total_rides = sum(r["count"] for r in rows)
        draw_chips(
            page,
            [
                (f"Игроков: {len(rows)}", TEXT_SOFT, PANEL),
                (f"Итого: {fmt_int(total_money)} $", ACCENT_COLORS["gold"], tint(GOLD, PANEL, 0.14)),
                (f"Монет: {fmt_int(total_coins)}", TEXT_SOFT, PANEL),
                (f"Объездов: {total_rides}", TEXT_SOFT, PANEL),
            ],
        )

    columns = [
        {"label": "ПОЗ", "x": PAD_X + 16, "align": "l"},
        {"label": "ИГРОК", "x": PAD_X + 62, "align": "l", "maxw": 440},
        {"label": "СУММА, $", "x": 690, "align": "c"},
        {"label": "МОНЕТЫ", "x": 800, "align": "c"},
        {"label": "ОБЪЕЗДОВ", "x": 915, "align": "c"},
    ]

    if not rows:
        draw_section_header(page, "Доходы по игрокам", GOLD)
        draw_empty_panel(page)
        return builder.finalize(), accent_key

    top_index = max(range(len(rows)), key=lambda idx: (rows[idx]["money"], rows[idx]["count"]))
    top_nick = rows[top_index]["nick"]

    def start_section(page: Page, continued: bool) -> Page:
        right = f"ТОП  {top_nick}  •  {fmt_compact(rows[top_index]['money'])} $" if not continued else ""
        draw_section_header(page, "Доходы по игрокам", GOLD, count_text=fmt_players_count(len(rows)), right_text=right, right_color=GOLD, continued=continued)
        draw_table_header(page, columns)
        return page

    page = builder.page
    if not page.can_fit(44 + 32 + 58):
        page = builder.add_page()
    page = start_section(page, False)

    row_height = 34
    for index, row in enumerate(rows):
        if not page.can_fit(row_height + 4):
            page = builder.add_page()
            page = start_section(page, True)
        d = page.draw
        y = page.y
        is_top = index == top_index
        fill = tint(GOLD, PANEL, 0.11) if is_top else (PANEL if index % 2 == 0 else PANEL_ALT)
        outline = GOLD if is_top else None
        draw_table_row(page, y, row_height, fill=fill, outline=outline)
        cy = y + row_height / 2
        d.text((columns[0]["x"], cy), f"{index + 1}.", font=get_font(16), fill=MUTED, anchor="lm")
        nick = fit_text(d, row["nick"], 18, columns[1]["maxw"])
        d.text((columns[1]["x"], cy), nick, font=get_font(18), fill=(GOLD if is_top else TEXT), anchor="lm")
        d.text((columns[2]["x"], cy), fmt_int(row["money"]), font=get_font(18), fill=TEXT, anchor="mm")
        d.text((columns[3]["x"], cy), fmt_int(row["coins"]), font=get_font(18), fill=TEXT_SOFT, anchor="mm")
        d.text((columns[4]["x"], cy), str(row["count"]), font=get_font(18), fill=TEXT_SOFT, anchor="mm")
        page.y = y + row_height + 4
    page.y += 10
    return builder.finalize(), accent_key


def render_income(card: dict[str, Any]) -> tuple[list[Image.Image], str]:
    accent_key = "green"
    accent = ACCENT_COLORS[accent_key]
    server = fmt_server(card.get("server"))
    sender = fmt_sender(card.get("sender"))
    date_text = display_date(card.get("date"))
    miner = str(card.get("miner") or "Unknown")
    family_money = to_number(card.get("family_money"))
    family_coins = to_number(card.get("family_coins"))
    personal_money = to_number(card.get("personal_money"))
    personal_coins = to_number(card.get("personal_coins"))

    builder = CardBuilder(
        accent=accent,
        header_label="ДОХОД",
        date_text=date_text,
        footer_left=f"Сервер {server}  •  Отправил {sender}",
    )
    page = builder.page
    draw_hero(page, "Доход с территорий", f"{miner} привёз на склад", "money", accent)
    page.y += 4
    draw_info_cards(
        page,
        [
            {
                "label": "На склад",
                "value": f"{fmt_int(family_money)} $",
                "sub": f"{fmt_int(family_coins)} монет",
                "color": GOLD,
                "value_size": 40,
            },
            {
                "label": "Личный заработок",
                "value": f"{fmt_int(personal_money)} $",
                "sub": f"{fmt_int(personal_coins)} монет",
                "color": TEXT,
                "value_size": 40,
            },
        ],
        accent,
        height=146,
    )
    return builder.finalize(), accent_key


def render_warning(card: dict[str, Any]) -> tuple[list[Image.Image], str]:
    accent_key = "amber"
    accent = ACCENT_COLORS[accent_key]
    server = fmt_server(card.get("server"))
    sender = fmt_sender(card.get("sender"))
    date_text = display_date(card.get("date"))
    message = str(card.get("message") or "")
    opponent = str(card.get("opponent") or "").strip()
    territory = str(card.get("territory") or "").strip()

    builder = CardBuilder(
        accent=accent,
        header_label="ПРЕДУПРЕЖДЕНИЕ",
        date_text=date_text,
        footer_left=f"Сервер {server}  •  Отправил {sender}",
    )
    page = builder.page
    draw_hero(page, "Через 10 минут капт", "Скоро начнётся семейная война", "warning", accent)
    page.y += 4
    if opponent or territory:
        draw_info_cards(
            page,
            [
                {"label": "Соперник", "value": opponent or "—", "color": TEXT, "value_size": 30},
                {"label": "Территория", "value": f"№{territory}" if territory else "—", "color": AMBER, "value_size": 34},
            ],
            accent,
            height=122,
        )
    if message:
        draw_quote_panel(page, message, accent)
    return builder.finalize(), accent_key


def render_appointment(card: dict[str, Any]) -> tuple[list[Image.Image], str]:
    accent_key = "blue"
    accent = ACCENT_COLORS[accent_key]
    server = fmt_server(card.get("server"))
    sender = fmt_sender(card.get("sender"))
    date_text = display_date(card.get("date"))
    message = str(card.get("message") or "")

    builder = CardBuilder(
        accent=accent,
        header_label="ВСТРЕЧА",
        date_text=date_text,
        footer_left=f"Сервер {server}  •  Отправил {sender}",
    )
    page = builder.page
    draw_hero(page, "Назначение встречи", "Семейная война • встреча назначена", "calendar", accent)
    page.y += 4
    if message:
        draw_quote_panel(page, message, accent)
    return builder.finalize(), accent_key


def render_gov_capture(card: dict[str, Any]) -> tuple[list[Image.Image], str]:
    accent_key = "blue"
    accent = ACCENT_COLORS[accent_key]
    server = fmt_server(card.get("server"))
    sender = fmt_sender(card.get("sender"))
    date_text = display_date(card.get("date"))
    family = str(card.get("family") or "Unknown")
    territory = str(card.get("territory") or "—")

    builder = CardBuilder(
        accent=accent,
        header_label="ТЕРРИТОРИЯ",
        date_text=date_text,
        footer_left=f"Сервер {server}  •  Отправил {sender}",
    )
    page = builder.page
    draw_hero(page, "Территория с госа", "Семья забрала новую территорию", "map", accent)
    page.y += 4
    draw_info_cards(
        page,
        [
            {"label": "Семья", "value": family, "color": TEXT, "value_size": 32},
            {"label": "Территория", "value": f"№{territory}", "color": ACCENT_COLORS["gold"], "value_size": 36},
        ],
        accent,
        height=130,
    )
    return builder.finalize(), accent_key


def render_sale(card: dict[str, Any]) -> tuple[list[Image.Image], str]:
    accent_key = "blue"
    accent = ACCENT_COLORS[accent_key]
    server = fmt_server(card.get("server"))
    sender = fmt_sender(card.get("sender"))
    date_text = display_date(card.get("date"))
    seller = str(card.get("seller") or "Unknown")
    seller_family = str(card.get("seller_family") or "")
    buyer_family = str(card.get("buyer_family") or "Unknown")
    territory = str(card.get("territory") or "—")

    builder = CardBuilder(
        accent=accent,
        header_label="ТЕРРИТОРИЯ",
        date_text=date_text,
        footer_left=f"Сервер {server}  •  Отправил {sender}",
    )
    page = builder.page
    draw_hero(page, "Продажа территории", f"Территория №{territory} сменила владельца", "sale", accent)
    page.y += 4
    d = page.draw
    gap = 12
    w_left = 330
    w_mid = 220
    w_right = CONTENT_WIDTH - w_left - w_mid - gap * 2
    y = page.y
    h = 138


    page.panel(PAD_X, y, w_left, h, fill=PANEL, outline=PANEL_BORDER, radius=18)
    d.text((PAD_X + 20, y + 26), "ПРОДАВЕЦ", font=get_font(13), fill=MUTED, anchor="lm")
    d.text((PAD_X + 20, y + 68), fit_text(d, seller, 28, w_left - 40), font=get_font(28), fill=TEXT, anchor="lm")
    d.text((PAD_X + 20, y + 106), fit_text(d, f"Семья: {seller_family}" if seller_family else "Семья: —", 16, w_left - 40), font=get_font(16), fill=TEXT_SOFT, anchor="lm")


    mid_x = PAD_X + w_left + gap
    page.panel(mid_x, y, w_mid, h, fill=tint(GOLD, PANEL, 0.1), outline=tint(GOLD, PANEL, 0.55), radius=18)
    d.text((mid_x + w_mid / 2, y + 28), "ТЕРРИТОРИЯ", font=get_font(13), fill=MUTED, anchor="mm")
    d.text((mid_x + w_mid / 2, y + 78), f"№{territory}", font=get_font(40), fill=ACCENT_COLORS["gold"], anchor="mm")
    d.text((mid_x + w_mid / 2, y + 113), "переход права", font=get_font(14), fill=TEXT_SOFT, anchor="mm")


    right_x = mid_x + w_mid + gap
    page.panel(right_x, y, w_right, h, fill=PANEL, outline=PANEL_BORDER, radius=18)
    d.text((right_x + 20, y + 26), "ПОКУПАТЕЛЬ", font=get_font(13), fill=MUTED, anchor="lm")
    d.text((right_x + 20, y + 68), fit_text(d, buyer_family, 28, w_right - 40), font=get_font(28), fill=TEXT, anchor="lm")
    d.text((right_x + 20, y + 106), "новая семья", font=get_font(16), fill=TEXT_SOFT, anchor="lm")

    page.y = y + h + 16
    return builder.finalize(), accent_key


def render_reminder(card: dict[str, Any]) -> tuple[list[Image.Image], str]:
    accent_key = "amber"
    accent = ACCENT_COLORS[accent_key]
    server = fmt_server(card.get("server"))
    sender = fmt_sender(card.get("sender"))
    date_text = display_date(card.get("date"))
    reminder_time = str(card.get("time") or "--:--")

    builder = CardBuilder(
        accent=accent,
        header_label="НАПОМИНАНИЕ",
        date_text=date_text,
        footer_left=f"Сервер {server}  •  Отправил {sender}",
    )
    page = builder.page
    draw_hero(page, f"Напоминание на {reminder_time}", "Сработало уведомление kpd", "bell", accent)
    page.y += 4
    d = page.draw
    y = page.y
    h = 150
    page.panel(PAD_X, y, CONTENT_WIDTH, h, fill=PANEL, outline=PANEL_BORDER, radius=22)
    d.text((CARD_WIDTH / 2, y + 68), reminder_time, font=get_font(84), fill=TEXT, anchor="mm")
    d.text((CARD_WIDTH / 2, y + 122), "серверное время", font=get_font(15), fill=MUTED, anchor="mm")
    page.y = y + h + 16
    return builder.finalize(), accent_key


def render_test(card: dict[str, Any]) -> tuple[list[Image.Image], str]:
    accent_key = "green"
    accent = ACCENT_COLORS[accent_key]
    server = fmt_server(card.get("server"))
    sender = fmt_sender(card.get("sender"))
    date_text = display_date(card.get("date"))

    builder = CardBuilder(
        accent=accent,
        header_label="ПРОВЕРКА",
        date_text=date_text,
        footer_left=f"Сервер {server}  •  Отправил {sender}",
    )
    page = builder.page
    draw_hero(page, "Проверка webhook", "Рендер kpd подключён", "check", accent)
    return builder.finalize(), accent_key


_render_lock = threading.RLock()


def render_card(card: dict[str, Any]) -> tuple[list[Image.Image], str]:
    if not isinstance(card, dict):
        raise ValueError("card должен быть объектом")
    with _render_lock:
        apply_theme(card.get("theme"))
        return _render_card_locked(card)


def _render_card_locked(card: dict[str, Any]) -> tuple[list[Image.Image], str]:
    kind = str(card.get("kind") or "").strip().lower()
    if kind == "war_report":
        return render_war(card, True)
    if kind == "war_result":
        return render_war(card, False)
    if kind == "player_stats":
        return render_player_stats(card)
    if kind == "income_stats":
        return render_income_stats(card)
    if kind == "income":
        return render_income(card)
    if kind == "warning":
        return render_warning(card)
    if kind == "appointment":
        return render_appointment(card)
    if kind == "gov_capture":
        return render_gov_capture(card)
    if kind == "territory_sale":
        return render_sale(card)
    if kind == "reminder":
        return render_reminder(card)
    if kind == "test":
        return render_test(card)
    raise ValueError(f"Неизвестный тип карточки: {kind!r}")


def image_to_png_bytes(image: Image.Image) -> bytes:
    buffer = io.BytesIO()
    image.save(buffer, format="PNG", optimize=True)
    return buffer.getvalue()


_discord_lock = threading.Lock()


def send_pages_to_discord(
    webhook_url: str,
    pages: list[Image.Image],
    accent_key: str,
    ping_text: str = "",
    timeout_sec: float = 15.0,
) -> None:
    if requests is None:
        raise RuntimeError("Модуль requests не установлен: python -m pip install requests")
    if not webhook_url:
        raise ValueError("Пустой webhook_url")

    color_int = ACCENT_EMBED.get(accent_key, ACCENT_EMBED["green"])
    page_pngs = [image_to_png_bytes(page) for page in pages]
    chunk_size = 4

    with _discord_lock:
        first_message = True
        for chunk_start in range(0, len(page_pngs), chunk_size):
            chunk = page_pngs[chunk_start : chunk_start + chunk_size]
            files: list[tuple[str, tuple[str, bytes, str]]] = []
            embeds: list[dict[str, Any]] = []
            for local_index, png_bytes in enumerate(chunk):
                filename = f"kpd_card_{chunk_start + local_index + 1}.png"
                files.append((f"files[{local_index}]", (filename, png_bytes, "image/png")))
                embeds.append(
                    {
                        "color": color_int,
                        "image": {"url": f"attachment://{filename}"},
                    }
                )
            payload = {
                "username": "kpd",
                "tts": False,
                "content": ping_text if first_message else "",
                "embeds": embeds,
            }
            form_data = {"payload_json": json.dumps(payload, ensure_ascii=False)}
            response = requests.post(
                webhook_url,
                data=form_data,
                files=files,
                timeout=max(5.0, float(timeout_sec or 15.0)),
            )
            if response.status_code == 429:
                retry_after = 1.0
                try:
                    retry_after = min(3.0, max(0.3, float(response.json().get("retry_after", 1.0))))
                except Exception:
                    pass
                time.sleep(retry_after)
                response = requests.post(
                    webhook_url,
                    data=form_data,
                    files=files,
                    timeout=max(5.0, float(timeout_sec or 15.0)),
                )
            if response.status_code < 200 or response.status_code >= 300:
                raise RuntimeError(f"Discord webhook вернул HTTP {response.status_code}: {response.text[:200]}")
            first_message = False
            if chunk_start + chunk_size < len(page_pngs):
                time.sleep(0.35)


def handle_render_request(payload: dict[str, Any]) -> dict[str, Any]:
    webhook_url = str(payload.get("webhook_url") or "").strip()
    card = payload.get("card")
    if not webhook_url:
        raise ValueError("Нет webhook_url")
    if not isinstance(card, dict):
        raise ValueError("Нет card")

    card = dict(card)
    card["theme"] = normalize_theme(payload.get("theme") or card.get("theme"))
    started = time.time()
    pages, accent_key = render_card(card)
    ping_text = str(payload.get("ping") or "")
    timeout_sec = to_number(payload.get("timeout"), 15.0) or 15.0
    send_pages_to_discord(webhook_url, pages, accent_key, ping_text, timeout_sec=timeout_sec)
    elapsed_ms = int((time.time() - started) * 1000)
    return {
        "ok": True,
        "kind": card.get("kind"),
        "theme": card["theme"],
        "pages": len(pages),
        "accent": accent_key,
        "ms": elapsed_ms,
    }


def payload_to_card(payload: dict[str, Any]) -> dict[str, Any]:
    if isinstance(payload.get("card"), dict):
        card = dict(payload["card"])
        if payload.get("theme"):
            card["theme"] = payload["theme"]
        return card
    return dict(payload)


class RendererHandler(BaseHTTPRequestHandler):
    server_version = f"kpd-render/{RENDER_VERSION}"

    def log_message(self, fmt: str, *args: Any) -> None:
        return

    def _send_json(self, status: int, data: dict[str, Any]) -> None:
        body = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _read_json(self) -> dict[str, Any]:
        length = int(self.headers.get("Content-Length") or "0")
        if length <= 0 or length > 8 * 1024 * 1024:
            raise ValueError("Некорректный размер запроса")
        raw = self.rfile.read(length)
        data = json.loads(raw.decode("utf-8"))
        if not isinstance(data, dict):
            raise ValueError("Ожидался JSON-объект")
        return data

    def do_GET(self) -> None:
        if self.path.rstrip("/") in ("", "/health"):
            self._send_json(
                200,
                {
                    "ok": True,
                    "service": "kpd-render",
                    "version": RENDER_VERSION,
                    "font": os.path.basename(FONT_PATH),
                    "themes": list(THEME_NAMES),
                },
            )
            return
        self._send_json(404, {"ok": False, "error": "not found"})

    def do_POST(self) -> None:
        path = self.path.split("?", 1)[0].rstrip("/")
        try:
            payload = self._read_json()
            if path == "/preview":
                card = payload_to_card(payload)
                pages, _ = render_card(card)
                png = image_to_png_bytes(pages[0])
                self.send_response(200)
                self.send_header("Content-Type", "image/png")
                self.send_header("Content-Length", str(len(png)))
                self.end_headers()
                self.wfile.write(png)
                return
            if path == "/render":
                result = handle_render_request(payload)
                print(f"[kpd-render] {result['kind']}: отправлено {result['pages']} стр. за {result['ms']} мс", flush=True)
                self._send_json(200, result)
                return
            if path == "/preview-all":
                card = payload_to_card(payload)
                pages, _ = render_card(card)
                result = {"ok": True, "pages": [{"index": idx + 1, "size": list(pg.size)} for idx, pg in enumerate(pages)]}
                self._send_json(200, result)
                return
            self._send_json(404, {"ok": False, "error": "not found"})
        except Exception as exc:
            print(f"[kpd-render] ошибка {path}: {exc}", flush=True)
            traceback.print_exc()
            self._send_json(500, {"ok": False, "error": str(exc)})


def run_preview(card_path: str, output_path: str) -> int:
    data = json.loads(Path(card_path).read_text(encoding="utf-8"))
    card = payload_to_card(data)
    pages, accent_key = render_card(card)
    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    if len(pages) == 1:
        pages[0].save(out, format="PNG")
        print(f"saved {out} {pages[0].size} accent={accent_key}")
    else:
        for index, page in enumerate(pages, 1):
            page_path = out.with_name(f"{out.stem}_{index}{out.suffix}")
            page.save(page_path, format="PNG")
            print(f"saved {page_path} {page.size} accent={accent_key}")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="kpd mini renderer")
    parser.add_argument("--host", default=os.environ.get("KPD_RENDER_HOST", "127.0.0.1"))
    parser.add_argument("--port", type=int, default=int(os.environ.get("KPD_RENDER_PORT", "8787")))
    parser.add_argument("--preview", nargs=2, metavar=("CARD_JSON", "OUT_PNG"), help="Отрисовать карточку в PNG без запуска сервера")
    args = parser.parse_args()

    if args.preview:
        return run_preview(args.preview[0], args.preview[1])

    server = ThreadingHTTPServer((args.host, args.port), RendererHandler)
    print(f"[kpd-render] v{RENDER_VERSION} слушает http://{args.host}:{args.port}", flush=True)
    print(f"[kpd-render] шрифт: {FONT_PATH}", flush=True)
    print("[kpd-render] эндпоинты: GET /health, POST /render, POST /preview", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n[kpd-render] остановлен", flush=True)
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
