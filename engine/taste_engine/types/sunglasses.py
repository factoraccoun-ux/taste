"""Sunglasses: a front (two lenses, rims, bridge), two temples, real lenses.

Dimensions are in millimetres, like an optician's frame size ("52□20-145").
The Blender builder is art/blender/products/sunglasses.py.

Construction follows the frame material:
  acetate / tortoise / crystal acetate -> a cut slab front with rounded edges, acetate temples
  metal                                -> wire rims, nose pads on arms, wire temples with acetate tips
`brow_bar` on an acetate front makes a browline frame (acetate brow over a metal lower rim);
on a metal front it is a straight bar across the top.
"""
from __future__ import annotations

import random

from ..features import colour_of_material
from ..palette import warmth
from ..spec import B, C, COL, F, MAT, Param, TypeSpec, biased, pick

SHAPES = ["round", "square", "rectangle", "cat_eye", "aviator", "d_frame", "oversized", "hexagon", "panto"]
ACETATES = ["acetate", "tortoise", "acetate_clear"]
METALS = ["gold_18k", "silver", "gunmetal", "steel_polished", "brass_aged", "blackened_steel", "rose_gold"]
FRAME_MATS = ACETATES + METALS
ACCENT_METALS = ["gold_18k", "silver", "steel_polished", "gunmetal", "brass_aged", "blackened_steel"]
# Real sunglass tints (named palette colours): smoke, brown, G-15 green, rose, amber, blue, teal, purple.
LENS_COLOURS = ["graphite", "slate", "tobacco", "cognac", "chocolate", "moss", "olive", "forest", "rose_dust",
                "blush", "honey", "mustard", "denim", "navy", "petrol", "sea_glass", "aubergine", "lilac_grey"]
MIRRORS = ["none", "silver", "gold", "blue", "rose"]
# The colour a mirror coating reads as (palette names).
MIRROR_COLOUR = {"silver": "fog", "gold": "honey", "blue": "cobalt", "rose": "blush"}

# Typical lens width (mm) and height/width aspect per shape.
SHAPE_DIMS = {
    "round": ((44, 52), (0.88, 1.0)),
    "square": ((48, 56), (0.78, 0.94)),
    "rectangle": ((50, 58), (0.52, 0.7)),
    "cat_eye": ((50, 58), (0.62, 0.8)),
    "aviator": ((54, 62), (0.78, 0.9)),
    "d_frame": ((48, 56), (0.72, 0.88)),
    "oversized": ((56, 62), (0.82, 0.98)),
    "hexagon": ((48, 56), (0.8, 0.94)),
    "panto": ((45, 52), (0.85, 0.97)),
}

PARAMS = [
    C("lens_shape", SHAPES, doc="lens outline"),
    F("lens_width", 44.0, 62.0, doc="mm, one lens"),
    F("lens_height", 30.0, 58.0, doc="mm, one lens"),
    F("corner", 0.0, 1.0, doc="corner softness of square, rectangle, hexagon, D and oversized lenses"),
    F("upsweep", 0.0, 1.0, doc="lift of the outer top corner: cat-eye wing, trapezoid brow"),
    F("rim", 0.8, 7.5, doc="mm face width of the rim (wire 0.8-2.2, acetate 2.8-7.5)"),
    F("brow", 0.0, 1.0, doc="extra weight on the upper rim"),
    F("wrap", 0.0, 1.0, doc="front curvature, flat 0 .. wrapped 1"),
    C("rim_profile", ["rounded", "flat", "bevelled"], group="finish", doc="edge of the rim"),
    C("bridge", ["keyhole", "straight", "saddle", "double_bar"], group="hardware"),
    F("bridge_width", 14.0, 24.0, group="hardware", doc="mm between lenses"),
    B("brow_bar", group="detail", doc="metal: top bar; acetate: browline construction"),
    F("temple", 0.0, 1.0, group="hardware", doc="temple weight, thin .. chunky"),
    C("hinge", ["hidden", "rivets", "studs"], group="hardware", doc="visible hinge hardware on acetate fronts"),
    C("temple_style", ["match", "wire"], group="hardware", doc="wire temples on an acetate front"),
    MAT("frame_material", FRAME_MATS),
    COL("frame_color", doc="acetate colour; temple tips on metal frames"),
    MAT("accent_metal", ACCENT_METALS, doc="hinges, rivets, browline wire, wire temples"),
    C("lens_tint", ["solid", "gradient"], group="finish"),
    Param("lens_color", "color", options=LENS_COLOURS, group="color", doc="lens tint"),
    F("lens_density", 0.35, 0.95, group="finish", doc="how dark the lens is"),
    C("lens_mirror", MIRRORS, group="finish"),
]

_SOFT_SHAPES = ["round", "panto", "cat_eye", "oversized"]
_HARD_SHAPES = ["square", "rectangle", "hexagon", "d_frame"]
_OLD_SHAPES = ["aviator", "panto", "round", "cat_eye", "d_frame"]
_NEW_SHAPES = ["hexagon", "rectangle", "oversized", "square"]
_WARM_LENS = ["tobacco", "cognac", "chocolate", "honey", "olive", "rose_dust", "mustard"]
_COOL_LENS = ["graphite", "slate", "moss", "forest", "denim", "navy", "petrol", "sea_glass", "lilac_grey"]


def is_metal(p: dict) -> bool:
    return p["frame_material"] in METALS


def front_width(p: dict) -> float:
    """Overall front width in mm (lenses, rims, bridge and end pieces)."""
    rim = p["rim"]
    return 2 * p["lens_width"] + p["bridge_width"] + 2 * rim + 2 * (2.5 if is_metal(p) else 3.5)


def sample(rng: random.Random, st) -> dict:
    t = st.traits
    soft, heavy, orn = t.get("softness", 0.5), t.get("weight", 0.5), t.get("ornament", 0.3)
    era, organic, vivid = t.get("era", 0.5), t.get("organic", 0.5), t.get("vivid", 0.3)

    prefer = list(_SOFT_SHAPES if soft > 0.55 else _HARD_SHAPES if soft < 0.35 else SHAPES)
    prefer += _OLD_SHAPES if era < 0.35 else _NEW_SHAPES if era > 0.6 else []
    shape = pick(rng, SHAPES, prefer, 0.75)

    # frame material: studio metals or acetates it likes; light studios lean to wire
    studio_ace = [m for m in st.materials if m in ACETATES]
    if "lacquer" in st.materials or "enamel" in st.materials:
        studio_ace.append("acetate")
    studio_met = [m for m in st.metals if m in METALS]
    p_metal = 0.25 + 0.45 * (1 - heavy) + (0.15 if shape == "aviator" else 0) - (0.2 if shape == "oversized" else 0)
    if rng.random() < p_metal and studio_met:
        mat = rng.choice(studio_met)
    elif rng.random() < 0.8:
        mat = rng.choice(studio_ace or ["acetate", "acetate", "tortoise", "acetate_clear"])
    else:
        mat = rng.choice(FRAME_MATS)
    metal = mat in METALS

    (w_lo, w_hi), (a_lo, a_hi) = SHAPE_DIMS[shape]
    lw = round(rng.uniform(w_lo, w_hi), 2)
    aspect = rng.uniform(a_lo, a_hi)
    lh = round(min(58.0, max(30.0, lw * aspect)), 2)

    rim = biased(rng, 0.9, 2.0, 0.3 + 0.4 * heavy) if metal else biased(rng, 2.9, 7.4, 0.2 + 0.6 * heavy, 0.22)
    bridge = 142 + rng.gauss(0, 4) - (2 * lw + 2 * rim + (5 if metal else 7))
    bridge = round(min(24.0, max(14.0, bridge)), 2)

    bridge_kind = (pick(rng, ["keyhole", "straight", "saddle", "double_bar"],
                        ["double_bar"] if shape == "aviator" else ["saddle", "straight", "double_bar"], 0.7)
                   if metal else
                   pick(rng, ["keyhole", "straight", "saddle"], ["keyhole"] if soft > 0.5 or era < 0.3 else ["straight"], 0.6))

    neutrals, accents = list(st.neutrals), list(st.accents)
    frame_colour = pick(rng, neutrals + accents, neutrals, 0.6)
    if st.bold and rng.random() < 0.3 * (0.4 + vivid):
        frame_colour = st.bold

    warm = sum(warmth(c) for c in neutrals) / len(neutrals) > 0.52 or organic > 0.7
    lens_colour = pick(rng, LENS_COLOURS, _WARM_LENS if warm else _COOL_LENS, 0.75)
    accent = pick(rng, ACCENT_METALS, [m for m in st.metals if m in ACCENT_METALS] or ["silver", "gold_18k"], 0.85)

    upsweep = biased(rng, 0, 1, 0.75 if shape == "cat_eye" else 0.2 + 0.2 * (shape in ("square", "d_frame", "rectangle")), 0.2)
    p = {
        "lens_shape": shape,
        "lens_width": lw,
        "lens_height": lh,
        "corner": biased(rng, 0, 1, 0.25 + 0.6 * soft, 0.22),
        "upsweep": upsweep,
        "rim": rim,
        "brow": biased(rng, 0, 1, 0.15 + 0.5 * heavy, 0.25),
        "wrap": biased(rng, 0, 1, 0.15 + 0.5 * era, 0.2),
        "rim_profile": pick(rng, ["rounded", "flat", "bevelled"], ["rounded"] if soft > 0.55 else ["bevelled", "flat"], 0.7),
        "bridge": bridge_kind,
        "bridge_width": bridge,
        "brow_bar": rng.random() < (0.15 + 0.35 * orn) * (1.4 if shape in ("aviator", "square", "d_frame") else 0.7),
        "temple": biased(rng, 0, 1, (0.25 if metal else 0.45) + 0.4 * heavy, 0.2),
        "hinge": pick(rng, ["hidden", "rivets", "studs"], ["rivets", "studs"] if orn > 0.35 else ["hidden", "rivets"], 0.7),
        "temple_style": "wire" if (not metal and rng.random() < 0.15 + 0.3 * orn * (1 - heavy)) else "match",
        "frame_material": mat,
        "frame_color": frame_colour,
        "accent_metal": accent,
        "lens_tint": "gradient" if rng.random() < 0.25 + 0.35 * (1 - era) else "solid",
        "lens_color": lens_colour,
        "lens_density": biased(rng, 0.35, 0.95, 0.7, 0.25),
        "lens_mirror": "none" if rng.random() < 0.72 else pick(rng, MIRRORS[1:], ["blue", "rose"] if vivid > 0.4 else ["silver", "gold"], 0.6),
    }
    return repair(p)


def repair(p: dict) -> dict:
    p = dict(p)
    metal = p["frame_material"] in METALS
    if metal:
        p["rim"] = round(min(2.2, max(0.8, p["rim"])), 4)
        p["accent_metal"] = p["frame_material"] if p["frame_material"] in ACCENT_METALS else p["accent_metal"]
        p["hinge"] = "hidden"
        p["temple_style"] = "match"
    else:
        p["rim"] = round(min(7.5, max(2.8, p["rim"])), 4)
        if p["bridge"] == "double_bar" and not p["brow_bar"]:
            p["bridge"] = "straight"
    if p["lens_shape"] == "round":
        p["corner"] = 1.0
    p["lens_height"] = round(min(58.0, max(30.0, min(p["lens_height"], p["lens_width"] * 1.02))), 4)
    if p["lens_mirror"] != "none" and p["lens_density"] < 0.45:
        p["lens_density"] = 0.45
    return p


def _frame_colour(p: dict) -> str:
    return colour_of_material(p["frame_material"], p["frame_color"])


def _lens_visible(p: dict) -> str:
    return MIRROR_COLOUR[p["lens_mirror"]] if p["lens_mirror"] != "none" else p["lens_color"]


def _accent_visible(p: dict) -> bool:
    return (not is_metal(p)) and (p["hinge"] != "hidden" or p["brow_bar"] or p["temple_style"] == "wire"
                                 or p["bridge"] == "double_bar")


def colours(p: dict) -> list[str]:
    if is_metal(p):
        # the lens is the largest area on a wire frame; tips are small
        return [_lens_visible(p), _frame_colour(p), p["frame_color"]]
    out = [_frame_colour(p), _lens_visible(p)]
    if _accent_visible(p):
        out.append(colour_of_material(p["accent_metal"], None))
    return out


def materials(p: dict) -> list[str]:
    if is_metal(p):
        return ["glass_tinted", p["frame_material"], "acetate"]
    out = [p["frame_material"], "glass_tinted"]
    if _accent_visible(p):
        out.append(p["accent_metal"])
    return out


_SOFT = {"round": 0.9, "panto": 0.8, "oversized": 0.65, "cat_eye": 0.6, "aviator": 0.6, "d_frame": 0.45,
         "square": 0.35, "rectangle": 0.3, "hexagon": 0.12}
_ERA = {"round": 0.2, "panto": 0.2, "cat_eye": 0.15, "aviator": 0.3, "d_frame": 0.3, "square": 0.5,
        "rectangle": 0.6, "hexagon": 0.75, "oversized": 0.7}


def shape_features(p: dict) -> dict[str, float]:
    metal = is_metal(p)
    rimw = 0.05 if metal else (p["rim"] - 2.8) / 4.7
    soft = _SOFT[p["lens_shape"]] + 0.25 * (p["corner"] - 0.5) + {"rounded": 0.1, "flat": 0.0, "bevelled": -0.1}[p["rim_profile"]]
    orn = (0.1 + 0.2 * p["brow_bar"] + (0.15 if p["hinge"] != "hidden" else 0) + (0.15 if p["bridge"] == "double_bar" else 0)
           + (0.1 if p["lens_tint"] == "gradient" else 0) + (0.15 if p["lens_mirror"] != "none" else 0)
           + (0.1 if p["bridge"] == "keyhole" else 0))
    return {
        "weight": min(1, max(0, 0.6 * rimw + 0.25 * p["temple"] + (0.15 if p["lens_shape"] == "oversized" else 0) + 0.1 * p["brow"])),
        "softness": min(1, max(0, soft)),
        "ornament": min(1, orn),
        "era": min(1, _ERA[p["lens_shape"]] + 0.2 * p["wrap"] + (0.1 if p["lens_mirror"] in ("blue", "rose") else 0)),
        "organic": 0.7 if p["frame_material"] == "tortoise" else 0.25,
        "precious": 0.6 if p["frame_material"] in ("gold_18k", "rose_gold") else 0.15,
    }


def bold_moves(p: dict) -> list[str]:
    moves = []
    s = p["lens_shape"]
    if s == "oversized" and (p["lens_width"] >= 59 or p["lens_height"] >= 54):
        moves.append("oversized lenses")
    if s == "cat_eye" and p["upsweep"] > 0.72:
        moves.append("winged cat-eye")
    if not is_metal(p) and p["rim"] >= 6.3:
        moves.append("chunky rim")
    if p["lens_mirror"] in ("blue", "rose"):
        moves.append("coloured mirror")
    if s == "hexagon" and p["corner"] < 0.3:
        moves.append("hard hexagon")
    if p["wrap"] > 0.88:
        moves.append("wraparound")
    if not is_metal(p) and p["brow"] > 0.85 and p["rim"] > 4.5:
        moves.append("heavy brow")
    return moves


def rules(p: dict) -> list[tuple[str, float, bool, str]]:
    out = []
    s = p["lens_shape"]
    metal = is_metal(p)
    lw, lh = p["lens_width"], p["lens_height"]
    W = front_width(p)
    if W < 128:
        out.append(("wearability", 0.0, True, f"front {W:.0f} mm is too narrow for an adult face"))
    elif W > 158:
        out.append(("wearability", 0.0, True, f"front {W:.0f} mm is too wide for any face"))
    elif W < 133 or W > 152:
        out.append(("wearability", 0.15, False, f"front {W:.0f} mm is at the edge of normal sizes"))
    if lh < 33 and s != "rectangle":
        out.append(("wearability", 0.0, True, "lens too shallow to shade the eye"))
    (w_lo, w_hi), (a_lo, a_hi) = SHAPE_DIMS[s]
    a = lh / lw
    if a < a_lo - 0.1 or a > a_hi + 0.1:
        out.append(("proportion", 0.0, True, f"a {s.replace('_', '-')} lens can't be {a:.2f} tall to wide"))
    elif a < a_lo - 0.03 or a > a_hi + 0.03:
        out.append(("proportion", 0.2, False, f"{s.replace('_', '-')} lens proportion {a:.2f} looks off"))
    if lw < w_lo - 3 or lw > w_hi + 3:
        out.append(("proportion", 0.2, False, f"{lw:.0f} mm is an odd size for a {s.replace('_', '-')} lens"))
    if not metal and p["rim"] > 0.2 * lh:
        out.append(("broken", 0.0, True, "rim swallows the lens"))
    if p["bridge_width"] < 16 and p["rim"] > 5.5:
        out.append(("wearability", 0.0, True, "no room for the nose under a heavy narrow bridge"))
    # coherence
    if s == "aviator" and not metal and p["rim"] > 4.5:
        out.append(("coherence", 0.25, False, "an aviator in thick acetate loses its line"))
    if s == "cat_eye" and p["upsweep"] < 0.35:
        out.append(("coherence", 0.3, False, "cat-eye without a lift"))
    if p["upsweep"] > 0.6 and s in ("round", "panto", "aviator", "hexagon", "oversized"):
        out.append(("coherence", 0.25, False, f"a wing on a {s} lens"))
    if s == "hexagon" and p["corner"] > 0.7:
        out.append(("coherence", 0.15, False, "soft hexagon is undecided"))
    if metal and p["bridge"] == "keyhole":
        out.append(("coherence", 0.12, False, "keyhole bridge belongs in acetate"))
    if not metal and p["bridge"] == "double_bar":
        out.append(("coherence", 0.15, False, "double bar on an acetate front"))
    if metal and p["brow_bar"] and s in ("round", "cat_eye", "panto"):
        out.append(("coherence", 0.2, False, "a straight brow bar fights the round lens"))
    if not metal and p["brow_bar"] and s in ("aviator", "hexagon", "oversized"):
        out.append(("coherence", 0.2, False, f"browline construction on a {s} lens"))
    if s == "oversized" and not metal and p["rim"] < 3.6:
        out.append(("coherence", 0.15, False, "oversized lenses want a heavier rim"))
    if metal and p["temple"] > 0.75:
        out.append(("coherence", 0.2, False, "chunky temples on a wire front"))
    if not metal and p["temple"] < 0.2 and p["rim"] > 5.5:
        out.append(("coherence", 0.2, False, "spindly temples on a heavy front"))
    if p["temple_style"] == "wire" and p["rim"] > 5.8:
        out.append(("coherence", 0.15, False, "wire temples can't carry a heavy front"))
    if p["wrap"] > 0.75 and s in ("round", "panto", "cat_eye"):
        out.append(("coherence", 0.2, False, "a vintage shape doesn't wrap"))
    if p["lens_mirror"] != "none" and p["lens_tint"] == "gradient":
        out.append(("coherence", 0.15, False, "mirror and gradient: two lens effects"))
    if p["lens_mirror"] != "none" and p["lens_density"] < 0.55:
        out.append(("coherence", 0.2, False, "a mirror on a pale lens looks cheap"))
    if p["frame_material"] == "tortoise" and p["lens_color"] in ("denim", "navy", "lilac_grey", "aubergine", "blush"):
        out.append(("coherence", 0.2, False, "cool fashion tint in warm tortoise"))
    if p["frame_material"] == "acetate_clear" and p["lens_density"] < 0.5 and p["lens_tint"] == "solid":
        out.append(("interest", 0.15, False, "clear frame, pale lens: nothing to hold the eye"))
    if p["hinge"] == "studs" and p["brow_bar"]:
        out.append(("coherence", 0.15, False, "studs and a browline compete"))
    return out


def describe(p: dict) -> str:
    shape = {"round": "round", "square": "square", "rectangle": "rectangular", "cat_eye": "cat-eye",
             "aviator": "aviator", "d_frame": "D-frame", "oversized": "oversized", "hexagon": "hexagonal",
             "panto": "panto"}[p["lens_shape"]]
    if p["brow_bar"] and not is_metal(p):
        return f"browline {shape}"
    return shape


SPEC = TypeSpec(
    name="sunglasses", label="Sunglasses", params=PARAMS, sample=sample, colours=colours, materials=materials,
    shape_features=shape_features, bold_moves=bold_moves, rules=rules, repair=repair, describe=describe, scale=0.15,
)
