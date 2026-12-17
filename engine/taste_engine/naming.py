"""Names for imaginary things. Deterministic from the design seed.

Names are two words, evocative and plain, like a gallery wall label: "Low Moon", "Field Cup".
"""
from __future__ import annotations

import random

_A = ["Low", "Still", "Late", "Small", "Quiet", "North", "Soft", "Long", "Dry", "Salt", "Warm", "Pale",
      "Night", "Field", "River", "Stone", "Linen", "Ember", "Hollow", "Even", "Slow", "Wide", "Second", "Lark",
      "Fable", "Harbour", "Orchard", "Dune", "Cellar", "Tidal", "August", "Winter", "Common", "Upper", "Paper"]
_N = {
    "mug": ["Cup", "Mug", "Beaker", "Pot", "Tumbler"],
    "lamp": ["Lamp", "Light", "Lantern", "Glow", "Beacon"],
    "chair": ["Chair", "Seat", "Stool", "Lounger", "Perch"],
    "sunglasses": ["Shade", "Frame", "Glass", "Visor", "Lens"],
    "ring": ["Ring", "Band", "Signet", "Loop", "Knot"],
    "watch": ["Watch", "Hour", "Dial", "Minute", "Tide"],
    "handbag": ["Bag", "Carry", "Pouch", "Satchel", "Tote"],
    "cap": ["Cap", "Brim", "Crown", "Field Cap", "Peak"],
    "sneaker": ["Runner", "Trainer", "Court", "Step", "Sole"],
}
_M = ["Moon", "Tide", "Harbour", "Fold", "Ridge", "Hours", "Weather", "Garden", "Quarry", "Room", "Shore"]


def name_for(d: dict) -> str:
    rng = random.Random(d["seed"] * 7 + 3)
    nouns = _N.get(d["type"], ["Object"])
    if rng.random() < 0.25:
        return f"{rng.choice(_A)} {rng.choice(_M)} {rng.choice(nouns)}"
    return f"{rng.choice(_A)} {rng.choice(nouns)}"
