"""Taste rules and the checker: a design director in code.

`check(spec, design)` returns a verdict with a score (0..1), hard failures and notes.
Designs are rejected when any hard rule fails or the score is below ACCEPT.
The batch-level `novelty_filter` rejects near-duplicates.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from .features import features
from .materials import MATERIALS, compatible
from .palette import SURFACES, chroma, delta_e, distinct_colors, is_bold, lightness, warmth
from .spec import TypeSpec, unit_distance

ACCEPT = 0.62


@dataclass
class Verdict:
    ok: bool
    score: float
    hard: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    bold: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {"ok": self.ok, "score": round(self.score, 3), "hard": self.hard, "notes": self.notes, "bold": self.bold}


def bold_moves(spec: TypeSpec, params: dict) -> list[str]:
    moves = list(spec.bold_moves(params))
    for c in spec.colours(params):
        if is_bold(c):
            moves.append(f"colour:{c}")
    return moves


def check(spec: TypeSpec, design: dict) -> Verdict:
    p = design["params"]
    hard: list[str] = []
    notes: list[str] = []
    score = 1.0

    errs = spec.validate(p)
    if errs:
        return Verdict(False, 0.0, ["invalid: " + "; ".join(errs)])

    cols = spec.colours(p)
    mats = spec.materials(p)

    # 1. Limited palette: at most 3 distinct colours.
    n = len(distinct_colors(cols))
    if n > 4:
        hard.append(f"palette: {n} distinct colours (max 3)")
    elif n == 4:
        score -= 0.3
        notes.append("palette: 4 colours, one too many")

    # 2. One bold choice per item.
    bold = bold_moves(spec, p)
    if len(bold) >= 2:
        hard.append(f"bold: {len(bold)} bold choices ({', '.join(bold)}); one is the rule")
    elif len(bold) == 0:
        score -= 0.22
        notes.append("bold: no bold choice, risks being boring")

    # 3. Materials that belong together.
    uniq = list(dict.fromkeys(mats))
    for i, a in enumerate(uniq):
        for b in uniq[i + 1 :]:
            if not compatible(a, b):
                hard.append(f"materials: {MATERIALS[a].label} with {MATERIALS[b].label}")
    if len(uniq) > 3:
        score -= 0.15 * (len(uniq) - 3)
        notes.append(f"materials: {len(uniq)} materials is busy")

    # 4. Object against its surface.
    surf = design.get("surface")
    if surf not in SURFACES:
        hard.append(f"surface: unknown {surf!r}")
    elif cols:
        main = cols[0]
        de = delta_e(main, surf)
        if de < 10:
            hard.append(f"surface: object disappears into surface (dE {de:.0f})")
        elif de < 20:
            score -= 0.2
            notes.append(f"surface: weak separation (dE {de:.0f})")
        if is_bold(main) and chroma(SURFACES[surf]) > 0.35:
            score -= 0.2
            notes.append("surface: bold object on a saturated surface")
        # temperature: a warm object on a warm surface of similar lightness reads muddy
        if abs(lightness(main) - lightness(surf)) < 0.08 and abs(warmth(main) - warmth(surf)) < 0.1:
            score -= 0.15
            notes.append("surface: same lightness and temperature, muddy")

    # 5. Type-specific rules (proportion, broken geometry, ergonomics).
    for name, penalty, is_hard, note in spec.rules(p):
        if is_hard:
            hard.append(f"{name}: {note}")
        else:
            score -= penalty
            notes.append(f"{name}: {note}")

    # 6. Boring: every shape param near the middle.
    shape = [q for q in spec.params if q.kind == "float" and q.group == "shape"]
    if shape:
        mid = sum(1 for q in shape if abs(q.to_unit(p[q.name]) - 0.5) < 0.16) / len(shape)
        if mid > 0.7:
            score -= 0.25
            notes.append("proportion: everything is average")

    # 7. Some point of view: features shouldn't all be middling.
    f = features(spec, p)
    extremes = sum(1 for v in f.values() if v < 0.25 or v > 0.75)
    if extremes < 2:
        score -= 0.15
        notes.append("character: no strong traits")

    ok = not hard and score >= ACCEPT
    return Verdict(ok, max(0.0, score), hard, notes, bold)


def novelty_filter(spec: TypeSpec, designs: list[dict], min_dist: float = 0.12) -> tuple[list[dict], list[dict]]:
    """Keep designs at least `min_dist` apart in normalised param space (higher score first)."""
    kept: list[dict] = []
    dropped: list[dict] = []
    for d in sorted(designs, key=lambda d: -d.get("check", {}).get("score", 0)):
        if all(d["type"] != k["type"] or unit_distance(spec, d["params"], k["params"]) >= min_dist for k in kept):
            kept.append(d)
        else:
            dropped.append(d)
    return kept, dropped
