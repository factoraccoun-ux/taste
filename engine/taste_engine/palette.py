"""Named colours, surfaces and colour maths.

Every colour a design can use is named here. Designs store colour *names*, never raw hex,
so studios can own palettes and the checker can reason about them.
"""
from __future__ import annotations

import colorsys
import math

# name -> sRGB hex. Curated: muted, material-plausible colours plus a few bold ones.
COLORS: dict[str, str] = {
    # neutrals
    "chalk": "#E9E4DA", "bone": "#D9CFBE", "oat": "#CDBEA4", "stone": "#A9A196",
    "putty": "#B7AC9B", "ash_grey": "#8C8A86", "slate": "#4E5358", "graphite": "#2E2F31",
    "ink": "#1A1C22", "soot": "#121212", "paper": "#F1EDE4", "fog": "#C9CCCB",
    # warm
    "oxblood": "#5E1F1E", "brick": "#8E3B2C", "terracotta": "#B4593A", "clay": "#C07A5A",
    "rust": "#9A4A22", "ochre": "#C08A2E", "mustard": "#C9A23A", "honey": "#D2A35C",
    "tan": "#B98A5E", "cognac": "#8A4F27", "tobacco": "#5E3E26", "chocolate": "#3D2A20",
    "blush": "#D9A99A", "peach": "#E3A783", "rose_dust": "#B07A7A",
    # cool
    "sage": "#8E9A80", "moss": "#4F5A3A", "olive": "#6B6A3A", "forest": "#26402F",
    "petrol": "#1F4B4F", "teal": "#2F6F6C", "sea_glass": "#9FBFB4", "mist_blue": "#9EAFB8",
    "denim": "#3F5A78", "navy": "#1E2A44", "ink_blue": "#22304A", "lilac_grey": "#A49CB0",
    "plum": "#4A2A3C", "aubergine": "#352233",
    # bold (one per item, max)
    "signal_orange": "#E2541E", "tomato": "#D23A2A", "cobalt": "#2546B8", "klein": "#1F2FA8",
    "acid_lime": "#B7D12A", "lemon": "#E8C93A", "kelly": "#1F8A4C", "hot_pink": "#D9457A",
    "lacquer_red": "#A81C1C", "butter": "#EED98A",
}

# The coloured surfaces objects sit on (art bible §3).
SURFACES: dict[str, str] = {
    "s_oxblood": "#4A1F1C", "s_moss": "#2F3A2A", "s_ink_blue": "#1E2633", "s_terracotta": "#7A3B26",
    "s_bone": "#CFC6B5", "s_sand": "#B49C7B", "s_slate": "#3B3F44", "s_plum_brown": "#3A2630",
    "s_ochre": "#8C6A2C", "s_sage": "#7D8770", "s_chalk": "#E3DED3", "s_tobacco": "#5A3C24",
    "s_petrol": "#1F3B3D", "s_clay": "#A0634A", "s_graphite": "#26272A", "s_mist": "#9AA3A6",
}

BOLD = {"signal_orange", "tomato", "cobalt", "klein", "acid_lime", "lemon", "kelly", "hot_pink", "lacquer_red"}


def hex_to_rgb(h: str) -> tuple[float, float, float]:
    h = h.lstrip("#")
    return tuple(int(h[i : i + 2], 16) / 255.0 for i in (0, 2, 4))  # type: ignore[return-value]


def srgb_to_linear(c: float) -> float:
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def linear_rgb(name_or_hex: str) -> tuple[float, float, float]:
    h = COLORS.get(name_or_hex) or SURFACES.get(name_or_hex) or name_or_hex
    r, g, b = hex_to_rgb(h)
    return (srgb_to_linear(r), srgb_to_linear(g), srgb_to_linear(b))


def to_lab(name_or_hex: str) -> tuple[float, float, float]:
    r, g, b = linear_rgb(name_or_hex)
    x = (0.4124 * r + 0.3576 * g + 0.1805 * b) / 0.95047
    y = 0.2126 * r + 0.7152 * g + 0.0722 * b
    z = (0.0193 * r + 0.1192 * g + 0.9505 * b) / 1.08883

    def f(t: float) -> float:
        return t ** (1 / 3) if t > 0.008856 else 7.787 * t + 16 / 116

    fx, fy, fz = f(x), f(y), f(z)
    return (116 * fy - 16, 500 * (fx - fy), 200 * (fy - fz))


def delta_e(a: str, b: str) -> float:
    la, lb = to_lab(a), to_lab(b)
    return math.dist(la, lb)


def lightness(c: str) -> float:
    """CIE L* in 0..1."""
    return to_lab(c)[0] / 100.0


def chroma(c: str) -> float:
    _, a, b = to_lab(c)
    return min(1.0, math.hypot(a, b) / 80.0)


def warmth(c: str) -> float:
    """0 = cool, 1 = warm. Neutral greys sit near 0.5."""
    _, a, b = to_lab(c)
    ch = math.hypot(a, b)
    if ch < 4:
        return 0.5
    hue = math.degrees(math.atan2(b, a)) % 360  # Lab hue: ~40 red, ~90 yellow, ~180 green, ~270 blue
    # warm peak at ~60 deg, cool peak at ~240 deg
    w = 0.5 + 0.5 * math.cos(math.radians(hue - 60))
    strength = min(1.0, ch / 30)
    return 0.5 + (w - 0.5) * strength


def hue_deg(c: str) -> float:
    r, g, b = hex_to_rgb(COLORS.get(c) or SURFACES.get(c) or c)
    h, _, _ = colorsys.rgb_to_hsv(r, g, b)
    return h * 360


def is_bold(c: str) -> bool:
    return c in BOLD or chroma(c) > 0.62


def distinct_colors(names: list[str], threshold: float = 12.0) -> list[str]:
    """Collapse colours closer than `threshold` delta-E into one."""
    out: list[str] = []
    for n in names:
        if all(delta_e(n, o) >= threshold for o in out):
            out.append(n)
    return out
