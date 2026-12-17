"""Material catalogue shared by the engine (rules, features, labels) and Blender (shaders).

`tinted=True` materials take a colour from the design; others have their own colour.
Perceptual cues are 0..1 and feed the taste features.
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Material:
    id: str
    label: str            # wall-label wording
    family: str           # metal, ceramic, wood, polymer, leather, textile, glass, stone, paper
    tinted: bool          # takes the design's colour
    shine: float          # matte 0 .. gloss 1
    weight: float         # visual heaviness
    softness: float       # looks soft to touch
    warmth: float | None  # intrinsic warmth (None when tinted)
    era: float            # classic 0 .. futuristic 1
    organic: float        # machined 0 .. natural/handmade 1
    precious: float = 0.0
    base_color: str | None = None  # hex for untinted materials (sRGB)


M = Material
MATERIALS: dict[str, Material] = {m.id: m for m in [
    # metals
    M("brass_polished", "polished brass", "metal", False, 0.95, 0.75, 0.1, 0.8, 0.3, 0.1, 0.5, "#D9B26A"),
    M("brass_aged", "aged brass", "metal", False, 0.6, 0.75, 0.15, 0.8, 0.15, 0.35, 0.4, "#B08D4E"),
    M("gold_18k", "18k gold", "metal", False, 0.97, 0.8, 0.1, 0.85, 0.3, 0.1, 1.0, "#E6BE6E"),
    M("silver", "sterling silver", "metal", False, 0.95, 0.7, 0.1, 0.35, 0.4, 0.1, 0.8, "#D6D6D2"),
    M("steel_brushed", "brushed steel", "metal", False, 0.55, 0.7, 0.05, 0.4, 0.65, 0.0, 0.3, "#B9BBBC"),
    M("steel_polished", "polished steel", "metal", False, 0.95, 0.7, 0.05, 0.4, 0.7, 0.0, 0.35, "#C8CACC"),
    M("gunmetal", "gunmetal", "metal", False, 0.7, 0.8, 0.05, 0.4, 0.75, 0.0, 0.35, "#4A4C50"),
    M("bronze", "bronze", "metal", False, 0.55, 0.85, 0.15, 0.75, 0.1, 0.45, 0.45, "#8C5E3C"),
    M("copper", "copper", "metal", False, 0.75, 0.75, 0.1, 0.85, 0.25, 0.25, 0.4, "#B5714A"),
    M("aluminium_anodised", "anodised aluminium", "metal", True, 0.45, 0.35, 0.1, None, 0.8, 0.0, 0.2),
    M("rose_gold", "rose gold", "metal", False, 0.95, 0.75, 0.15, 0.8, 0.45, 0.1, 0.9, "#D9A08A"),
    M("blackened_steel", "blackened steel", "metal", False, 0.35, 0.9, 0.05, 0.45, 0.55, 0.2, 0.3, "#2C2B2A"),
    # ceramics
    M("glaze_gloss", "glazed stoneware", "ceramic", True, 0.85, 0.65, 0.45, None, 0.2, 0.6, 0.1),
    M("glaze_satin", "satin-glazed stoneware", "ceramic", True, 0.45, 0.65, 0.55, None, 0.25, 0.65, 0.1),
    M("glaze_speckle", "speckled stoneware", "ceramic", True, 0.55, 0.7, 0.55, None, 0.15, 0.8, 0.1),
    M("porcelain_matte", "matte porcelain", "ceramic", True, 0.2, 0.5, 0.6, None, 0.5, 0.4, 0.2),
    M("raw_clay", "raw terracotta", "ceramic", False, 0.05, 0.7, 0.5, 0.85, 0.05, 1.0, 0.0, "#B4643F"),
    # woods
    M("oak", "white oak", "wood", False, 0.2, 0.6, 0.45, 0.7, 0.2, 0.9, 0.2, "#B8956A"),
    M("walnut", "walnut", "wood", False, 0.3, 0.7, 0.45, 0.75, 0.25, 0.9, 0.35, "#5C3D2A"),
    M("ash", "ash", "wood", False, 0.15, 0.5, 0.5, 0.65, 0.3, 0.9, 0.2, "#D2BD9A"),
    M("ebonised", "ebonised oak", "wood", False, 0.3, 0.75, 0.35, 0.45, 0.4, 0.7, 0.35, "#211C19"),
    M("cherry", "cherry", "wood", False, 0.35, 0.65, 0.45, 0.85, 0.15, 0.9, 0.3, "#8A4A32"),
    # polymers
    M("acetate", "acetate", "polymer", True, 0.9, 0.4, 0.35, None, 0.45, 0.3, 0.3),
    M("tortoise", "tortoiseshell acetate", "polymer", False, 0.9, 0.45, 0.35, 0.8, 0.2, 0.55, 0.35, "#6B3A1E"),
    M("acetate_clear", "crystal acetate", "polymer", True, 0.95, 0.2, 0.3, None, 0.65, 0.2, 0.3),
    M("nylon_matte", "matte nylon", "polymer", True, 0.1, 0.25, 0.3, None, 0.85, 0.0, 0.05),
    M("rubber", "rubber", "polymer", True, 0.1, 0.4, 0.6, None, 0.7, 0.1, 0.0),
    M("lacquer", "lacquer", "polymer", True, 1.0, 0.55, 0.2, None, 0.5, 0.2, 0.3),
    M("enamel", "enamel", "polymer", True, 0.9, 0.6, 0.2, None, 0.35, 0.3, 0.35),
    # leathers
    M("calf_smooth", "smooth calf leather", "leather", True, 0.45, 0.55, 0.65, None, 0.3, 0.7, 0.55),
    M("leather_pebbled", "pebbled leather", "leather", True, 0.3, 0.6, 0.75, None, 0.25, 0.75, 0.45),
    M("suede", "suede", "leather", True, 0.02, 0.5, 0.95, None, 0.2, 0.8, 0.45),
    M("patent", "patent leather", "leather", True, 1.0, 0.55, 0.4, None, 0.6, 0.4, 0.5),
    # textiles
    M("canvas", "cotton canvas", "textile", True, 0.05, 0.35, 0.7, None, 0.2, 0.8, 0.05),
    M("wool_felt", "wool felt", "textile", True, 0.0, 0.45, 0.95, None, 0.25, 0.85, 0.1),
    M("boucle", "bouclé", "textile", True, 0.0, 0.55, 1.0, None, 0.4, 0.9, 0.3),
    M("linen", "linen", "textile", True, 0.05, 0.3, 0.8, None, 0.2, 0.9, 0.15),
    M("corduroy", "corduroy", "textile", True, 0.05, 0.5, 0.9, None, 0.1, 0.8, 0.1),
    M("nylon_tech", "technical nylon", "textile", True, 0.35, 0.25, 0.55, None, 0.9, 0.0, 0.05),
    M("mesh", "engineered mesh", "textile", True, 0.15, 0.2, 0.7, None, 0.85, 0.0, 0.05),
    # glass & stone
    M("glass_clear", "clear glass", "glass", False, 1.0, 0.4, 0.1, 0.5, 0.5, 0.2, 0.2, "#F4F6F5"),
    M("glass_smoked", "smoked glass", "glass", False, 1.0, 0.5, 0.1, 0.4, 0.6, 0.1, 0.25, "#4A4640"),
    M("glass_tinted", "tinted glass", "glass", True, 1.0, 0.4, 0.1, None, 0.6, 0.1, 0.2),
    M("glass_opal", "opal glass", "glass", False, 0.6, 0.4, 0.6, 0.55, 0.3, 0.2, 0.25, "#F0EDE6"),
    M("marble", "marble", "stone", False, 0.6, 0.95, 0.1, 0.5, 0.2, 0.7, 0.6, "#E2DDD5"),
    M("travertine", "travertine", "stone", False, 0.2, 0.95, 0.2, 0.7, 0.15, 0.9, 0.45, "#CBB79A"),
    M("concrete", "concrete", "stone", False, 0.1, 1.0, 0.05, 0.45, 0.6, 0.5, 0.05, "#9B9892"),
    M("onyx", "black onyx", "stone", False, 0.9, 0.9, 0.1, 0.45, 0.35, 0.5, 0.7, "#111111"),
    M("pearl", "pearl", "stone", False, 0.8, 0.3, 0.6, 0.55, 0.15, 0.9, 0.85, "#EDE6DA"),
    M("paper", "washi paper", "paper", False, 0.0, 0.1, 0.8, 0.6, 0.2, 0.9, 0.05, "#F0E9DA"),
]}

# Families that look good together. Symmetric. Same family always compatible.
_COMPAT = {
    "metal": {"wood", "leather", "glass", "stone", "ceramic", "textile", "polymer", "paper"},
    "wood": {"metal", "leather", "textile", "paper", "glass", "stone", "ceramic"},
    "leather": {"metal", "wood", "textile"},
    "textile": {"wood", "metal", "leather", "polymer"},
    "ceramic": {"wood", "metal", "stone"},
    "glass": {"metal", "wood", "stone", "polymer"},
    "stone": {"metal", "wood", "glass", "ceramic"},
    "polymer": {"metal", "glass", "textile", "polymer"},
    "paper": {"wood", "metal"},
}

# Specific pairs that clash even though their families are fine.
_CLASH = {
    frozenset({"gold_18k", "rubber"}), frozenset({"gold_18k", "nylon_matte"}),
    frozenset({"brass_polished", "steel_polished"}), frozenset({"gold_18k", "silver"}),
    frozenset({"rose_gold", "brass_polished"}), frozenset({"patent", "suede"}),
    frozenset({"concrete", "gold_18k"}), frozenset({"copper", "brass_polished"}),
    frozenset({"rose_gold", "gold_18k"}), frozenset({"bronze", "steel_polished"}),
}


def compatible(a: str, b: str) -> bool:
    if a == b:
        return True
    if frozenset({a, b}) in _CLASH:
        return False
    fa, fb = MATERIALS[a].family, MATERIALS[b].family
    if fa == fb:
        return _metal_ok(a, b) if fa == "metal" else True
    return fb in _COMPAT.get(fa, set())


def _metal_ok(a: str, b: str) -> bool:
    warm = {"brass_polished", "brass_aged", "gold_18k", "bronze", "copper", "rose_gold"}
    cool = {"silver", "steel_brushed", "steel_polished", "gunmetal", "aluminium_anodised", "blackened_steel"}
    # mixing a warm and a cool metal only works with a dark metal in the pair
    if (a in warm and b in cool) or (a in cool and b in warm):
        return "blackened_steel" in (a, b) or "gunmetal" in (a, b)
    return True
