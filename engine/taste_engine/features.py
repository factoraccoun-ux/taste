"""Perceptual features: what a person would say about a design, as numbers 0..1.

These axes are shared by every product type, so taste can travel across types
("you like heavy things that look soft" applies to mugs and to bags).
"""
from __future__ import annotations

from .materials import MATERIALS
from .palette import chroma, is_bold, lightness, warmth

AXES = [
    "weight",     # light, airy 0 .. heavy, solid 1
    "softness",   # sharp, hard 0 .. soft, rounded 1
    "warmth",     # cool 0 .. warm 1
    "vivid",      # muted 0 .. vivid 1
    "light",      # dark 0 .. pale 1
    "ornament",   # plain 0 .. detailed 1
    "shine",      # matte 0 .. glossy 1
    "era",        # old, classic 0 .. futuristic 1
    "organic",    # machined 0 .. handmade, natural 1
    "precious",   # everyday 0 .. precious 1
]

# Area weights for "largest first" lists of colours/materials.
_W = [0.6, 0.25, 0.1, 0.05]


def _wavg(vals: list[float]) -> float:
    ws = _W[: len(vals)]
    return sum(v * w for v, w in zip(vals, ws)) / sum(ws) if vals else 0.5


def colour_of_material(mid: str, colour: str | None) -> str:
    m = MATERIALS[mid]
    if m.tinted and colour:
        return colour
    return m.base_color or colour or "#808080"


def features(spec, params: dict) -> dict[str, float]:
    mats = spec.materials(params)
    cols = spec.colours(params)
    shape = spec.shape_features(params)
    mm = [MATERIALS[m] for m in mats]
    f: dict[str, float] = {}
    mat_weight = _wavg([m.weight for m in mm])
    mat_soft = _wavg([m.softness for m in mm])
    f["weight"] = 0.5 * mat_weight + 0.5 * shape.get("weight", mat_weight)
    f["softness"] = 0.45 * mat_soft + 0.55 * shape.get("softness", mat_soft)
    f["warmth"] = _wavg([warmth(c) for c in cols]) if cols else 0.5
    f["vivid"] = max([chroma(c) for c in cols] or [0.0]) * 0.6 + _wavg([chroma(c) for c in cols]) * 0.4 if cols else 0.0
    f["light"] = _wavg([lightness(c) for c in cols]) if cols else 0.5
    f["ornament"] = shape.get("ornament", 0.3)
    f["shine"] = _wavg([m.shine for m in mm])
    f["era"] = 0.5 * _wavg([m.era for m in mm]) + 0.5 * shape.get("era", 0.5)
    f["organic"] = 0.6 * _wavg([m.organic for m in mm]) + 0.4 * shape.get("organic", 0.5)
    f["precious"] = 0.7 * max([m.precious for m in mm] or [0.0]) + 0.3 * shape.get("precious", 0.0)
    if any(is_bold(c) for c in cols):
        f["vivid"] = max(f["vivid"], 0.75)
    return {k: round(min(1.0, max(0.0, f[k])), 4) for k in AXES}


def object_colours(spec, params: dict) -> list[str]:
    """Visible colours of the object, largest area first, including untinted materials."""
    return list(spec.colours(params))
