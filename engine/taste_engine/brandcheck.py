"""Too close to a real brand? A checker plus a review queue.

Each signature describes, in genome terms, a design language that belongs to a well-known
product. A design that matches enough of a signature's traits is flagged for human review
(never auto-published). The references name the products so a reviewer knows what to compare
against; they are not used anywhere in the app.

Limits (also in docs/BRAND_CHECK.md): this only knows the signatures written here, works on
parameters not pixels, can't see logos (the engine never makes logos), and a "pass" is not a
legal clearance. Anything bound for manufacture needs a real design-rights search.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Callable


@dataclass(frozen=True)
class Signature:
    id: str
    type: str
    reference: str  # what a reviewer should compare against
    traits: tuple[tuple[str, Callable[[dict], bool]], ...]
    need: int  # how many traits must match to flag


def _eq(k, *vals):
    return (f"{k} in {vals}", lambda p: p.get(k) in vals)


def _gt(k, v):
    return (f"{k} > {v}", lambda p: p.get(k, 0) > v)


def _lt(k, v):
    return (f"{k} < {v}", lambda p: p.get(k, 0) < v)


SIGNATURES: list[Signature] = [
    Signature("aviator_classic", "sunglasses", "Ray-Ban Aviator (teardrop, double bar, gold wire, green/grey lens)",
              (_eq("lens_shape", "aviator"), _eq("bridge", "double_bar"), _eq("frame_material", "gold_18k", "brass_aged"),
               _eq("lens_color", "olive", "forest", "graphite", "moss"), _lt("rim", 1.6)), 4),
    Signature("trapezoid_acetate", "sunglasses", "Ray-Ban Wayfarer (black acetate trapezoid with upswept brow, studs)",
              (_eq("lens_shape", "square", "rectangle"), _eq("frame_material", "acetate"), _eq("frame_color", "soot", "ink", "graphite"),
               _gt("upsweep", 0.55), _eq("hinge", "studs", "rivets"), _gt("rim", 4.0)), 5),
    Signature("octagon_screws", "watch", "Audemars Piguet Royal Oak (octagonal bezel, integrated steel bracelet)",
              (_eq("case_shape", "octagon"), _eq("strap", "bracelet"), _eq("case_metal", "steel_brushed", "steel_polished"),
               _eq("dial_finish", "grained"), _eq("hands", "baton")), 4),
    Signature("dive_classic", "watch", "Rolex Submariner (black rotating bezel, black dial, steel bracelet, date)",
              (_eq("bezel", "rotating"), _eq("dial_color", "soot", "ink", "graphite"), _eq("strap", "bracelet"),
               _eq("case_metal", "steel_polished", "steel_brushed"), ("date", lambda p: bool(p.get("date"))), _eq("indices", "dots")), 5),
    Signature("tank_rect", "watch", "Cartier Tank (rectangular case, roman numerals, blued sword hands, leather)",
              (_eq("case_shape", "square"), _eq("indices", "roman"), _eq("hand_tone", "blued"), _eq("hands", "sword"),
               _eq("strap", "leather")), 4),
    Signature("triple_rolling", "ring", "Cartier Trinity (interlocked bands in three golds)",
              (_eq("archetype", "double", "chain"), ("two_tone", lambda p: bool(p.get("two_tone"))),
               _eq("metal", "gold_18k", "rose_gold"), _eq("profile", "court", "comfort"), _eq("setting", "none")), 5),
    Signature("six_prong_solitaire", "ring", "Tiffany Setting (six-prong round solitaire on a thin plain band)",
              (_eq("archetype", "solitaire"), _eq("setting", "prong6"), _eq("cut", "round"), _lt("band_width", 2.6),
               _eq("stone_color", "paper", "chalk", "fog"), _eq("finish", "polished")), 6),
    Signature("mushroom_glass", "lamp", "Artemide Nesso / Panthella family (mushroom dome shade over a trumpet or flared stem)",
              (_eq("shade", "dome"), _gt("shade_diameter", 34), _eq("base", "cone", "dome"), _eq("shade_mat", "glass_opal", "porcelain_matte"),
               _lt("height", 45)), 4),
    Signature("tolomeo_arm", "lamp", "Anglepoise / Tolomeo (sprung metal arm, small metal cone shade)",
              (_eq("shade", "cone"), _eq("shade_mat", "steel_brushed", "brass_polished", "brass_aged"), _eq("stem", "twin"),
               _lt("shade_diameter", 22)), 4),
    Signature("cantilever_tube", "chair", "Marcel Breuer Cesca (cantilevered chrome tube, cane seat and back)",
              (_eq("leg_style", "sled"), _eq("frame", "steel_polished", "steel_brushed"), _eq("archetype", "dining"),
               _eq("cover", "canvas", "linen"), _eq("back_shape", "panel")), 5),
    Signature("lounge_shell", "chair", "Eames Lounge Chair (moulded wood shells, black leather cushions, low swivel base)",
              (_eq("archetype", "lounge"), _eq("cover", "calf_smooth", "leather_pebbled"), _eq("cover_color", "soot", "ink", "graphite", "chocolate"),
               _eq("wood", "walnut", "cherry"), _eq("tufting", "buttons"), _eq("leg_style", "plinth")), 5),
    Signature("wishbone", "chair", "Hans Wegner CH24 Wishbone (wood frame, curved top rail, woven seat)",
              (_eq("archetype", "dining"), _eq("back_shape", "rail"), _eq("frame", "oak", "ash", "walnut"), _eq("leg_style", "tapered"),
               _eq("upholstery", "none", "seat")), 5),
]


def check(design: dict) -> list[dict]:
    """Return matching signatures with the traits that matched. Empty list = nothing known resembles it."""
    p = design["params"]
    hits = []
    for s in SIGNATURES:
        if s.type != design["type"]:
            continue
        matched = [name for name, fn in s.traits if fn(p)]
        if len(matched) >= s.need:
            hits.append({"signature": s.id, "reference": s.reference, "matched": matched, "of": len(s.traits)})
    return hits


def review_queue(designs: list[dict]) -> list[dict]:
    """Designs that must be looked at by a person before they can be published or made."""
    out = []
    for d in designs:
        h = check(d)
        if h:
            out.append({"id": d["id"], "type": d["type"], "name": d.get("name"), "hits": h, "status": "needs_review"})
    return out


if __name__ == "__main__":
    import json
    import sys
    from pathlib import Path

    ds = []
    for f in sys.argv[1:] or sorted(Path("art/designs").glob("*.json")):
        data = json.loads(Path(f).read_text())
        ds += data.get("accepted", []) if isinstance(data, dict) else data
    q = review_queue({d["id"]: d for d in ds}.values())
    Path("art/brand_review.json").write_text(json.dumps(q, indent=1))
    print(f"{len(q)} of {len(ds)} designs need brand review -> art/brand_review.json")
