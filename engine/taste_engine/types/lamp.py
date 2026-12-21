"""Lamp: table and desk lamps. A base, a stem, a shade, and a warm bulb that is always on.

Dimensions are in centimetres. The Blender builder is art/blender/products/lamp.py.

Geometry is derived from a few unit controls so breeding stays smooth:
    base height  = f(base form, base_mass)        stem diameter = f(stem form, stem_weight)
    shade height = shade_diameter * shade_depth   visible stem  = height - base - shade (+ overlap)
"""
from __future__ import annotations

import random

from ..features import colour_of_material
from ..materials import MATERIALS
from ..spec import B, C, COL, F, I, MAT, TypeSpec, biased, pick

SHADES = ["drum", "cone", "dome", "globe", "pleated", "bell", "disc"]
BASES = ["disc", "puck", "dome", "cone", "block", "gourd", "sphere"]
STEMS = ["rod", "tapered", "turned", "column", "twin"]

# shade materials: translucent ones glow, opaque ones throw a pool of light
SHADE_MATS = ["linen", "paper", "canvas", "glass_opal", "porcelain_matte", "glass_smoked",
              "brass_aged", "brass_polished", "steel_brushed", "aluminium_anodised", "blackened_steel", "copper",
              "lacquer", "enamel", "glaze_satin", "glaze_gloss", "glaze_speckle"]
BASE_MATS = ["marble", "travertine", "onyx", "concrete", "walnut", "oak", "ash", "ebonised", "cherry",
             "glaze_gloss", "glaze_satin", "glaze_speckle", "porcelain_matte", "raw_clay",
             "brass_aged", "brass_polished", "bronze", "blackened_steel", "steel_brushed", "aluminium_anodised",
             "lacquer", "enamel", "tortoise", "glass_smoked"]
METALS = ["brass_aged", "brass_polished", "bronze", "copper", "steel_brushed", "steel_polished",
          "blackened_steel", "gunmetal"]

GLOWS = {"linen", "paper", "canvas", "glass_opal", "porcelain_matte", "glass_smoked"}
FABRIC = {"linen", "paper", "canvas"}
OPAQUE = {m for m in SHADE_MATS if m not in GLOWS}

# height range (cm) of each base form at base_mass 0 .. 1
BASE_H = {"disc": (1.0, 2.6), "puck": (2.8, 6.5), "dome": (4.0, 10.0), "cone": (6.0, 18.0),
          "block": (4.0, 22.0), "gourd": (14.0, 32.0), "sphere": (12.0, 26.0)}
# stem diameter (cm) at stem_weight 0 .. 1
STEM_D = {"rod": (0.8, 1.9), "twin": (0.6, 1.2), "tapered": (1.6, 4.2), "turned": (2.6, 5.2), "column": (3.4, 10.0)}
# natural depth (shade height / diameter) window for each shade form
DEPTH = {"drum": (0.5, 0.95), "cone": (0.5, 1.05), "pleated": (0.5, 0.95), "dome": (0.32, 0.62),
         "bell": (0.5, 0.92), "globe": (0.82, 1.05), "disc": (0.14, 0.32)}

PARAMS = [
    C("shade", SHADES, doc="shade silhouette"),
    F("shade_diameter", 18.0, 50.0, doc="cm, widest point of the shade"),
    F("shade_depth", 0.14, 1.05, doc="shade height / shade diameter"),
    F("shade_taper", 0.0, 0.6, doc="top narrower than bottom (cone) or curvature (dome, bell)"),
    F("height", 26.0, 74.0, doc="cm overall"),
    C("base", BASES, doc="base form"),
    F("base_width", 9.0, 32.0, doc="cm"),
    F("base_mass", 0.0, 1.0, doc="base height within the range of its form"),
    C("stem", STEMS, doc="stem form"),
    F("stem_weight", 0.0, 1.0, doc="stem thickness within the range of its form"),
    MAT("shade_mat", SHADE_MATS, group="material"),
    COL("shade_color"),
    MAT("base_mat", BASE_MATS, group="material"),
    COL("base_color"),
    MAT("metal", METALS, group="hardware", doc="stem tube, socket, fitter, finial"),
    C("switch", ["cord", "rotary", "push", "pull"], group="hardware"),
    C("finial", ["none", "ball", "acorn", "disc"], group="hardware"),
    C("trim", ["none", "piping", "band"], group="detail", doc="edge of the shade"),
    I("pleats", 0, 44, group="detail", doc="folds on a pleated shade, else 0"),
    F("fluting", 0.0, 1.0, group="finish", doc="vertical grooves cut into the base"),
    F("bulb_kelvin", 2200.0, 3000.0, group="finish", doc="colour of the light"),
    B("diffuser", group="detail", doc="opal disc closing the bottom of an open shade"),
]
_P = {p.name: p for p in PARAMS}


# ---------------------------------------------------------------- derived geometry
def base_height(p: dict) -> float:
    lo, hi = BASE_H[p["base"]]
    h = lo + (hi - lo) * p["base_mass"]
    if p["base"] == "sphere":
        h = min(h, p["base_width"] * 0.95)
    return h


def stem_diameter(p: dict) -> float:
    lo, hi = STEM_D[p["stem"]]
    return lo + (hi - lo) * p["stem_weight"]


def shade_height(p: dict) -> float:
    return p["shade_diameter"] * p["shade_depth"]


def stem_visible(p: dict) -> float:
    """Length of stem showing between the base and the shade's lower edge (cm)."""
    return p["height"] - base_height(p) - shade_height(p)


def is_mushroom(p: dict) -> bool:
    return p["shade"] in ("dome", "bell", "disc")


# ---------------------------------------------------------------- sampling
def _choose_mat(rng: random.Random, options: list[str], studio_prefs: list[str], fallback: list[str], p_pref=0.8) -> str:
    pref = [m for m in studio_prefs if m in options]
    return pick(rng, options, pref or [m for m in fallback if m in options], p_pref)


def sample(rng: random.Random, st) -> dict:
    t = st.traits
    soft, heavy, orn = t.get("softness", 0.5), t.get("weight", 0.5), t.get("ornament", 0.3)
    era, organic = t.get("era", 0.5), t.get("organic", 0.5)
    studio_mats = list(st.materials) + list(st.metals)

    if soft > 0.6:
        shade = pick(rng, SHADES, ["dome", "globe", "bell", "drum", "pleated"], 0.85)
    elif soft < 0.3:
        shade = pick(rng, SHADES, ["cone", "drum", "disc", "dome"], 0.85)
    else:
        shade = pick(rng, SHADES)
    if orn > 0.4 and rng.random() < 0.35:
        shade = "pleated"

    shade_mat = _choose_mat(rng, SHADE_MATS, studio_mats,
                            ["linen", "paper", "glass_opal"] if organic > 0.4 else ["steel_brushed", "lacquer", "enamel"])
    if shade == "pleated" and shade_mat not in FABRIC and rng.random() < 0.85:
        shade_mat = rng.choice(["linen", "paper", "canvas"])
    if shade == "globe" and shade_mat in OPAQUE and rng.random() < 0.8:
        shade_mat = rng.choice(["paper", "glass_opal", "porcelain_matte"])

    if heavy > 0.7:
        base = pick(rng, BASES, ["gourd", "block", "sphere", "cone", "puck"], 0.85)
    elif heavy < 0.35:
        base = pick(rng, BASES, ["disc", "puck", "dome"], 0.85)
    else:
        base = pick(rng, BASES)
    base_mat = _choose_mat(rng, BASE_MATS, studio_mats,
                           ["oak", "walnut", "marble"] if organic > 0.4 else ["steel_brushed", "blackened_steel", "concrete"])
    stem = pick(rng, STEMS, ["turned", "column"] if heavy > 0.6 and organic > 0.4 else
                (["rod", "twin", "tapered"] if heavy < 0.5 else ["rod", "tapered", "column"]), 0.75)
    metal = _choose_mat(rng, METALS, list(st.metals), ["brass_aged", "steel_brushed"], 0.9)

    if shade == "disc" and shade_mat in FABRIC and rng.random() < 0.85:
        shade_mat = pick(rng, SHADE_MATS, [m for m in studio_mats if m in OPAQUE] or ["lacquer", "steel_brushed"], 0.9)
    if MATERIALS[base_mat].family == "metal" and rng.random() < 0.75:
        metal = base_mat if base_mat in METALS else metal

    # one bold move, chosen up front (or none): a loud colour or an exaggerated form
    bold = rng.choices(["none", "colour", "oversized", "slender", "monument", "fluting", "column", "hat"],
                       [0.3, 0.2 if st.bold else 0.0, 0.1, 0.08, 0.09, 0.07, 0.06, 0.05])[0]
    if bold == "hat":
        shade = "disc"
        if shade_mat in FABRIC:
            shade_mat = pick(rng, SHADE_MATS, [m for m in studio_mats if m in OPAQUE] or ["lacquer", "steel_brushed"], 0.9)
    if bold == "monument" and base not in ("gourd", "sphere", "block"):
        base = rng.choice(["gourd", "sphere", "block"])
    if bold == "column":
        stem = "column"

    lo, hi = DEPTH[shade]
    colours = list(st.neutrals) + list(st.accents)
    main = pick(rng, colours, list(st.neutrals), 0.7)
    second = pick(rng, colours, list(st.accents) or None, 0.55)
    D = biased(rng, 18.0, 50.0, 0.42 + 0.15 * soft - 0.1 * (shade == "globe"), 0.2)
    if bold == "hat":
        D = round(rng.uniform(41, 50), 4)
    p = {
        "shade": shade,
        "shade_diameter": D,
        "shade_depth": round(rng.uniform(lo, hi), 4),
        "shade_taper": biased(rng, 0.0, 0.6, {"cone": 0.65, "drum": 0.12, "pleated": 0.35}.get(shade, 0.45), 0.2),
        "height": 50.0,
        "base": base,
        "base_width": round(min(32.0, max(9.0, D * rng.uniform(0.38, 0.5 + 0.35 * heavy))), 4),
        "base_mass": biased(rng, 0.0, 1.0, 0.25 + 0.55 * heavy, 0.25),
        "stem": stem,
        "stem_weight": biased(rng, 0.0, 1.0, 0.2 + 0.6 * heavy, 0.25),
        "shade_mat": shade_mat,
        "shade_color": st.bold if bold == "colour" else main,
        "base_mat": base_mat,
        "base_color": second if rng.random() < 0.6 else main,
        "metal": metal,
        "switch": pick(rng, ["cord", "rotary", "push", "pull"], ["rotary", "pull"] if era < 0.35 else ["cord", "push"], 0.7),
        "finial": "none" if shade == "disc" else pick(rng, ["none", "ball", "acorn", "disc"],
                                                     ["acorn", "ball"] if orn > 0.4 else ["none", "disc"], 0.75),
        "trim": pick(rng, ["none", "piping", "band"], ["piping", "band"] if orn > 0.35 else ["none"], 0.7),
        "pleats": rng.choice([16, 20, 24, 28, 32, 36, 40]) if shade == "pleated" else 0,
        "fluting": biased(rng, 0.0, 1.0, 0.1 + 0.4 * orn, 0.2) if rng.random() < 0.2 + orn else 0.0,
        "bulb_kelvin": biased(rng, 2200.0, 3000.0, 0.45, 0.25),
        "diffuser": rng.random() < 0.3,
    }
    if bold == "monument":
        p["base_mass"] = round(rng.uniform(0.7, 1.0), 4)
        p["base_width"] = round(min(32.0, max(p["base_width"], D * 0.6)), 4)
    if bold == "fluting":
        p["fluting"] = round(rng.uniform(0.78, 1.0), 4)
        if p["base"] in ("disc", "puck"):
            p["base"] = rng.choice(["cone", "gourd", "block", "dome"])
    if bold == "column":
        p["stem_weight"] = round(rng.uniform(0.65, 1.0), 4)
        p["base_width"] = round(min(32.0, max(p["base_width"], stem_diameter(p) * 1.6)), 4)
    # height: aim for a shade 30-45% of the lamp (mushrooms: shade close over a short body)
    sh, bh = shade_height(p), base_height(p)
    if is_mushroom(p):
        H = sh + bh + rng.uniform(4, 26)
    elif p["shade"] == "globe":
        H = sh + bh + rng.uniform(2, D * 0.9)
    else:
        H = sh / rng.uniform(0.3, 0.48)
    if bold == "oversized":
        p["shade_diameter"] = D = round(rng.uniform(40, 50), 4)
        H = min(H, D * rng.uniform(0.75, 0.92))
    if bold == "slender":
        p["shade_diameter"] = D = round(min(D, rng.uniform(19, 25)), 4)
        H = max(H, D * rng.uniform(2.8, 3.2))
    if bold == "monument":
        H = min(H, bh / rng.uniform(0.5, 0.58))
    H = max(H, shade_height(p) + bh + rng.uniform(2, 8))
    p["height"] = round(min(74.0, max(26.0, H + rng.gauss(0, 2))), 4)
    return repair(p)


def repair(p: dict) -> dict:
    """Internal constraints only (things that can't be built), not taste."""
    p = dict(p)
    for name in ("shade_diameter", "shade_depth", "shade_taper", "height", "base_width", "base_mass",
                 "stem_weight", "fluting", "bulb_kelvin"):
        p[name] = _P[name].clamp(p[name])
    if p["shade"] == "pleated":
        if p["pleats"] < 12:
            p["pleats"] = 24
    else:
        p["pleats"] = 0
    if p["shade"] == "globe":
        p["finial"] = "none"           # no fitter on top of a globe
        if p["switch"] in ("rotary", "pull"):
            p["switch"] = "cord"         # the socket is sealed inside
    if p["shade_mat"] not in FABRIC and p["trim"] == "piping":
        p["trim"] = "band"               # rigid shades get a rolled metal edge, not fabric piping
    if p["shade"] in ("globe", "disc") or p["shade_mat"] not in GLOWS:
        p["diffuser"] = False
    if p["base"] in ("disc", "puck"):
        p["fluting"] = 0.0 if p["fluting"] < 0.5 else p["fluting"]
    return p


# ---------------------------------------------------------------- perception
def stem_material(p: dict) -> str:
    return p["base_mat"] if p["stem"] in ("turned", "column") else p["metal"]


def colours(p: dict) -> list[str]:
    shade = colour_of_material(p["shade_mat"], p["shade_color"])
    base = colour_of_material(p["base_mat"], p["base_color"])
    metal = colour_of_material(p["metal"], None)
    if p["base"] in ("gourd", "sphere", "block") and base_height(p) > shade_height(p) * 0.9:
        out = [base, shade]
    else:
        out = [shade, base]
    out.append(metal)
    return out


def materials(p: dict) -> list[str]:
    # socket, fitter and stem tube are always metal
    return [p["shade_mat"], p["base_mat"], p["metal"]]


_SOFT = {"globe": 0.95, "dome": 0.85, "bell": 0.7, "pleated": 0.55, "drum": 0.45, "cone": 0.3, "disc": 0.2}
_BSOFT = {"sphere": 0.95, "gourd": 0.85, "dome": 0.8, "puck": 0.5, "disc": 0.4, "cone": 0.35, "block": 0.05}
_ERA = {"globe": 0.6, "dome": 0.55, "disc": 0.8, "cone": 0.6, "drum": 0.35, "bell": 0.2, "pleated": 0.1}


def shape_features(p: dict) -> dict[str, float]:
    bh = base_height(p)
    base_vol = p["base_width"] ** 2 * bh
    weight = min(1.0, max(0.0, 0.45 * (base_vol / 9000) ** 0.5 + 0.35 * p["stem_weight"]
                          + 0.2 * (p["shade_diameter"] / p["height"] - 0.35)))
    soft = 0.55 * _SOFT[p["shade"]] + 0.35 * _BSOFT[p["base"]] + (0.1 if p["stem"] in ("turned", "column") else 0)
    orn = 0.1 + (0.3 if p["shade"] == "pleated" else 0) + 0.3 * p["fluting"] \
        + (0.12 if p["stem"] == "turned" else 0) + (0.08 if p["finial"] in ("acorn", "ball") else 0) \
        + (0.08 if p["trim"] != "none" else 0)
    organic = 0.25 + (0.3 if p["shade_mat"] in FABRIC else 0) + (0.2 if p["stem"] == "turned" else 0) \
        + (0.15 if p["base"] in ("gourd", "sphere") else 0)
    return {
        "weight": weight,
        "softness": min(1.0, soft),
        "ornament": min(1.0, orn),
        "era": _ERA[p["shade"]] * 0.7 + (0.3 if p["stem"] in ("rod", "twin") else 0.05),
        "organic": min(1.0, organic),
        "precious": 0.15 if p["finial"] != "none" else 0.0,
    }


def bold_moves(p: dict) -> list[str]:
    moves = []
    if p["shade_diameter"] / p["height"] > (1.2 if is_mushroom(p) else 0.95):
        moves.append("oversized shade")
    if p["height"] / p["shade_diameter"] > 2.7:
        moves.append("tall and slender")
    if p["base"] in ("gourd", "sphere", "block") and base_height(p) / p["height"] > 0.48:
        moves.append("monumental base")
    if p["stem"] == "column" and stem_diameter(p) > 7.5:
        moves.append("massive column")
    if p["fluting"] > 0.75 and p["base"] in ("gourd", "cone", "block", "sphere", "dome"):
        moves.append("deep fluting")
    if p["shade"] == "disc" and p["shade_diameter"] > 40:
        moves.append("wide hat")
    return moves


def rules(p: dict) -> list[tuple[str, float, bool, str]]:
    out = []
    H, D = p["height"], p["shade_diameter"]
    sh, bh, bw = shade_height(p), base_height(p), p["base_width"]
    sd = stem_diameter(p)
    vis = stem_visible(p)
    lo, hi = DEPTH[p["shade"]]
    sm, bm = p["shade_mat"], p["base_mat"]

    # --- broken geometry
    if vis < 1.5:
        out.append(("broken", 0.0, True, "shade collides with the base"))
    if sd > bw * 0.8 and p["base"] not in ("gourd", "sphere"):
        out.append(("broken", 0.0, True, "stem wider than the base it stands on"))
    if p["stem"] == "column" and sd > D * 0.45:
        out.append(("broken", 0.0, True, "column as wide as the shade"))
    if p["shade_depth"] < lo - 0.08 or p["shade_depth"] > hi + 0.08:
        out.append(("broken", 0.0, True, f"{p['shade']} shade cannot be {p['shade_depth']:.2f} deep"))
    elif p["shade_depth"] < lo or p["shade_depth"] > hi:
        out.append(("proportion", 0.15, False, f"{p['shade']} shade is stretched"))
    if p["shade"] == "globe" and p["stem"] == "column" and sd > D * 0.3:
        out.append(("broken", 0.0, True, "globe balanced on a pillar"))

    # --- stability: a tall, top-heavy lamp on a small footprint tips over
    reach = max(bw, sd) / 2
    if p["base"] == "sphere":
        reach *= 0.55          # a ball only touches the table near its middle
    if p["base"] == "dome":
        reach *= 0.9
    tip = (H * 0.55) / max(0.5, reach) * (1.0 + 0.4 * (sm in ("glaze_satin", "glaze_gloss", "glaze_speckle", "porcelain_matte")))
    heavy_base = bm in ("marble", "travertine", "onyx", "concrete", "bronze", "brass_aged", "brass_polished",
                        "blackened_steel", "steel_brushed", "glaze_gloss", "glaze_satin", "glaze_speckle", "raw_clay")
    if heavy_base:
        tip *= 0.8
    if tip > 7.0:
        out.append(("stability", 0.0, True, "tips over: footprint too small for its height"))
    elif tip > 5.0:
        out.append(("stability", 0.2, False, "looks like it might tip"))
    if p["base"] == "disc" and bw < D * 0.38 and H > 40:
        out.append(("stability", 0.2, False, "big shade on a small plate"))

    # --- proportion (classic table-lamp rules, relaxed for mushroom lamps)
    if not is_mushroom(p) and p["shade"] != "globe":
        r = sh / H
        if r > 0.58:
            out.append(("proportion", 0.3, False, "shade swallows the lamp"))
        elif r < 0.2:
            out.append(("proportion", 0.25, False, "shade too small for the stem"))
        if bw > D * 0.92:
            out.append(("proportion", 0.0, True, "base wider than the shade"))
        if D < (H - sh) * 0.55:
            out.append(("proportion", 0.2, False, "narrow shade on a long body"))
    else:
        if bw > D * 1.05:
            out.append(("proportion", 0.0, True, "base wider than the shade"))
        if p["shade"] == "globe" and vis > D * 1.8:
            out.append(("proportion", 0.25, False, "globe floats too far above its base"))
        if p["shade"] in ("dome", "bell") and vis > D * 2.2:
            out.append(("proportion", 0.2, False, "mushroom on a stalk: shade too far from base"))
    if bh > H * 0.62:
        out.append(("proportion", 0.0, True, "base is most of the lamp"))
    if p["stem"] == "column" and p["base"] in ("gourd", "sphere"):
        out.append(("coherence", 0.3, False, "column on a gourd: two bodies"))
    if p["stem"] == "turned" and p["base"] in ("block",) and bm in ("concrete", "steel_brushed", "blackened_steel"):
        out.append(("coherence", 0.25, False, "turned spindle in a machined material"))
    if p["stem"] == "turned" and MATERIALS[bm].family in ("metal", "stone", "glass", "polymer") and bm not in ("brass_aged", "brass_polished", "bronze", "marble"):
        out.append(("coherence", 0.2, False, "turned spindle reads as wood; this material fights it"))

    # --- material logic
    if p["shade"] == "pleated" and sm not in FABRIC:
        out.append(("material", 0.0, True, f"pleats in {MATERIALS[sm].label} are not buildable"))
    if p["shade"] == "globe" and sm in OPAQUE:
        out.append(("material", 0.0, True, "opaque globe hides the light"))
    if p["shade"] == "disc" and sm in FABRIC:
        out.append(("material", 0.0, True, "a flat disc of fabric sags"))
    if p["shade"] in ("dome", "bell") and sm in ("linen", "canvas"):
        out.append(("material", 0.2, False, "soft fabric on a hard dome form"))
    if sm in OPAQUE and p["shade"] in ("drum", "pleated"):
        out.append(("light", 0.15, False, "an opaque drum hides its own light"))
    if sm in ("glass_smoked",) and p["shade"] in ("drum", "cone", "pleated"):
        out.append(("material", 0.15, False, "smoked glass works as a dome or globe, not a drum"))
    if MATERIALS[sm].family == "ceramic" and sm != "porcelain_matte" and D > 40:
        out.append(("material", 0.2, False, "stoneware shade this wide is too heavy to sit on a stem"))
    if bm == "glass_smoked" and p["base"] in ("disc", "puck"):
        out.append(("material", 0.2, False, "thin smoked-glass plate looks fragile"))
    if MATERIALS[bm].family == "wood" and p["base"] == "sphere" and bw > 26:
        out.append(("material", 0.15, False, "a solid wood ball this size splits"))

    # --- coherence and character
    if p["shade"] in ("cone", "disc") and p["base"] in ("gourd", "sphere") and p["stem"] == "turned":
        out.append(("coherence", 0.25, False, "sharp shade on a soft, ornamented body"))
    if p["shade"] == "globe" and p["base"] == "block" and p["stem"] in ("turned",):
        out.append(("coherence", 0.2, False, "three different languages"))
    if p["shade"] == "pleated" and p["fluting"] > 0.5:
        out.append(("coherence", 0.2, False, "pleats and fluting compete"))
    if p["finial"] == "acorn" and _ERA[p["shade"]] > 0.55:
        out.append(("coherence", 0.15, False, "period finial on a modern shade"))
    if p["finial"] != "none" and p["shade"] == "disc":
        out.append(("coherence", 0.15, False, "finial on a flat hat"))
    if p["trim"] == "piping" and p["shade_color"] == p["base_color"] and MATERIALS[sm].tinted:
        out.append(("interest", 0.1, False, "piping in the shade's own colour is invisible"))
    if p["bulb_kelvin"] > 2850 and sm in ("glass_smoked", "brass_aged", "copper"):
        out.append(("light", 0.1, False, "cool light in a warm, dark shade"))
    if p["switch"] == "pull" and p["shade"] in ("drum", "pleated", "cone") and sh / H > 0.45:
        out.append(("ergonomics", 0.15, False, "pull chain buried in a deep shade"))
    if p["switch"] == "push" and p["base"] in ("disc",) and bh < 1.6:
        out.append(("ergonomics", 0.15, False, "no room for a push switch in a thin plate"))
    return out


def describe(p: dict) -> str:
    return {"drum": "drum-shade", "cone": "cone-shade", "dome": "mushroom", "globe": "globe",
            "pleated": "pleated", "bell": "bell", "disc": "disc-hat"}[p["shade"]]


SPEC = TypeSpec(
    name="lamp", label="Lamp", params=PARAMS, sample=sample, colours=colours, materials=materials,
    shape_features=shape_features, bold_moves=bold_moves, rules=rules, repair=repair, describe=describe, scale=0.65,
)
