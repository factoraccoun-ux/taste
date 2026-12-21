"""Watch: a wristwatch head on a strap or bracelet.

Dimensions are in millimetres. The Blender builder is art/blender/products/watch.py.
Designs are original: no layout, logo or case outline is copied from a real model.
"""
from __future__ import annotations

import random

from ..materials import MATERIALS
from ..palette import BOLD, delta_e, lightness
from ..spec import B, C, COL, F, MAT, TypeSpec, biased, pick

SHAPES = ["round", "cushion", "tonneau", "square", "octagon"]
BEZELS = ["plain", "stepped", "fluted", "coin", "rotating"]
LUGS = ["straight", "curved", "hooded", "wire"]
CROWNS = ["small", "onion", "flat", "large"]
METALS = ["steel_brushed", "steel_polished", "silver", "gold_18k", "rose_gold", "brass_polished",
          "brass_aged", "bronze", "gunmetal", "blackened_steel"]
FINISHES = ["sunburst", "grained", "lacquer", "linen"]
INDICES = ["batons", "dots", "roman", "none"]
HANDS = ["dauphine", "baton", "leaf", "sword"]
TONES = ["metal", "black", "white", "blued"]
STRAPS = ["leather", "pebbled", "suede", "nylon", "rubber", "bracelet", "mesh"]
STITCH = ["none", "tonal", "contrast"]
BUCKLES = ["round", "square", "bar"]

STRAP_MATERIAL = {"leather": "calf_smooth", "pebbled": "leather_pebbled", "suede": "suede",
                  "nylon": "nylon_tech", "rubber": "rubber"}
METAL_STRAPS = ("bracelet", "mesh")
ROUND_BEZEL_SHAPES = ("round", "cushion")
# what a hand or applied index of each tone looks like, for legibility (colour name or hex)
TONE_COLOUR = {"black": "soot", "white": "paper", "blued": "#1C2E6E"}
# studio metal -> nearest watch case metal
_METAL_MAP = {"copper": "bronze", "aluminium_anodised": "steel_brushed"}

PARAMS = [
    C("case_shape", SHAPES, doc="outline of the case seen from above"),
    F("diameter", 28.0, 44.0, doc="mm across the case, without crown"),
    F("thickness", 6.5, 15.0, doc="mm, case back to top of crystal"),
    C("bezel", BEZELS, group="detail", doc="ring around the crystal"),
    F("bezel_width", 0.05, 0.2, doc="bezel ring width as a fraction of the case radius"),
    C("lugs", LUGS, doc="how the strap attaches"),
    F("lug_length", 0.6, 1.25, doc="lug reach relative to a standard lug"),
    C("crown", CROWNS, group="hardware"),
    MAT("case_metal", METALS, group="material"),
    COL("dial_color"),
    C("dial_finish", FINISHES, group="finish"),
    C("indices", INDICES, group="detail", doc="applied hour markers; roman are built from bars"),
    C("hands", HANDS, group="detail"),
    C("hand_tone", TONES, group="color", doc="hands and applied indices"),
    B("accent_seconds", group="detail", doc="seconds hand in the accent colour"),
    COL("accent_color"),
    C("subdial", ["none", "small_seconds"], group="detail"),
    B("date", group="detail", doc="date window at 3 o'clock"),
    F("dome", 0.0, 1.0, group="finish", doc="crystal dome height"),
    C("strap", STRAPS, group="material"),
    COL("strap_color"),
    C("stitch", STITCH, group="finish", doc="contrast stitch picks up the dial colour"),
    C("buckle", BUCKLES, group="hardware"),
]


def metal_colour(m: str) -> str:
    return MATERIALS[m].base_color or "#B9BBBC"


def _tone_colour(tone: str, metal: str) -> str:
    return metal_colour(metal) if tone == "metal" else TONE_COLOUR[tone]


def hand_colour(p: dict) -> str:
    return _tone_colour(p["hand_tone"], p["case_metal"])


def index_colour(p: dict) -> str:
    return metal_colour(p["case_metal"]) if p["hand_tone"] in ("metal", "blued") else TONE_COLOUR[p["hand_tone"]]


def _studio_metals(st) -> list[str]:
    out = [_METAL_MAP.get(m, m) for m in st.metals]
    return [m for m in out if m in METALS] or ["steel_brushed"]


def _studio_straps(st) -> list[str]:
    inv = {"calf_smooth": "leather", "leather_pebbled": "pebbled", "suede": "suede", "nylon_matte": "nylon",
           "nylon_tech": "nylon", "canvas": "nylon", "mesh": "mesh", "rubber": "rubber", "patent": "leather"}
    return list(dict.fromkeys(inv[m] for m in st.materials if m in inv))


def sample(rng: random.Random, st) -> dict:
    t = st.traits
    soft, heavy, orn = t.get("softness", 0.5), t.get("weight", 0.5), t.get("ornament", 0.3)
    era, vivid = t.get("era", 0.5), t.get("vivid", 0.2)

    shape = pick(rng, SHAPES, ["round", "cushion", "tonneau"] if soft > 0.55 else
                 (["square", "octagon", "round"] if soft < 0.3 else ["round", "cushion", "square"]), 0.8)
    if rng.random() < 0.35:
        shape = "round"   # the round watch is the norm; shaped cases are a choice
    sporty = era > 0.6 or heavy > 0.85
    if shape in ROUND_BEZEL_SHAPES:
        bezel = pick(rng, BEZELS, ["rotating", "plain"] if sporty else
                     (["fluted", "coin", "stepped"] if orn > 0.4 else ["plain", "stepped"]), 0.75)
    else:
        bezel = pick(rng, ["plain", "stepped"])
    lugs = pick(rng, LUGS, ["wire", "curved"] if era < 0.2 else (["hooded", "straight"] if era > 0.6 else
                ["curved", "straight"]), 0.7)

    metals = _studio_metals(st)
    metal = pick(rng, METALS, metals, 0.85)
    straps = _studio_straps(st)
    if heavy > 0.85 or (era > 0.6 and rng.random() < 0.35):
        straps = straps + ["bracelet", "mesh"]
    strap = pick(rng, STRAPS, straps or (["leather", "suede"] if soft > 0.5 else ["leather", "bracelet"]), 0.8)

    neutrals, accents = list(st.neutrals), list(st.accents)
    dial = pick(rng, neutrals + accents, neutrals, 0.6)
    strap_col = pick(rng, neutrals + accents, accents if rng.random() < 0.5 else neutrals, 0.85)
    if strap in ("leather", "pebbled", "suede") and rng.random() < 0.45:
        strap_col = rng.choice(["cognac", "tobacco", "chocolate", "tan", "oxblood", "soot", "navy", "olive"])
    accent = pick(rng, accents + ([st.bold] if st.bold else []), [st.bold] if st.bold else accents, 0.8)

    # at most one bold choice, usually: a bold dial, a bold strap, or a bold seconds hand
    accent_seconds = rng.random() < 0.35 + 0.3 * vivid
    if st.bold and rng.random() < 0.3 + 0.4 * vivid:
        where = rng.choice(["dial", "strap", "accent"])
        if where == "dial":
            dial = st.bold
        elif where == "strap" and strap not in METAL_STRAPS:
            strap_col = st.bold
        else:
            accent, accent_seconds = st.bold, True

    # a designer picks hands that read: try the studio's instinct first, then the most legible tone
    light_dial = lightness(dial) > 0.6
    tone = pick(rng, TONES, (["black", "blued", "metal"] if light_dial else ["metal", "white"]), 0.85)
    if rng.random() < 0.7:
        best = sorted(TONES, key=lambda k: -_contrast(_tone_colour(k, metal), dial))
        if _contrast(_tone_colour(tone, metal), dial) < 0.3:
            tone = best[0] if rng.random() < 0.7 else best[1]
    if tone == "blued" and rng.random() < 0.7:
        accent_seconds = False
    if strap in METAL_STRAPS and lugs == "wire":
        lugs = "curved"
    if strap == "nylon" and lugs == "hooded":
        lugs = "straight"

    p = {
        "case_shape": shape,
        "diameter": biased(rng, 28.0, 44.0, 0.2 + 0.55 * heavy + (0.15 if sporty else 0), 0.24),
        "thickness": biased(rng, 6.5, 15.0, 0.1 + 0.45 * heavy + (0.2 if sporty else 0), 0.2),
        "bezel": bezel,
        "bezel_width": biased(rng, 0.05, 0.2, 0.7 if bezel in ("rotating", "fluted", "coin") else 0.3, 0.2),
        "lugs": lugs,
        "lug_length": biased(rng, 0.6, 1.25, 0.3 + 0.4 * (1 - heavy), 0.28),
        "crown": pick(rng, CROWNS, ["onion", "small"] if era < 0.3 else (["large", "flat"] if sporty else
                      ["small", "flat"]), 0.7),
        "case_metal": metal,
        "dial_color": dial,
        "dial_finish": pick(rng, FINISHES, ["sunburst", "lacquer"] if t.get("organic", 0.5) < 0.4 else
                            ["grained", "linen"], 0.65),
        "indices": pick(rng, INDICES, ["roman", "dots"] if orn > 0.45 else (["batons", "none"] if orn < 0.15 else
                        ["batons", "dots"]), 0.7),
        "hands": pick(rng, HANDS, ["leaf", "dauphine"] if (soft > 0.55 or era < 0.25) else ["baton", "sword"], 0.75),
        "hand_tone": tone,
        "accent_seconds": accent_seconds,
        "accent_color": accent,
        "subdial": "small_seconds" if rng.random() < 0.15 + 0.35 * orn else "none",
        "date": rng.random() < 0.25 + 0.3 * era,
        "dome": biased(rng, 0.0, 1.0, 0.75 - 0.6 * era, 0.22),
        "strap": strap,
        "strap_color": strap_col,
        "stitch": pick(rng, STITCH, ["contrast", "tonal"] if orn > 0.4 else ["tonal", "none"], 0.75),
        "buckle": pick(rng, BUCKLES, ["round"] if soft > 0.5 else ["square", "bar"], 0.7),
    }
    return repair(p)


def repair(p: dict) -> dict:
    p = dict(p)
    if p["case_shape"] not in ROUND_BEZEL_SHAPES and p["bezel"] in ("fluted", "coin", "rotating"):
        p["bezel"] = "stepped"
    if p["strap"] in METAL_STRAPS:
        p["stitch"] = "none"
    if p["strap"] in ("rubber", "nylon") and p["stitch"] == "contrast":
        p["stitch"] = "tonal"
    if p["subdial"] == "small_seconds" and p["diameter"] < 31:
        p["subdial"] = "none"
    return p


def strap_colour(p: dict) -> str:
    return metal_colour(p["case_metal"]) if p["strap"] in METAL_STRAPS else p["strap_color"]


def colours(p: dict) -> list[str]:
    out = [strap_colour(p), p["dial_color"], metal_colour(p["case_metal"])]
    if p["hand_tone"] == "blued":
        out.append(TONE_COLOUR["blued"])
    if p["accent_seconds"]:
        out.append(p["accent_color"])
    return out


def materials(p: dict) -> list[str]:
    if p["strap"] in METAL_STRAPS:
        return [p["case_metal"]]
    return [STRAP_MATERIAL[p["strap"]], p["case_metal"]]


def shape_features(p: dict) -> dict[str, float]:
    d = (p["diameter"] - 28) / 16
    th = (p["thickness"] - 6.5) / 8.5
    strap_w = {"bracelet": 1.0, "mesh": 0.7, "rubber": 0.6, "leather": 0.45, "pebbled": 0.5, "suede": 0.4,
               "nylon": 0.15}[p["strap"]]
    soft = {"round": 0.7, "cushion": 0.9, "tonneau": 0.7, "square": 0.25, "octagon": 0.15}[p["case_shape"]]
    soft += {"curved": 0.08, "straight": -0.1, "hooded": -0.05, "wire": 0.05}[p["lugs"]]
    soft += {"fluted": -0.12, "coin": -0.08, "rotating": -0.05, "stepped": -0.03, "plain": 0.0}[p["bezel"]]
    soft += 0.1 * p["dome"] + (0.08 if p["strap"] == "suede" else 0)
    orn = 0.08
    orn += {"fluted": 0.25, "coin": 0.15, "rotating": 0.22, "stepped": 0.08, "plain": 0.0}[p["bezel"]]
    orn += {"roman": 0.2, "dots": 0.06, "batons": 0.08, "none": 0.0}[p["indices"]]
    orn += 0.12 if p["subdial"] != "none" else 0
    orn += 0.05 if p["date"] else 0
    orn += {"sunburst": 0.08, "linen": 0.08, "grained": 0.03, "lacquer": 0.0}[p["dial_finish"]]
    orn += 0.06 if p["stitch"] == "contrast" else 0
    orn += 0.08 if p["strap"] in METAL_STRAPS else 0
    era = 0.45
    era += {"wire": -0.3, "curved": -0.1, "straight": 0.05, "hooded": 0.2}[p["lugs"]]
    era += {"dauphine": -0.12, "leaf": -0.15, "baton": 0.05, "sword": 0.1}[p["hands"]]
    era += 0.2 if p["bezel"] == "rotating" else 0
    era += 0.15 if p["strap"] in ("rubber", "nylon") else 0
    era += {"roman": -0.12}.get(p["indices"], 0) - 0.15 * p["dome"]
    era += 0.1 if p["case_shape"] in ("octagon", "square") else 0
    dress = (1 - d) * 0.5 + (1 - th) * 0.5
    return {
        "weight": min(1, max(0, 0.45 * d + 0.3 * th + 0.25 * strap_w)),
        "softness": min(1, max(0, soft)),
        "ornament": min(1, max(0, orn)),
        "era": min(1, max(0, era)),
        "organic": min(1, max(0, 0.15 + (0.15 if p["strap"] in ("suede", "leather", "pebbled") else 0)
                              + (0.1 if p["case_metal"] in ("bronze", "brass_aged") else 0))),
        "precious": min(1, max(0, 0.3 * dress + (0.25 if p["subdial"] != "none" else 0)
                               + (0.15 if p["bezel"] in ("fluted", "coin") else 0))),
    }


def bold_moves(p: dict) -> list[str]:
    moves = []
    if p["case_shape"] in ("tonneau", "octagon"):
        moves.append(f"{p['case_shape']} case")
    if p["diameter"] > 42.5:
        moves.append("oversized case")
    if p["thickness"] / p["diameter"] > 0.34:
        moves.append("chunky case")
    if p["bezel"] == "fluted" and p["bezel_width"] > 0.15:
        moves.append("deep fluted bezel")
    return moves


def _contrast(a: str, b: str) -> float:
    return abs(lightness(a) - lightness(b))


def rules(p: dict) -> list[tuple[str, float, bool, str]]:
    out = []
    D, T = p["diameter"], p["thickness"]
    ratio = T / D
    if ratio > 0.42:
        out.append(("proportion", 0.0, True, f"{T:.1f} mm thick on {D:.0f} mm reads as a puck"))
    elif ratio < 0.19 and p["bezel"] == "rotating":
        out.append(("proportion", 0.2, False, "dive bezel on a wafer-thin case"))
    if p["bezel_width"] > 0.16 and D < 33:
        out.append(("proportion", 0.0, True, "bezel swallows a small dial"))
    if p["lug_length"] > 1.1 and p["case_shape"] in ("square", "tonneau"):
        out.append(("proportion", 0.15, False, "long lugs stretch an already long case"))
    if p["crown"] == "large" and D < 32:
        out.append(("proportion", 0.2, False, "big crown on a small case"))

    # legibility: hands and markers must read against the dial
    dial = p["dial_color"]
    hc = _contrast(hand_colour(p), dial)
    if hc < 0.15:
        out.append(("legibility", 0.0, True, f"hands vanish into the dial (dL {hc:.2f})"))
    elif hc < 0.28:
        out.append(("legibility", 0.2, False, f"hands low contrast (dL {hc:.2f})"))
    if p["indices"] != "none" and _contrast(index_colour(p), dial) < 0.12:
        out.append(("legibility", 0.15, False, "markers low contrast"))
    if p["accent_seconds"] and delta_e(p["accent_color"], dial) < 18:
        out.append(("legibility", 0.15, False, "accent seconds hand lost on the dial"))
    if p["indices"] == "none" and p["dial_finish"] in ("sunburst", "linen") and p["hands"] == "leaf":
        out.append(("legibility", 0.1, False, "no markers and thin hands on a busy dial"))

    # coherence: sport and dress parts shouldn't fight
    if p["bezel"] == "rotating":
        if p["lugs"] == "wire":
            out.append(("coherence", 0.0, True, "dive bezel on wire lugs"))
        if p["indices"] == "roman" or p["hands"] in ("dauphine", "leaf"):
            out.append(("coherence", 0.2, False, "dress hands or numerals under a dive bezel"))
        if p["strap"] == "suede":
            out.append(("coherence", 0.15, False, "suede on a dive watch"))
    if p["lugs"] == "wire" and p["strap"] in METAL_STRAPS:
        out.append(("geometry", 0.0, True, "a bracelet can't hang on wire lugs"))
    if p["lugs"] == "wire" and D > 40:
        out.append(("coherence", 0.2, False, "wire lugs on a big case"))
    if p["lugs"] == "hooded" and p["strap"] == "nylon":
        out.append(("geometry", 0.0, True, "hooded lugs leave no room for a pass-through strap end"))
    if p["case_metal"] in ("gold_18k", "rose_gold") and p["strap"] == "nylon":
        out.append(("coherence", 0.2, False, "precious metal on a nylon strap"))
    if p["case_metal"] in ("bronze", "brass_aged") and p["dial_finish"] == "lacquer" and p["strap"] in METAL_STRAPS:
        out.append(("coherence", 0.15, False, "patina metal bracelet with a mirror dial"))
    if p["subdial"] != "none" and p["indices"] == "roman" and p["date"]:
        out.append(("coherence", 0.15, False, "numerals, subdial and date crowd the dial"))
    if p["dial_finish"] == "lacquer" and p["indices"] == "none" and not p["date"] and p["subdial"] == "none" \
            and p["bezel"] == "plain":
        out.append(("interest", 0.15, False, "blank dial, plain bezel"))
    if p["dial_color"] == strap_colour(p) and p["hand_tone"] == "metal" and p["strap"] not in METAL_STRAPS:
        out.append(("interest", 0.1, False, "dial and strap the same colour"))
    if p["strap"] in ("rubber", "nylon") and p["dial_color"] in BOLD and p["strap_color"] in BOLD:
        out.append(("coherence", 0.0, True, "two loud colours"))
    return out


def describe(p: dict) -> str:
    shape = {"round": "round", "cushion": "cushion", "tonneau": "tonneau", "square": "square",
             "octagon": "octagonal"}[p["case_shape"]]
    extra = {"fluted": "fluted ", "coin": "coin-edge ", "rotating": "dive ", "stepped": "", "plain": ""}[p["bezel"]]
    return f"{extra}{shape}"


SPEC = TypeSpec(
    name="watch", label="Watch", params=PARAMS, sample=sample, colours=colours, materials=materials,
    shape_features=shape_features, bold_moves=bold_moves, rules=rules, repair=repair, describe=describe, scale=0.12,
)
