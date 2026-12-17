"""Mug: the reference product type. Builders for other types follow this pattern.

Dimensions are in centimetres. The Blender builder is art/blender/products/mug.py.
"""
from __future__ import annotations

import random

from ..features import colour_of_material
from ..spec import B, C, COL, F, I, MAT, TypeSpec, biased, pick

GLAZES = ["glaze_gloss", "glaze_satin", "glaze_speckle", "porcelain_matte", "enamel", "raw_clay"]
CLAYS = ["oat", "terracotta", "chocolate", "bone", "graphite", "clay"]

PARAMS = [
    C("profile", ["cylinder", "tapered", "belly", "flared", "tulip", "faceted"], doc="body silhouette"),
    F("height", 7.0, 12.5, doc="cm"),
    F("diameter", 6.5, 10.5, doc="cm at the widest point"),
    F("taper", -0.25, 0.25, doc="top radius relative to bottom; + wider at top"),
    F("belly", 0.0, 1.0, doc="outward bulge of the wall"),
    F("wall", 0.3, 0.75, doc="wall thickness cm"),
    C("rim", ["plain", "rolled", "thin"], group="detail"),
    C("foot", ["none", "ring", "bevel"], group="detail"),
    C("handle", ["loop", "ear", "d", "angular", "ring"], group="hardware"),
    F("handle_size", 0.45, 1.0, group="hardware", doc="relative to body height"),
    F("handle_thick", 0.55, 1.5, group="hardware", doc="cm"),
    I("facets", 0, 14, doc="0 = round, else number of flat faces"),
    F("ribs", 0.0, 1.0, group="finish", doc="throwing lines strength"),
    MAT("glaze", GLAZES, group="material"),
    COL("glaze_color"),
    B("dip", group="finish", doc="glaze stops short, showing raw clay foot"),
    F("dip_height", 0.12, 0.5, group="finish", doc="fraction of height left unglazed"),
    C("clay", CLAYS, group="color"),
    COL("inner_color"),
]


def sample(rng: random.Random, st) -> dict:
    t = st.traits
    soft, heavy, orn = t.get("softness", 0.5), t.get("weight", 0.5), t.get("ornament", 0.3)
    profile = pick(rng, PARAMS[0].options,
                   ["belly", "tulip", "cylinder"] if soft > 0.6 else ["cylinder", "tapered", "faceted", "flared"])
    glaze = pick(rng, GLAZES, [m for m in st.materials if m in GLAZES] or ["glaze_gloss", "glaze_satin"], 0.85)
    main = pick(rng, list(st.neutrals) + list(st.accents), list(st.neutrals), 0.65)
    # one bold choice: a studio's bold colour, or an exaggerated form
    bold_colour = st.bold and rng.random() < 0.35
    p = {
        "profile": profile,
        "height": biased(rng, 7.0, 12.5, 0.35 + 0.3 * (1 - heavy)),
        "diameter": biased(rng, 6.5, 10.5, 0.35 + 0.4 * heavy),
        "taper": biased(rng, -0.25, 0.25, 0.5, 0.3),
        "belly": biased(rng, 0.0, 1.0, 0.15 + 0.6 * soft if profile in ("belly", "tulip") else 0.1),
        "wall": biased(rng, 0.3, 0.75, 0.2 + 0.6 * heavy),
        "rim": pick(rng, ["plain", "rolled", "thin"], ["rolled"] if soft > 0.6 else ["thin", "plain"], 0.6),
        "foot": pick(rng, ["none", "ring", "bevel"]),
        "handle": pick(rng, ["loop", "ear", "d", "angular", "ring"],
                       ["loop", "ear", "ring"] if soft > 0.5 else ["angular", "d"], 0.75),
        "handle_size": biased(rng, 0.45, 1.0, 0.55),
        "handle_thick": biased(rng, 0.55, 1.5, 0.3 + 0.5 * heavy),
        "facets": 0 if profile != "faceted" else rng.choice([6, 8, 10, 12]),
        "ribs": biased(rng, 0.0, 1.0, 0.15 + 0.6 * t.get("organic", 0.5), 0.25),
        "glaze": glaze,
        "glaze_color": st.bold if bold_colour else main,
        "dip": rng.random() < 0.25 + 0.45 * t.get("organic", 0.5),
        "dip_height": biased(rng, 0.12, 0.5, 0.35),
        "clay": pick(rng, CLAYS, ["oat", "terracotta", "chocolate"] if t.get("organic", 0) > 0.5 else ["bone", "graphite"]),
        "inner_color": pick(rng, list(st.neutrals) + list(st.accents), list(st.accents) or None, 0.5),
    }
    return repair(p)


def repair(p: dict) -> dict:
    p = dict(p)
    if p["profile"] == "faceted" and p["facets"] == 0:
        p["facets"] = 8
    if p["profile"] != "faceted":
        p["facets"] = 0
    if p["glaze"] == "raw_clay":
        p["dip"] = False
    return p


def colours(p: dict) -> list[str]:
    outer = colour_of_material(p["glaze"], p["glaze_color"])
    out = [outer]
    if p["dip"]:
        out.append(p["clay"])
    out.append(p["inner_color"] if p["glaze"] != "raw_clay" else outer)
    return out


def materials(p: dict) -> list[str]:
    return [p["glaze"]] + (["raw_clay"] if p["dip"] else [])


def shape_features(p: dict) -> dict[str, float]:
    squat = (p["diameter"] / p["height"] - 0.55) / 0.9
    soft = {"belly": 0.85, "tulip": 0.8, "cylinder": 0.5, "flared": 0.45, "tapered": 0.4, "faceted": 0.15}[p["profile"]]
    soft += 0.1 if p["rim"] == "rolled" else 0
    soft += 0.1 if p["handle"] in ("loop", "ear", "ring") else -0.1
    return {
        "weight": min(1, max(0, 0.35 * squat + 0.45 * (p["wall"] - 0.3) / 0.45 + 0.2 * (p["handle_thick"] - 0.55) / 0.95)),
        "softness": min(1, max(0, soft)),
        "ornament": min(1, 0.15 + 0.4 * p["ribs"] + (0.2 if p["dip"] else 0) + (0.15 if p["facets"] else 0)),
        "era": 0.3 if p["handle"] in ("loop", "ear") else 0.55,
        "organic": min(1, 0.3 + 0.5 * p["ribs"] + (0.2 if p["dip"] else 0)),
        "precious": 0.0,
    }


def bold_moves(p: dict) -> list[str]:
    moves = []
    if p["handle"] == "ring" or (p["handle"] == "angular" and p["handle_size"] > 0.85):
        moves.append("statement handle")
    if p["profile"] == "faceted" and p["facets"] <= 6:
        moves.append("hard facets")
    if p["height"] / p["diameter"] > 1.6 or p["diameter"] / p["height"] > 1.25:
        moves.append("extreme proportion")
    return moves


def rules(p: dict) -> list[tuple[str, float, bool, str]]:
    out = []
    ratio = p["height"] / p["diameter"]
    if ratio < 0.7:
        out.append(("proportion", 0.0, True, "too squat to be a mug"))
    if ratio > 1.75:
        out.append(("proportion", 0.0, True, "too tall and narrow to drink from"))
    if p["handle_thick"] > 1.25 and p["handle_size"] < 0.55:
        out.append(("handle", 0.0, True, "handle too thick for its size: fingers won't fit"))
    if p["wall"] > 0.65 and p["diameter"] < 7.2:
        out.append(("ergonomics", 0.2, False, "heavy wall on a narrow body"))
    if p["handle"] == "angular" and p["profile"] in ("belly", "tulip"):
        out.append(("coherence", 0.25, False, "angular handle fights a soft body"))
    if p["facets"] and p["ribs"] > 0.5:
        out.append(("coherence", 0.2, False, "facets and throwing lines compete"))
    if p["rim"] == "thin" and p["wall"] > 0.6:
        out.append(("coherence", 0.15, False, "thin rim on a heavy wall"))
    if p["inner_color"] == p["glaze_color"] and p["dip"] is False and p["ribs"] < 0.2 and p["profile"] == "cylinder":
        out.append(("interest", 0.2, False, "plain cylinder, one colour"))
    return out


def describe(p: dict) -> str:
    return {"cylinder": "straight", "tapered": "tapered", "belly": "round-bellied", "flared": "flared",
            "tulip": "tulip", "faceted": "faceted"}[p["profile"]]


SPEC = TypeSpec(
    name="mug", label="Mug", params=PARAMS, sample=sample, colours=colours, materials=materials,
    shape_features=shape_features, bold_moves=bold_moves, rules=rules, repair=repair, describe=describe, scale=0.3,
)
