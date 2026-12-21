"""Chair: dining chairs, lounge chairs, stools, armchairs and slipper chairs.

Dimensions are in centimetres (seat height is to the top of the seat at the front edge,
back height is measured above the seat). The Blender builder is art/blender/products/chair.py.
"""
from __future__ import annotations

import random

from ..features import colour_of_material
from ..spec import B, C, COL, F, I, MAT, TypeSpec, biased, pick

ARCHETYPES = ["dining", "lounge", "stool", "armchair", "slipper"]
BACKS = ["none", "spindle", "ladder", "rail", "panel", "wrap"]
LEGS = ["straight", "tapered", "splayed", "turned", "block", "sled", "plinth"]
ARMS = ["none", "rail", "panel", "roll"]
UPHOLSTERY = ["none", "seat_pad", "seat", "full"]
COVERS = ["boucle", "calf_smooth", "leather_pebbled", "suede", "linen", "wool_felt", "corduroy", "canvas"]
WOODS = ["oak", "walnut", "ash", "ebonised", "cherry"]
METALS = ["steel_brushed", "steel_polished", "blackened_steel", "brass_aged", "brass_polished", "bronze",
          "aluminium_anodised"]
FRAMES = WOODS + ["lacquer"] + METALS
LEATHERS = {"calf_smooth", "leather_pebbled", "suede"}

PARAMS = [
    C("archetype", ARCHETYPES, doc="what kind of chair"),
    F("seat_height", 34.0, 80.0, doc="cm, floor to top of seat at the front"),
    F("seat_width", 30.0, 84.0, doc="cm, the sitting area (arms add outside it)"),
    F("seat_depth", 30.0, 74.0, doc="cm"),
    F("back_height", 0.0, 66.0, doc="cm above the seat"),
    F("back_angle", 0.0, 30.0, doc="degrees of recline"),
    C("back_shape", BACKS),
    F("roundness", 0.0, 1.0, doc="corner and edge radii: crisp 0 .. pillowy 1"),
    C("leg_style", LEGS, group="hardware"),
    I("leg_count", 3, 4, group="hardware"),
    F("leg_thick", 1.6, 7.0, group="hardware", doc="cm; metal frames use it as tube diameter"),
    B("stretchers", group="hardware", doc="rungs or a foot ring between the legs"),
    C("arms", ARMS, group="hardware"),
    C("upholstery", UPHOLSTERY, group="finish", doc="bare, a loose pad, an upholstered seat, or seat and back"),
    F("cushion", 2.0, 20.0, group="finish", doc="cm seat cushion thickness"),
    F("softness", 0.0, 1.0, group="finish", doc="crown, sag and creasing of the upholstery"),
    C("piping", ["none", "self", "contrast"], group="detail"),
    C("tufting", ["none", "buttons", "channels"], group="detail"),
    MAT("cover", COVERS, group="material", doc="upholstery"),
    MAT("frame", FRAMES, group="material", doc="legs and structure"),
    MAT("wood", WOODS, group="material", doc="seat board and rails when the frame is metal"),
    COL("cover_color"),
    COL("frame_color", doc="only for lacquer and anodised frames"),
    COL("accent_color", doc="contrast piping and buttons"),
]

# Typical ranges per archetype: (seat_height, seat_width, seat_depth, back_height, back_angle, cushion)
ARCH_RANGES = {
    "dining": ((43, 48), (42, 54), (40, 50), (30, 52), (4, 12), (4, 8)),
    "stool": ((45, 77), (30, 42), (30, 40), (0, 22), (0, 8), (3, 7)),
    "lounge": ((36, 42), (58, 76), (56, 70), (40, 62), (12, 24), (10, 18)),
    "armchair": ((41, 46), (54, 70), (52, 64), (36, 56), (8, 16), (12, 18)),
    "slipper": ((37, 43), (52, 66), (50, 62), (42, 64), (8, 16), (10, 16)),
}


def is_metal(m: str) -> bool:
    return m in METALS


def is_wood(m: str) -> bool:
    return m in WOODS


def _w(rng: random.Random, opts: dict) -> str:
    tot = sum(opts.values())
    x = rng.random() * tot
    for k, v in opts.items():
        x -= v
        if x <= 0:
            return k
    return list(opts)[-1]


def _in(rng: random.Random, lohi: tuple[float, float], target: float, spread: float = 0.22) -> float:
    lo, hi = lohi
    return biased(rng, lo, hi, target, spread)


def sample(rng: random.Random, st) -> dict:
    t = st.traits
    soft, heavy, orn = t.get("softness", 0.5), t.get("weight", 0.5), t.get("ornament", 0.3)
    era, org, vivid = t.get("era", 0.5), t.get("organic", 0.5), t.get("vivid", 0.2)
    arch = _w(rng, {"dining": 1.4 - 0.6 * soft, "stool": 0.5 + 0.8 * (1 - heavy), "lounge": 0.6 + 0.6 * soft,
                    "armchair": 0.3 + 0.9 * heavy * soft + 0.3 * orn, "slipper": 0.3 + 0.6 * soft})
    rs = ARCH_RANGES[arch]

    # frame: studio metals and woods
    woods = [m for m in st.materials if m in WOODS]
    frame_pref = woods + (["lacquer"] if "lacquer" in st.materials else []) + [m for m in st.metals if m in METALS]
    frame = pick(rng, FRAMES, frame_pref or ["oak", "walnut"], 0.85)
    if org > 0.7 and rng.random() < 0.6:
        frame = pick(rng, WOODS, woods or ["oak"], 0.9)
    wood = pick(rng, WOODS, woods or ["oak", "walnut", "ash"], 0.8)
    cover = pick(rng, COVERS, [m for m in st.materials if m in COVERS] or ["linen", "wool_felt", "boucle"], 0.85)

    # back, legs, arms by archetype
    if arch == "dining":
        back = _w(rng, {"spindle": 0.6 + orn, "ladder": 0.6 + 0.6 * (1 - era), "rail": 1.0, "panel": 0.8 + 0.4 * soft,
                        "wrap": 0.4 + 0.4 * soft})
        legs = _w(rng, {"straight": 1.0, "tapered": 1.2, "splayed": 0.6 + org, "turned": 0.3 + (1 - era) * orn * 2,
                        "block": 0.3 + heavy, "sled": 0.6 if is_metal(frame) else 0.0})
        arms = "rail" if rng.random() < 0.15 + 0.15 * heavy else "none"
        uph = _w(rng, {"none": 1.2 - soft * 0.5, "seat_pad": 0.6, "seat": 0.8, "full": 0.3 + soft})
    elif arch == "stool":
        back = "rail" if rng.random() < 0.22 else "none"
        legs = _w(rng, {"straight": 1.0, "tapered": 1.0, "splayed": 0.6 + org, "turned": 0.2 + orn * (1 - era),
                        "block": 0.2 + heavy * 0.6})
        arms = "none"
        uph = _w(rng, {"none": 1.4 - soft * 0.4, "seat_pad": 0.5, "seat": 0.4 + soft})
    elif arch == "lounge":
        back = _w(rng, {"rail": 1.0, "spindle": 0.4 + orn * 0.5, "panel": 0.6 + soft, "wrap": 0.4 + soft * 0.6})
        legs = _w(rng, {"tapered": 1.0, "splayed": 0.8, "sled": 0.8 if is_metal(frame) else 0.0, "plinth": 0.3 + heavy * 0.6,
                        "block": 0.3 + heavy * 0.4})
        arms = _w(rng, {"none": 0.8, "rail": 1.0, "panel": 0.3 + soft * 0.6})
        uph = "full" if rng.random() < 0.8 else "seat"
    elif arch == "armchair":
        back = _w(rng, {"panel": 1.0, "wrap": 0.6 + soft * 0.6})
        legs = _w(rng, {"tapered": 1.0, "turned": 0.3 + orn * (1 - era), "block": 0.6, "plinth": 0.4 + heavy * 0.5,
                        "sled": 0.5 if is_metal(frame) else 0.0, "splayed": 0.5})
        arms = _w(rng, {"panel": 1.0, "roll": 0.4 + orn, "rail": 0.5})
        uph = "full"
    else:  # slipper
        back = _w(rng, {"panel": 1.0, "wrap": 0.5 + soft * 0.4})
        legs = _w(rng, {"tapered": 1.0, "splayed": 0.8, "turned": 0.3 + orn * (1 - era), "plinth": 0.4, "block": 0.3})
        arms = "none"
        uph = "full"

    if arch == "stool":
        hb = rng.random()
        sh = (46.0 + rng.uniform(-1.5, 3)) if hb < 0.3 else (65.0 + rng.uniform(-2, 2.5)) if hb < 0.7 else (75.0 + rng.uniform(-2.5, 2))
    else:
        sh = _in(rng, rs[0], 0.5)
    roundness = biased(rng, 0.0, 1.0, 0.1 + 0.8 * soft, 0.22)
    cush = _in(rng, rs[5], 0.3 + 0.5 * soft)
    if uph == "seat_pad":
        cush = round(rng.uniform(2.5, 5.0), 4)
    if arch == "stool" and uph == "none" and rng.random() < 0.4:
        roundness = max(roundness, rng.uniform(0.6, 1.0))

    all_cols = list(st.neutrals) + list(st.accents)
    cover_col = pick(rng, all_cols, list(st.neutrals) if soft > 0.5 else all_cols, 0.65)
    bold_colour = st.bold and rng.random() < 0.3
    frame_col = pick(rng, all_cols, list(st.neutrals), 0.7)
    if bold_colour:
        if frame in ("lacquer", "aluminium_anodised") and rng.random() < 0.5:
            frame_col = st.bold
        else:
            cover_col = st.bold
    accent = pick(rng, all_cols, list(st.accents) or None, 0.7)

    p = {
        "archetype": arch,
        "seat_height": round(sh, 4),
        "seat_width": _in(rng, rs[1], 0.3 + 0.5 * heavy),
        "seat_depth": _in(rng, rs[2], 0.3 + 0.4 * heavy),
        "back_height": _in(rng, rs[3], 0.5, 0.28),
        "back_angle": _in(rng, rs[4], 0.5),
        "back_shape": back,
        "roundness": roundness,
        "leg_style": legs,
        "leg_count": 3 if (arch == "stool" and rng.random() < 0.35) else 4,
        "leg_thick": biased(rng, 1.6, 7.0, 0.12 + 0.45 * heavy + (0.15 if arch in ("armchair", "slipper") else 0)),
        "stretchers": rng.random() < (0.85 if (arch == "stool" and sh > 55) else 0.25 + 0.3 * orn),
        "arms": arms,
        "upholstery": uph,
        "cushion": cush,
        "softness": biased(rng, 0.0, 1.0, 0.2 + 0.7 * soft, 0.2),
        "piping": _w(rng, {"none": 1.4 - orn, "self": 0.4 + orn, "contrast": 0.15 + orn * 0.5}),
        "tufting": _w(rng, {"none": 2.2 - orn, "buttons": 0.2 + orn * (1 - era), "channels": 0.2 + 0.4 * era}),
        "cover": cover,
        "frame": frame,
        "wood": wood,
        "cover_color": cover_col,
        "frame_color": frame_col,
        "accent_color": accent,
    }
    if arch == "stool" and p["back_shape"] == "none":
        p["back_height"] = 0.0
    # wild card: some samples wander outside the archetype's comfort zone (the checker decides)
    if rng.random() < 0.25:
        k = rng.choice(["seat_height", "seat_width", "seat_depth", "back_height", "back_angle", "leg_thick", "cushion"])
        p[k] = PARAMS[[q.name for q in PARAMS].index(k)].random(rng)
    return repair(p)


def repair(p: dict) -> dict:
    p = dict(p)
    arch = p["archetype"]
    metal = is_metal(p["frame"])
    if arch == "stool":
        p["arms"] = "none"
        if p["back_shape"] not in ("none", "rail"):
            p["back_shape"] = "rail"
        if p["upholstery"] == "full":
            p["upholstery"] = "seat"
        if p["leg_style"] in ("sled", "plinth"):
            p["leg_style"] = "straight"
        if p["back_shape"] == "none":
            p["back_height"] = 0.0
        elif p["back_height"] < 8:
            p["back_height"] = 8.0
    else:
        p["leg_count"] = 4
        if p["back_shape"] == "none":
            p["back_shape"] = "panel" if arch in ("armchair", "slipper") else "rail"
    if arch in ("armchair", "slipper") or (arch == "lounge" and p["back_shape"] in ("panel", "wrap")):
        p["upholstery"] = "full"
        if p["back_shape"] not in ("panel", "wrap"):
            p["back_shape"] = "panel"
    if arch == "slipper":
        p["arms"] = "none"
    if arch == "armchair" and p["arms"] == "none" and p["back_shape"] != "wrap":
        p["arms"] = "panel"
    if arch == "dining" and p["arms"] in ("panel", "roll"):
        p["arms"] = "rail"
    if p["back_shape"] == "wrap":
        p["arms"] = "none"
    if p["upholstery"] == "full" and p["back_shape"] in ("spindle", "ladder") and arch == "dining":
        p["back_shape"] = "panel"
    if p["leg_style"] == "plinth" and arch in ("dining", "stool"):
        p["leg_style"] = "block"
    if p["leg_style"] == "sled" and not metal:
        p["leg_style"] = "tapered"
    if p["leg_style"] == "turned" and (metal or p["frame"] == "lacquer"):
        p["leg_style"] = "tapered"
    if metal:
        p["leg_thick"] = round(min(p["leg_thick"], 3.4), 4)
        if p["leg_style"] == "block":
            p["leg_style"] = "straight"
    if p["arms"] in ("panel", "roll") and p["upholstery"] != "full":
        p["arms"] = "rail"
    if p["arms"] == "roll" and arch not in ("armchair", "lounge"):
        p["arms"] = "panel"
    if p["upholstery"] == "none":
        p["piping"] = "none"
        p["tufting"] = "none"
    if p["tufting"] != "none" and (p["upholstery"] != "full" or p["back_shape"] not in ("panel", "wrap")):
        p["tufting"] = "none"
    if p["upholstery"] == "seat_pad":
        p["cushion"] = round(min(p["cushion"], 6.0), 4)
    if arch != "stool" and p["back_height"] < 10:
        p["back_height"] = 10.0
    return p


# --------------------------------------------------------------------------------------- readers

def upholstered_area(p: dict) -> float:
    """Rough share of the visible area that is upholstery (0..1)."""
    u = p["upholstery"]
    if u == "none":
        return 0.0
    if u == "seat_pad":
        return 0.15
    if u == "seat":
        return 0.3 if p["archetype"] in ("dining", "stool") else 0.45
    a = {"dining": 0.55, "lounge": 0.7, "armchair": 0.88, "slipper": 0.85, "stool": 0.3}[p["archetype"]]
    if p["leg_style"] == "plinth":
        a = min(0.95, a + 0.05)
    return a


def frame_colour(p: dict) -> str:
    return colour_of_material(p["frame"], p["frame_color"])


def seat_material(p: dict) -> str:
    """Material of the bare seat board / shell."""
    return p["wood"] if is_metal(p["frame"]) else p["frame"]


def colours(p: dict) -> list[str]:
    cover = colour_of_material(p["cover"], p["cover_color"])
    frame = frame_colour(p)
    seat = colour_of_material(seat_material(p), p["frame_color"])
    ua = upholstered_area(p)
    out: list[tuple[float, str]] = []
    if ua > 0:
        out.append((ua, cover))
    out.append(((1 - ua) * (0.55 if is_metal(p["frame"]) else 1.0), frame))
    if is_metal(p["frame"]) and p["upholstery"] in ("none", "seat_pad"):
        out.append(((1 - ua) * 0.45, seat))
    if p["piping"] == "contrast" or p["tufting"] == "buttons":
        out.append((0.03, p["accent_color"]))
    out.sort(key=lambda x: -x[0])
    return [c for _, c in out]


def materials(p: dict) -> list[str]:
    ua = upholstered_area(p)
    out: list[tuple[float, str]] = []
    if ua > 0:
        out.append((ua, p["cover"]))
    out.append(((1 - ua) * 0.6, p["frame"]))
    if is_metal(p["frame"]) and p["upholstery"] in ("none", "seat_pad"):
        out.append(((1 - ua) * 0.4, p["wood"]))
    out.sort(key=lambda x: -x[0])
    seen = []
    for _, m in out:
        if m not in seen:
            seen.append(m)
    return seen


def shape_features(p: dict) -> dict[str, float]:
    arch = p["archetype"]
    ua = upholstered_area(p)
    bulk = (p["seat_width"] * p["seat_depth"]) / (84 * 74)
    legw = (p["leg_thick"] - 1.6) / 5.4
    weight = 0.3 * bulk + 0.25 * legw + 0.3 * ua + (0.15 if p["leg_style"] in ("plinth", "block") else 0.0)
    if arch == "stool":
        weight *= 0.7
    soft = 0.3 * p["roundness"] + 0.35 * ua + 0.2 * ua * p["softness"] + (0.1 if p["back_shape"] == "wrap" else 0.0)
    if p["leg_style"] in ("block",) or (p["back_shape"] == "ladder"):
        soft -= 0.08
    orn = 0.1
    orn += {"spindle": 0.25, "ladder": 0.15, "rail": 0.05, "panel": 0.0, "wrap": 0.05, "none": 0.0}[p["back_shape"]]
    orn += 0.25 if p["leg_style"] == "turned" else 0.0
    orn += {"none": 0.0, "self": 0.1, "contrast": 0.18}[p["piping"]]
    orn += {"none": 0.0, "buttons": 0.3, "channels": 0.22}[p["tufting"]]
    orn += 0.08 if p["stretchers"] else 0.0
    era = {"turned": 0.1, "straight": 0.45, "tapered": 0.35, "splayed": 0.3, "block": 0.6, "sled": 0.75,
           "plinth": 0.65}[p["leg_style"]]
    era += -0.15 if p["tufting"] == "buttons" or p["arms"] == "roll" else 0.0
    era += 0.1 if p["tufting"] == "channels" else 0.0
    organic = 0.35 + (0.25 if p["leg_style"] in ("turned", "splayed") else 0.0) + (0.2 if p["back_shape"] == "spindle" else 0.0)
    organic += 0.1 * p["softness"] * ua - (0.2 if p["leg_style"] in ("sled", "plinth", "block") else 0.0)
    return {
        "weight": min(1, max(0, weight)),
        "softness": min(1, max(0, soft)),
        "ornament": min(1, max(0, orn)),
        "era": min(1, max(0, era)),
        "organic": min(1, max(0, organic)),
        "precious": 0.2 if p["cover"] in LEATHERS and ua > 0.4 else 0.05,
    }


def bold_moves(p: dict) -> list[str]:
    moves = []
    arch = p["archetype"]
    if arch == "dining" and p["back_height"] > 52:
        moves.append("tall back")
    if arch in ("slipper", "armchair") and p["back_height"] > 58:
        moves.append("wingback height")
    if p["leg_style"] == "sled":
        moves.append("sled base")
    if p["tufting"] == "channels":
        moves.append("channel tufting")
    if p["upholstery"] != "none" and p["cushion"] >= 15 and p["softness"] > 0.75:
        moves.append("overstuffed cushions")
    if p["back_shape"] == "wrap" and p["roundness"] > 0.8:
        moves.append("tub silhouette")
    if p["leg_style"] in ("splayed",) and arch == "stool" and p["leg_count"] == 3:
        moves.append("three-legged splay")
    if p["leg_thick"] > 5.5 and arch in ("dining", "stool"):
        moves.append("chunky legs")
    return moves


def rules(p: dict) -> list[tuple[str, float, bool, str]]:
    out = []
    arch = p["archetype"]
    sh, sw, sd = p["seat_height"], p["seat_width"], p["seat_depth"]
    bh, ba = p["back_height"], p["back_angle"]
    metal = is_metal(p["frame"])
    lt = p["leg_thick"]
    ua = upholstered_area(p)

    # ergonomics: seat heights by archetype
    if arch == "dining":
        if not 38 <= sh <= 50:
            out.append(("ergonomics", 0.0, True, f"dining seat at {sh:.0f} cm (38-50)"))
        elif not 42 <= sh <= 48:
            out.append(("ergonomics", 0.15, False, f"dining seat at {sh:.0f} cm is off the table"))
        if sd > 54 or sd < 36:
            out.append(("ergonomics", 0.0, True, f"dining seat {sd:.0f} cm deep"))
        if sw < 38 or sw > 62:
            out.append(("proportion", 0.0, True, f"dining seat {sw:.0f} cm wide"))
        if ba > 18:
            out.append(("ergonomics", 0.0, True, "too reclined to eat at a table"))
        if bh < 24:
            out.append(("ergonomics", 0.25, False, "back too low to lean on"))
        if p["cushion"] > 10 and p["upholstery"] != "none":
            out.append(("coherence", 0.25, False, "dining seat stuffed like a sofa"))
    elif arch == "stool":
        if sh < 42 or sh > 80:
            out.append(("ergonomics", 0.0, True, f"stool at {sh:.0f} cm"))
        elif 51 < sh < 60 or 69 < sh < 72:
            out.append(("ergonomics", 0.3, False, f"stool at {sh:.0f} cm fits neither counter nor bar"))
        if sh > 55 and not p["stretchers"]:
            out.append(("ergonomics", 0.0, True, "tall stool with nowhere to rest your feet"))
        if sw > 48 or sd > 46:
            out.append(("proportion", 0.0, True, "stool seat is a bench"))
        if sw < 30:
            out.append(("ergonomics", 0.2, False, "perch is too small"))
        if bh > 26:
            out.append(("proportion", 0.0, True, "stool back so tall it's a bar chair"))
    elif arch == "lounge":
        if not 33 <= sh <= 45:
            out.append(("ergonomics", 0.0, True, f"lounge seat at {sh:.0f} cm"))
        if sd < 52:
            out.append(("ergonomics", 0.25, False, "too shallow to lounge in"))
        if sw < 54:
            out.append(("proportion", 0.2, False, "narrow for a lounge chair"))
        if ba < 8:
            out.append(("ergonomics", 0.3, False, "upright back on a lounge chair"))
        if bh < 32:
            out.append(("ergonomics", 0.0, True, "lounge chair with no shoulder support"))
        if p["cushion"] < 7 and p["upholstery"] != "none":
            out.append(("comfort", 0.25, False, "thin cushion for a lounge chair"))
    elif arch == "armchair":
        if not 38 <= sh <= 49:
            out.append(("ergonomics", 0.0, True, f"armchair seat at {sh:.0f} cm"))
        if sw < 48:
            out.append(("proportion", 0.0, True, "armchair too narrow between the arms"))
        if sd < 46:
            out.append(("ergonomics", 0.25, False, "shallow armchair"))
        if ba > 24:
            out.append(("ergonomics", 0.2, False, "armchair reclines like a lounger"))
        if p["cushion"] < 7:
            out.append(("comfort", 0.25, False, "thin cushion for an armchair"))
    else:  # slipper
        if not 34 <= sh <= 46:
            out.append(("ergonomics", 0.0, True, f"slipper seat at {sh:.0f} cm"))
        if bh < 36:
            out.append(("proportion", 0.3, False, "slipper chair needs its tall back"))
        if sw > 72:
            out.append(("proportion", 0.25, False, "too wide for an armless chair"))

    # stability
    if p["leg_count"] == 3 and arch != "stool":
        out.append(("stability", 0.0, True, "three legs under a chair with a back tips over"))
    if sh > 60 and lt < 2.4 and not metal:
        out.append(("stability", 0.0, True, "spindly wooden legs on a tall stool"))
    if metal and lt < 1.8 and sh > 55:
        out.append(("stability", 0.2, False, "thin metal on a tall stool"))
    if arch in ("armchair", "slipper", "lounge") and ua > 0.6 and lt < 3.0 and p["leg_style"] not in ("sled", "plinth") and not metal:
        out.append(("proportion", 0.25, False, "heavy body on pins"))
    if arch == "stool" and p["leg_count"] == 3 and p["leg_style"] not in ("splayed",) and sh > 55:
        out.append(("stability", 0.2, False, "tall three-legged stool needs a splay"))

    # proportion
    if lt > 5.0 and arch in ("dining", "stool") and sw < 44 and not p["leg_style"] == "block":
        out.append(("proportion", 0.2, False, "legs too heavy for a small seat"))
    if lt > 6.2 and arch == "stool" and sw < 40:
        out.append(("proportion", 0.0, True, "legs fatter than the stool can carry"))
    if sd > sw * 1.25 and arch != "stool":
        out.append(("proportion", 0.2, False, "seat deeper than it is wide"))
    if arch in ("armchair", "slipper") and bh > 60 and sw < 56:
        out.append(("proportion", 0.2, False, "tall back on a narrow seat looks like a throne"))
    if arch == "lounge" and sh > 41 and ba > 20 and p["cushion"] > 14:
        out.append(("ergonomics", 0.15, False, "high seat for this much recline"))

    # coherence
    if p["leg_style"] == "turned" and p["tufting"] == "channels":
        out.append(("coherence", 0.25, False, "turned legs with channel tufting: two eras argue"))
    if p["leg_style"] == "sled" and p["tufting"] == "buttons":
        out.append(("coherence", 0.25, False, "button tufting on a tube sled"))
    if p["arms"] == "roll" and p["leg_style"] in ("sled", "splayed"):
        out.append(("coherence", 0.25, False, "rolled arms on a modern base"))
    if p["leg_style"] == "block" and p["back_shape"] == "spindle":
        out.append(("coherence", 0.2, False, "spindles want lighter legs than blocks"))
    if p["piping"] != "none" and p["cover"] in ("boucle",) and p["softness"] < 0.3:
        out.append(("coherence", 0.1, False, "piping on a tight bouclé"))
    if p["piping"] == "contrast" and p["tufting"] == "buttons":
        out.append(("ornament", 0.25, False, "contrast piping and buttons: too much"))
    if p["tufting"] != "none" and p["roundness"] < 0.2:
        out.append(("coherence", 0.15, False, "tufting on a sharp box"))
    if p["roundness"] > 0.8 and p["leg_style"] == "block" and lt > 5:
        out.append(("coherence", 0.15, False, "pillowy body on brick legs"))
    if p["leg_style"] == "splayed" and p["stretchers"] and arch != "stool" and p["back_shape"] in ("panel", "wrap"):
        out.append(("coherence", 0.1, False, "stretchers clutter a splayed base"))
    if p["cover"] in LEATHERS and p["frame"] == "lacquer":
        out.append(("materials", 0.0, True, "leather on lacquer"))

    # broken geometry
    if p["back_shape"] in ("spindle", "ladder") and bh < 26:
        out.append(("broken", 0.0, True, "spindles too short to read as a back"))
    if ba > 22 and bh < 30:
        out.append(("broken", 0.0, True, "stub of a back tipped right over"))
    if p["arms"] != "none" and sw < 44:
        out.append(("broken", 0.0, True, "arms closer than a person is wide"))
    if p["leg_style"] == "plinth" and sh < 38 and p["cushion"] > 16:
        out.append(("broken", 0.2, False, "plinth buried under the cushion"))
    return out


def describe(p: dict) -> str:
    arch = {"dining": "dining chair", "lounge": "lounge chair", "stool": "stool", "armchair": "armchair",
            "slipper": "slipper chair"}[p["archetype"]]
    words = []
    if p["archetype"] == "stool":
        sh = p["seat_height"]
        words.append("bar" if sh > 70 else "counter" if sh > 58 else "low")
    back = {"spindle": "spindle-back", "ladder": "ladder-back", "rail": "", "panel": "", "wrap": "tub",
            "none": ""}[p["back_shape"]]
    if back:
        words.append(back)
    if p["tufting"] == "channels":
        words.append("channel-tufted")
    elif p["tufting"] == "buttons":
        words.append("button-tufted")
    if p["leg_style"] == "sled":
        words.append("sled-base")
    elif p["leg_style"] == "turned":
        words.append("turned-leg")
    words.append(arch)
    return " ".join(words)


SPEC = TypeSpec(
    name="chair", label="Chair", params=PARAMS, sample=sample, colours=colours, materials=materials,
    shape_features=shape_features, bold_moves=bold_moves, rules=rules, repair=repair, describe=describe, scale=1.0,
)
