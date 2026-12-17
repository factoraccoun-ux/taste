"""Twelve imaginary studios, each with a point of view.

They are fictional and labelled as such in the app. Traits are 0..1 targets that product
types use when sampling (softness, weight, ornament, era, organic, vivid).
"""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class Studio:
    id: str
    name: str
    pov: str                       # one sentence point of view, shown on the item page
    neutrals: tuple[str, ...]      # main colours
    accents: tuple[str, ...]       # secondary colours
    bold: str | None               # the one bold colour this studio may use
    metals: tuple[str, ...]
    materials: tuple[str, ...]     # preferred non-metal materials
    surfaces: tuple[str, ...]
    traits: dict = field(default_factory=dict)


S = Studio
STUDIOS: dict[str, Studio] = {s.id: s for s in [
    S("halde", "Halde", "Heavy things that look soft. Rounded mass, pale wood, chalky glazes.",
      ("chalk", "oat", "bone", "putty"), ("sage", "clay", "stone"), None,
      ("steel_brushed", "brass_aged"), ("glaze_satin", "ash", "oak", "boucle", "wool_felt", "porcelain_matte"),
      ("s_sage", "s_clay", "s_slate", "s_moss"),
      {"softness": 0.85, "weight": 0.75, "ornament": 0.15, "era": 0.35, "organic": 0.6, "vivid": 0.1}),
    S("ferro_nero", "Ferro Nero", "Milan, 1972, after midnight. Black lacquer, brass edges, sharp geometry.",
      ("soot", "graphite", "ink"), ("oxblood", "honey"), "lacquer_red",
      ("brass_polished", "gold_18k"), ("lacquer", "walnut", "calf_smooth", "glass_smoked", "onyx", "marble"),
      ("s_oxblood", "s_bone", "s_ochre", "s_sand"),
      {"softness": 0.2, "weight": 0.6, "ornament": 0.45, "era": 0.3, "organic": 0.15, "vivid": 0.3}),
    S("kiln_moss", "Kiln & Moss", "Thrown by hand, glazed by weather. Speckle, pooling, earth.",
      ("terracotta", "moss", "oat", "chocolate"), ("sage", "rust", "ochre"), None,
      ("bronze", "copper"), ("glaze_speckle", "glaze_gloss", "raw_clay", "oak", "linen"),
      ("s_bone", "s_chalk", "s_tobacco", "s_moss"),
      {"softness": 0.65, "weight": 0.7, "ornament": 0.35, "era": 0.15, "organic": 0.95, "vivid": 0.15}),
    S("ondine", "Ondine", "Things the sea left behind. Fluid curves, pearl, sea glass, cold silver.",
      ("sea_glass", "mist_blue", "paper", "fog"), ("petrol", "lilac_grey"), None,
      ("silver", "steel_polished"), ("pearl", "glass_opal", "porcelain_matte", "acetate_clear", "glaze_gloss"),
      ("s_petrol", "s_ink_blue", "s_mist", "s_slate"),
      {"softness": 0.8, "weight": 0.3, "ornament": 0.4, "era": 0.45, "organic": 0.8, "vivid": 0.15}),
    S("brut_office", "Brut Office", "Concrete thinking. Chunky blocks, honest steel, nothing decorative.",
      ("ash_grey", "stone", "graphite", "fog"), ("slate",), "signal_orange",
      ("steel_brushed", "blackened_steel", "aluminium_anodised"), ("concrete", "nylon_matte", "canvas", "oak", "rubber"),
      ("s_chalk", "s_bone", "s_graphite", "s_sand"),
      {"softness": 0.1, "weight": 0.95, "ornament": 0.05, "era": 0.55, "organic": 0.05, "vivid": 0.2}),
    S("sunday_pop", "Sunday Pop", "1966 on a good day. Fat rounded shapes, one loud colour, lots of cream.",
      ("paper", "butter", "chalk"), ("tan", "denim"), "tomato",
      ("steel_polished", "brass_polished"), ("enamel", "lacquer", "glaze_gloss", "corduroy", "canvas", "acetate"),
      ("s_ink_blue", "s_moss", "s_chalk", "s_terracotta"),
      {"softness": 0.9, "weight": 0.6, "ornament": 0.2, "era": 0.25, "organic": 0.3, "vivid": 0.85}),
    S("nocturne", "Nocturne", "Black on black, and the light finds the edges. Quiet luxury.",
      ("soot", "graphite", "ink"), ("slate", "aubergine"), None,
      ("gunmetal", "blackened_steel", "steel_polished"), ("calf_smooth", "suede", "glass_smoked", "onyx", "ebonised", "patent"),
      ("s_graphite", "s_slate", "s_plum_brown", "s_mist"),
      {"softness": 0.45, "weight": 0.7, "ornament": 0.2, "era": 0.7, "organic": 0.2, "vivid": 0.05}),
    S("paper_moon", "Paper Moon", "Thin lines, pale ash, light through paper. Almost nothing, exactly.",
      ("paper", "chalk", "oat"), ("ash_grey", "sage", "ink"), None,
      ("steel_brushed", "brass_aged"), ("ash", "paper", "porcelain_matte", "linen", "glass_opal"),
      ("s_slate", "s_graphite", "s_ink_blue", "s_sand"),
      {"softness": 0.4, "weight": 0.15, "ornament": 0.1, "era": 0.4, "organic": 0.55, "vivid": 0.05}),
    S("oxblood_co", "Oxblood & Co.", "Saddlery heritage. Thick leather, hand stitching, brass that ages.",
      ("oxblood", "cognac", "tan", "chocolate"), ("bone", "navy"), None,
      ("brass_aged", "brass_polished", "bronze"), ("calf_smooth", "leather_pebbled", "suede", "walnut", "cherry", "canvas"),
      ("s_bone", "s_sand", "s_chalk", "s_ink_blue"),
      {"softness": 0.5, "weight": 0.7, "ornament": 0.55, "era": 0.1, "organic": 0.6, "vivid": 0.15}),
    S("lido", "Lido", "A Riviera summer in 1958. Tortoiseshell, cream, sea blue, a little gold.",
      ("paper", "honey", "bone"), ("denim", "teal", "peach"), "cobalt",
      ("gold_18k", "brass_polished"), ("tortoise", "acetate", "enamel", "linen", "glaze_gloss", "canvas"),
      ("s_terracotta", "s_petrol", "s_ochre", "s_ink_blue"),
      {"softness": 0.6, "weight": 0.45, "ornament": 0.45, "era": 0.2, "organic": 0.4, "vivid": 0.5}),
    S("signal_works", "Signal Works", "Instruments, not ornaments. Knurled metal, tough nylon, one orange part.",
      ("graphite", "ash_grey", "olive", "slate"), ("fog", "stone"), "signal_orange",
      ("aluminium_anodised", "steel_brushed", "gunmetal"), ("nylon_matte", "nylon_tech", "rubber", "mesh", "canvas"),
      ("s_chalk", "s_sage", "s_mist", "s_sand"),
      {"softness": 0.25, "weight": 0.5, "ornament": 0.5, "era": 0.85, "organic": 0.05, "vivid": 0.4}),
    S("verdigris", "Verdigris", "Metal left in the rain for a century. Patina, bronze, grown forms.",
      ("forest", "olive", "chocolate"), ("sea_glass", "rust", "sage"), None,
      ("bronze", "copper", "brass_aged"), ("travertine", "walnut", "suede", "glaze_speckle", "raw_clay"),
      ("s_chalk", "s_bone", "s_sand", "s_petrol"),
      {"softness": 0.55, "weight": 0.75, "ornament": 0.6, "era": 0.05, "organic": 0.9, "vivid": 0.15}),
]}


def studio(sid: str) -> Studio:
    return STUDIOS[sid]
