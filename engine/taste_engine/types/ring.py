"""Ring: fine jewellery. Dimensions are in millimetres.

The Blender builder is art/blender/products/ring.py. A ring is a shank (band) swept around
the finger with a cross-section that can change along the way (taper, shoulders, a dome),
plus an optional head: a stone in a setting, a pearl on a cup, a signet face, accent stones.

Stones have no catalogue material: the builder makes its own faceted, refracting gem
shader from `stone_color`. Pale neutrals (paper, chalk, fog) are read as colourless.
"""
from __future__ import annotations

import random

from ..materials import MATERIALS
from ..palette import COLORS, delta_e
from ..spec import B, C, COL, F, I, MAT, Param, TypeSpec, biased, pick

ARCHETYPES = ["band", "signet", "solitaire", "cluster", "double", "bypass", "dome", "chain", "sculptural"]
PROFILES = ["flat", "court", "knife", "comfort", "square"]
SETTINGS = ["none", "bezel", "prong4", "prong6", "tension", "flush"]
CUTS = ["round", "oval", "emerald", "pear", "cabochon", "marquise"]
FINISHES = ["polished", "brushed", "hammered", "grooves", "milgrain"]
LAYOUTS = ["none", "halo", "shoulders", "scatter"]
FACES = ["round", "oval", "cushion", "octagon"]
METALS = ["gold_18k", "rose_gold", "silver", "steel_polished", "steel_brushed", "brass_polished",
          "brass_aged", "bronze", "copper", "gunmetal", "blackened_steel"]
WARM = {"gold_18k", "rose_gold", "brass_polished", "brass_aged", "bronze", "copper"}
BASE_METALS = {"brass_polished", "brass_aged", "bronze", "copper", "steel_polished", "steel_brushed",
               "gunmetal", "blackened_steel"}
# Palette colours that read as gemstones. Pale neutrals are colourless stones.
GEMS = ["paper", "chalk", "fog", "sea_glass", "mist_blue", "teal", "petrol", "forest", "kelly", "sage", "olive",
        "cobalt", "klein", "denim", "navy", "lacquer_red", "tomato", "oxblood", "brick", "plum", "aubergine",
        "lilac_grey", "honey", "ochre", "mustard", "lemon", "cognac", "peach", "blush", "rose_dust", "soot"]
COLOURLESS = {"paper", "chalk", "fog"}
PEARL_HEX = "#EDE6DA"

# which settings each archetype may carry
ALLOWED_SETTINGS = {
    "band": ["none", "flush"], "signet": ["none", "flush"], "double": ["none", "flush"], "dome": ["none", "flush"],
    "solitaire": ["bezel", "prong4", "prong6", "tension"], "cluster": ["bezel", "prong4", "prong6"],
    "bypass": ["none", "bezel", "prong4", "prong6"], "chain": ["none"], "sculptural": ["none", "bezel", "flush"],
}
ALLOWED_LAYOUTS = {
    "band": ["none", "shoulders", "scatter"], "signet": ["none", "shoulders"], "double": ["none", "scatter"],
    "dome": ["none", "scatter"], "solitaire": ["none", "shoulders"], "cluster": ["halo"],
    "bypass": ["none"], "chain": ["none"], "sculptural": ["none", "scatter"],
}
ENAMEL_OK = {"band", "dome", "double", "signet"}

PARAMS = [
    C("archetype", ARCHETYPES, doc="what kind of ring"),
    F("band_width", 1.6, 10.0, doc="mm, shank width at the bottom of the finger"),
    F("band_thick", 1.2, 3.0, doc="mm, metal thickness of the shank"),
    C("profile", PROFILES, doc="cross-section of the shank"),
    F("taper", -0.5, 1.0, doc="head width relative to shank: -0.5 narrows to the head, 1.0 doubles"),
    F("organic", 0.0, 1.0, doc="0 machined .. 1 molten, irregular"),
    C("face", FACES, doc="signet face outline"),
    F("inner_d", 16.5, 19.5, group="detail", doc="mm inner diameter (ring size)"),
    C("setting", SETTINGS, group="hardware", doc="how the stone is held"),
    F("head_height", 0.0, 1.0, group="hardware", doc="how high the stone sits above the shank"),
    C("cut", CUTS, group="stone"),
    F("stone_size", 2.5, 11.0, group="stone", doc="mm across the girdle (width)"),
    Param("stone_color", "color", options=GEMS, group="stone", doc="gem colour; pale neutrals are colourless"),
    B("pearl", group="stone", doc="a pearl on a cup instead of a cut stone"),
    C("accent_layout", LAYOUTS, group="detail", doc="small stones: halo round the centre, on the shoulders, or scattered"),
    I("accents", 0, 16, group="detail", doc="number of small accent stones"),
    C("finish", FINISHES, group="finish"),
    MAT("metal", METALS),
    B("two_tone", group="material", doc="second metal on the head, a second band or an inlay"),
    MAT("metal2", METALS),
    B("enamel", group="color", doc="vitreous enamel inlay (channel or signet face)"),
    COL("enamel_color"),
]

ARCH_WORD = {"band": "band", "signet": "signet", "solitaire": "solitaire", "cluster": "cluster ring",
             "double": "stacked double band", "bypass": "open bypass ring", "dome": "dome ring",
             "chain": "chain ring", "sculptural": "sculpted ring"}


def has_stone(p: dict) -> bool:
    return p["setting"] != "none" and not p["pearl"]


def head_width(p: dict) -> float:
    return p["band_width"] * (1.0 + p["taper"])


def _metal_hex(mid: str) -> str:
    return MATERIALS[mid].base_color or "#C0C0C0"


def _studio_gem(rng: random.Random, st) -> str:
    """A gem colour from the studio's own palette, or the gem nearest to one of its colours."""
    pal = list(st.accents) + list(st.neutrals)
    if st.bold and rng.random() < 0.3 and st.bold in GEMS:
        return st.bold
    if rng.random() < 0.3:
        return rng.choice(sorted(COLOURLESS))
    src = rng.choice(pal)
    if src in GEMS:
        return src
    return min(GEMS, key=lambda g: delta_e(g, src) + (25 if g in COLOURLESS else 0))


def _studio_metal(rng: random.Random, st) -> str:
    own = [m for m in st.metals if m in METALS]
    if own and rng.random() < 0.55:
        return rng.choice(own)
    warm = sum(1 for m in st.metals if m in WARM) >= max(1, len(st.metals)) / 2
    if warm:
        return pick(rng, ["gold_18k", "rose_gold"], ["gold_18k"], 0.7)
    return pick(rng, ["silver", "blackened_steel", "steel_polished"], ["silver"], 0.7)


def sample(rng: random.Random, st) -> dict:
    t = st.traits
    soft, heavy, orn = t.get("softness", 0.5), t.get("weight", 0.5), t.get("ornament", 0.3)
    era, org = t.get("era", 0.5), t.get("organic", 0.5)
    w = {
        "band": 1.0 + 0.6 * (1 - orn), "signet": 0.6 + 1.2 * heavy * (1 - era), "solitaire": 1.2 + 0.8 * orn,
        "cluster": 0.4 + 1.4 * orn, "double": 0.7, "bypass": 0.4 + 0.9 * soft * (1 - heavy) + 0.4 * era,
        "dome": 0.4 + 1.2 * heavy * soft, "chain": 0.3 + 0.8 * era, "sculptural": 0.2 + 1.6 * org,
    }
    arch = rng.choices(list(w), weights=list(w.values()))[0]
    if soft > 0.6:
        prof_pref = ["court", "comfort"]
    elif era > 0.6 or soft < 0.3:
        prof_pref = ["square", "knife", "flat"]
    else:
        prof_pref = ["flat", "court", "comfort"]
    metal = _studio_metal(rng, st)
    setting = rng.choice(ALLOWED_SETTINGS[arch])
    if arch in ("band", "dome", "double", "signet") and rng.random() < 0.5:
        setting = "none"
    cut_pref = ["cabochon", "oval", "pear"] if soft > 0.6 else (["emerald", "marquise"] if soft < 0.3 else ["round", "oval"])
    finish_w = {"polished": 1.4, "brushed": 0.4 + 0.8 * era * (1 - orn), "hammered": 0.2 + 1.4 * org,
                "grooves": 0.3 + 0.6 * era, "milgrain": 0.2 + 1.2 * orn * (1 - era)}
    two_tone = rng.random() < 0.15
    p = {
        "archetype": arch,
        "band_width": biased(rng, 1.6, 10.0, {"solitaire": 0.08, "cluster": 0.1, "bypass": 0.15, "chain": 0.35,
                                              "double": 0.15}.get(arch, 0.25 + 0.45 * heavy), 0.14),
        "band_thick": biased(rng, 1.2, 3.0, 0.25 + 0.5 * heavy, 0.2),
        "profile": pick(rng, PROFILES, prof_pref, 0.75),
        "taper": biased(rng, -0.5, 1.0, {"signet": 0.75, "dome": 0.7, "solitaire": 0.25, "cluster": 0.3,
                                         "sculptural": 0.5}.get(arch, 0.38), 0.15),
        "organic": biased(rng, 0.0, 1.0, (0.3 + 0.6 * org) if arch == "sculptural" else 0.15 * org, 0.15),
        "face": pick(rng, FACES, ["oval", "round", "cushion"] if soft > 0.5 else ["octagon", "cushion"], 0.7),
        "inner_d": biased(rng, 16.5, 19.5, 0.5, 0.25),
        "setting": setting,
        "head_height": biased(rng, 0.0, 1.0, 0.25 + 0.4 * orn, 0.25),
        "cut": pick(rng, CUTS, cut_pref, 0.6),
        "stone_size": biased(rng, 2.5, 11.0, {"solitaire": 0.45, "cluster": 0.4, "bypass": 0.4}.get(arch, 0.2), 0.2),
        "stone_color": _studio_gem(rng, st),
        "pearl": arch in ("solitaire", "bypass", "sculptural", "cluster") and rng.random() < 0.1 + 0.35 * soft * org,
        "accent_layout": pick(rng, ALLOWED_LAYOUTS[arch], [x for x in ALLOWED_LAYOUTS[arch] if x != "none"],
                              0.15 + 0.6 * orn),
        "accents": rng.randint(4, 14),
        "finish": rng.choices(list(finish_w), weights=list(finish_w.values()))[0],
        "metal": metal,
        "two_tone": two_tone,
        "metal2": pick(rng, METALS, list(st.metals) + ["blackened_steel", "gold_18k", "silver"], 0.8),
        "enamel": arch in ENAMEL_OK and rng.random() < 0.15 + 0.4 * t.get("vivid", 0.2),
        "enamel_color": pick(rng, list(COLORS), ([st.bold] if st.bold and rng.random() < 0.4 else [])
                             + list(st.accents) + list(st.neutrals), 0.9),
    }
    return repair(p)


def _clamp(p: dict, name: str, v: float) -> None:
    for q in PARAMS:
        if q.name == name:
            p[name] = q.clamp(v)
            return


def repair(p: dict) -> dict:
    p = dict(p)
    a = p["archetype"]
    if p["setting"] not in ALLOWED_SETTINGS[a]:
        p["setting"] = ("bezel" if p["cut"] == "cabochon" or p["pearl"] else "prong4") \
            if "bezel" in ALLOWED_SETTINGS[a] or "prong4" in ALLOWED_SETTINGS[a] else (
            "flush" if "flush" in ALLOWED_SETTINGS[a] and p["setting"] != "none" else "none")
        if p["setting"] not in ALLOWED_SETTINGS[a]:
            p["setting"] = ALLOWED_SETTINGS[a][0]
    if p["pearl"] and p["setting"] not in ("bezel", "prong4", "prong6"):
        p["pearl"] = False
    if p["accent_layout"] not in ALLOWED_LAYOUTS[a]:
        p["accent_layout"] = ALLOWED_LAYOUTS[a][0]
    if p["accent_layout"] == "none":
        p["accents"] = 0
    elif p["accent_layout"] == "halo":
        p["accents"] = int(min(16, max(8, p["accents"])))
    else:
        p["accents"] = int(min(16, max(3, p["accents"])))
    if a == "signet":
        _clamp(p, "taper", max(p["taper"], 0.5))
    elif a == "dome":
        _clamp(p, "taper", max(p["taper"], 0.3))
    elif a in ("solitaire", "cluster", "bypass"):
        _clamp(p, "taper", min(p["taper"], 0.3))
    elif a == "chain":
        _clamp(p, "taper", 0.0)
    if a == "sculptural":
        _clamp(p, "organic", max(p["organic"], 0.35))
    else:
        _clamp(p, "organic", min(p["organic"], 0.3))
    if a == "cluster":
        _clamp(p, "stone_size", min(p["stone_size"], 8.0))
    if p["setting"] == "flush":
        _clamp(p, "stone_size", max(2.5, min(p["stone_size"], 0.8 * head_width(p), 4.5)))
        if p["cut"] in ("pear", "marquise"):
            p["cut"] = "round"
    if a == "chain" and p["finish"] in ("grooves", "milgrain"):
        p["finish"] = "polished"
    if not p["two_tone"]:
        p["metal2"] = p["metal"]
    elif p["metal2"] == p["metal"]:
        p["two_tone"] = False
    if a not in ENAMEL_OK:
        p["enamel"] = False
    return p


def colours(p: dict) -> list[str]:
    out = [_metal_hex(p["metal"])]
    if p["two_tone"]:
        out.append(_metal_hex(p["metal2"]))
    if p["pearl"]:
        out.append(PEARL_HEX)
    elif has_stone(p):
        out.append("fog" if p["stone_color"] in COLOURLESS else p["stone_color"])
    if p["enamel"]:
        out.append(p["enamel_color"])
    return out


def materials(p: dict) -> list[str]:
    out = [p["metal"]]
    if p["two_tone"]:
        out.append(p["metal2"])
    if p["enamel"]:
        out.append("enamel")
    if p["pearl"]:
        out.append("pearl")
    elif has_stone(p) and p["cut"] == "cabochon" and p["stone_color"] == "soot":
        out.append("onyx")
    return out


def shape_features(p: dict) -> dict[str, float]:
    a = p["archetype"]
    mass = (p["band_width"] - 1.6) / 8.4 * 0.5 + (p["band_thick"] - 1.2) / 1.8 * 0.3
    mass += {"dome": 0.3, "signet": 0.25, "chain": 0.05, "solitaire": -0.1, "bypass": -0.1, "double": 0.1}.get(a, 0.0)
    soft = {"court": 0.7, "comfort": 0.75, "flat": 0.4, "knife": 0.1, "square": 0.15}[p["profile"]]
    soft += 0.15 if a in ("dome", "sculptural") else 0.0
    soft += 0.15 if p["pearl"] or (has_stone(p) and p["cut"] == "cabochon") else 0.0
    soft -= 0.1 if has_stone(p) and p["cut"] in ("emerald", "marquise") else 0.0
    orn = 0.1 + 0.03 * p["accents"] + (0.2 if p["finish"] in ("milgrain", "grooves") else 0.0)
    orn += 0.15 if p["enamel"] else 0.0
    orn += {"cluster": 0.2, "chain": 0.15, "sculptural": 0.1}.get(a, 0.0)
    era = {"signet": 0.15, "cluster": 0.2, "solitaire": 0.35, "band": 0.45, "double": 0.5, "dome": 0.45,
           "bypass": 0.55, "chain": 0.55, "sculptural": 0.5}[a]
    era += {"tension": 0.35, "flush": 0.15, "prong6": -0.1}.get(p["setting"], 0.0)
    era += {"knife": 0.15, "square": 0.2, "court": -0.1}.get(p["profile"], 0.0)
    era += -0.2 if p["finish"] == "milgrain" else (0.1 if p["finish"] == "brushed" else 0.0)
    organic = 0.1 + 0.8 * p["organic"] + (0.25 if p["finish"] == "hammered" else 0.0) + (0.2 if p["pearl"] else 0.0)
    precious = 0.2 + (0.4 * min(1.0, p["stone_size"] / 8.0) if has_stone(p) or p["pearl"] else 0.0)
    precious += 0.02 * p["accents"]
    clamp = lambda v: min(1.0, max(0.0, v))  # noqa: E731
    return {"weight": clamp(mass), "softness": clamp(soft), "ornament": clamp(orn), "era": clamp(era),
            "organic": clamp(organic), "precious": clamp(precious)}


def bold_moves(p: dict) -> list[str]:
    a = p["archetype"]
    moves = []
    if (has_stone(p) or p["pearl"]) and p["stone_size"] >= 8.5:
        moves.append("statement stone")
    if p["setting"] == "tension":
        moves.append("tension set")
    if a == "bypass":
        moves.append("open bypass")
    if a == "sculptural" and p["organic"] > 0.6:
        moves.append("molten form")
    if a == "chain" and p["band_thick"] > 2.4:
        moves.append("heavy chain")
    if a == "dome" and head_width(p) > 11:
        moves.append("cocktail dome")
    if a in ("band", "double") and p["band_width"] >= 8.0:
        moves.append("wide cuff band")
    if p["two_tone"]:
        moves.append("two metals")
    return moves


def rules(p: dict) -> list[tuple[str, float, bool, str]]:
    a, out = p["archetype"], []
    hw = head_width(p)
    stone = has_stone(p) or p["pearl"]
    # wearability
    if p["band_thick"] > 2.6 and p["band_width"] > 8.0:
        out.append(("wearability", 0.3, False, "a slab of metal, too heavy to wear all day"))
    if stone and p["setting"] in ("prong4", "prong6") and p["stone_size"] > 8.5 and p["head_height"] > 0.65:
        out.append(("wearability", 0.0, True, "a big stone on tall prongs snags on everything"))
    if stone and p["band_width"] < 2.2 and p["stone_size"] > 9.0:
        out.append(("wearability", 0.0, True, "wire-thin shank under a big stone: it will spin and bend"))
    if hw > 15.0:
        out.append(("wearability", 0.0, True, "head wider than a finger joint"))
    if a == "chain" and p["band_thick"] < 1.5:
        out.append(("wearability", 0.2, False, "links too fine to survive a week"))
    # proportion
    if a in ("solitaire", "cluster") and stone and p["stone_size"] < 1.25 * p["band_width"]:
        out.append(("proportion", 0.3, False, "the stone is lost on a heavy shank"))
    if a in ("solitaire", "cluster") and p["band_width"] > 4.5:
        out.append(("proportion", 0.2, False, "a solitaire wants a fine shank"))
    if a == "signet" and hw < 8.0:
        out.append(("proportion", 0.0, True, "signet face too small to read"))
    if a == "signet" and p["band_width"] > 6.5:
        out.append(("proportion", 0.2, False, "signet shank as wide as its face: no shoulders"))
    if a == "double" and p["band_width"] > 5.0:
        out.append(("proportion", 0.25, False, "stacked bands too wide to sit together"))
    if a == "dome" and p["band_thick"] < 1.6:
        out.append(("proportion", 0.2, False, "a dome needs body; this one is a shell"))
    if a == "bypass" and stone and p["stone_size"] > 8.0:
        out.append(("proportion", 0.0, True, "open ends can't carry stones this big"))
    if a == "band" and p["band_width"] < 2.6 and not stone and not p["enamel"] and p["finish"] == "polished":
        out.append(("interest", 0.25, False, "a plain wire"))
    # coherence
    if p["profile"] == "knife" and p["finish"] == "hammered":
        out.append(("coherence", 0.25, False, "hammering blunts a knife edge"))
    if p["profile"] == "knife" and p["band_width"] > 6.0 and a not in ("signet", "dome"):
        out.append(("coherence", 0.2, False, "a knife edge on a wide band reads blunt"))
    if p["finish"] == "grooves" and p["band_width"] < 3.5:
        out.append(("coherence", 0.0, True, "no room for engraved grooves on a narrow band"))
    if p["finish"] == "milgrain" and (p["setting"] == "tension" or p["profile"] in ("knife", "square")):
        out.append(("coherence", 0.25, False, "vintage beading on a hard-edged modern ring"))
    if p["finish"] == "hammered" and p["accent_layout"] == "halo":
        out.append(("coherence", 0.2, False, "a rough hammered shank under a fine halo"))
    if p["enamel"] and a != "signet" and p["band_width"] < 4.0:
        out.append(("coherence", 0.0, True, "enamel channel too narrow to read"))
    if p["enamel"] and p["finish"] in ("grooves", "hammered"):
        out.append(("coherence", 0.2, False, "enamel and a textured finish compete"))
    if has_stone(p) and p["cut"] == "cabochon" and p["setting"] == "tension":
        out.append(("geometry", 0.0, True, "tension can't grip a cabochon"))
    if has_stone(p) and p["cut"] == "cabochon" and p["setting"] == "prong6":
        out.append(("coherence", 0.2, False, "a cabochon wants a bezel"))
    if p["pearl"] and p["profile"] in ("knife", "square"):
        out.append(("coherence", 0.2, False, "a soft pearl on a hard-edged shank"))
    if p["accent_layout"] == "scatter" and p["finish"] == "grooves":
        out.append(("coherence", 0.25, False, "scattered stones fight engraved grooves"))
    if a == "sculptural" and p["profile"] in ("square", "knife") and p["organic"] > 0.6:
        out.append(("coherence", 0.2, False, "a molten form with machined edges"))
    # metals
    if has_stone(p) and p["metal"] in BASE_METALS and p["stone_size"] > 7.0 and p["stone_color"] in COLOURLESS \
            and p["metal"] not in ("blackened_steel", "gunmetal"):
        out.append(("metal", 0.3, False, "a big clear stone in base metal reads as costume"))
    if p["accent_layout"] == "halo" and p["metal"] in ("steel_brushed", "bronze", "copper", "brass_aged"):
        out.append(("metal", 0.2, False, "a fine halo in a workaday metal"))
    if p["finish"] == "brushed" and p["metal"] in ("bronze", "brass_aged", "blackened_steel", "steel_brushed"):
        pass  # already matte: fine
    if p["two_tone"] and a in ("chain", "bypass"):
        out.append(("metal", 0.2, False, "two metals on a ring this small fragment it"))
    # broken geometry
    if p["setting"] == "tension" and (p["band_thick"] < 2.0 or p["band_width"] < 3.0):
        out.append(("geometry", 0.0, True, "a tension setting needs a thick, stiff shank"))
    if p["setting"] == "tension" and p["stone_size"] > 8.5:
        out.append(("geometry", 0.0, True, "tension can't hold a stone this big"))
    if p["setting"] == "tension" and p["cut"] in ("pear", "marquise"):
        out.append(("geometry", 0.15, False, "pointed stones sit awkwardly in tension"))
    if a == "cluster" and p["stone_size"] < 4.5:
        out.append(("proportion", 0.25, False, "a cluster needs a centre stone to gather around"))
    return out


def describe(p: dict) -> str:
    a = p["archetype"]
    word = ARCH_WORD[a]
    if p["pearl"]:
        return f"{word} with a pearl"
    if has_stone(p):
        colour = "colourless" if p["stone_color"] in COLOURLESS else p["stone_color"].replace("_", " ")
        set_word = {"bezel": "bezel-set", "prong4": "four-claw", "prong6": "six-claw", "tension": "tension-set",
                    "flush": "flush-set"}[p["setting"]]
        return f"{word}, {set_word} {colour} {p['cut']} stone"
    extra = {"hammered": "hammered", "grooves": "engraved", "milgrain": "milgrain", "brushed": "brushed"}.get(p["finish"])
    return f"{extra} {word}" if extra else word


SPEC = TypeSpec(
    name="ring", label="Ring", params=PARAMS, sample=sample, colours=colours, materials=materials,
    shape_features=shape_features, bold_moves=bold_moves, rules=rules, repair=repair, describe=describe, scale=0.0,
)
