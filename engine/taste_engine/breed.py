"""Breeding: mutate, cross and steer designs.

Designs are sets of values, so they can be bred like genomes. Crossover works on
param *groups* (shape, colour, material, hardware, finish, detail) so children inherit
coherent chunks instead of noise. Different product types can't share geometry, but
they can share style: palette, surface, studio and material family (`style_transfer`).
"""
from __future__ import annotations

import random

from .palette import COLORS, SURFACES, delta_e
from .spec import TypeSpec


def mutate(spec: TypeSpec, params: dict, rng: random.Random, strength: float = 0.15, rate: float = 0.3) -> dict:
    out = dict(params)
    for p in spec.params:
        if rng.random() > rate:
            continue
        v = out[p.name]
        if p.kind in ("float", "int"):
            u = p.to_unit(v) + rng.gauss(0, strength)
            u = min(1.0, max(0.0, u))
            out[p.name] = p.clamp(p.lo + u * (p.hi - p.lo))
        elif p.kind == "bool":
            if rng.random() < strength * 2:
                out[p.name] = not v
        elif p.kind == "color":
            # move to a nearby colour (small hue/lightness step), rarely a jump
            opts = p.all_options()
            if rng.random() < strength:
                out[p.name] = rng.choice(opts)
            else:
                near = sorted(opts, key=lambda c: delta_e(c, v))[1:6]
                out[p.name] = rng.choice(near) if near else v
        else:
            if rng.random() < strength * 1.5:
                out[p.name] = rng.choice(p.all_options())
    return spec.repair(out)


def crossover(spec: TypeSpec, a: dict, b: dict, rng: random.Random) -> dict:
    groups = sorted({p.group for p in spec.params})
    take_a = {g: rng.random() < 0.5 for g in groups}
    # make sure both parents contribute when possible
    if len(groups) > 1 and len(set(take_a.values())) == 1:
        take_a[rng.choice(groups)] = not take_a[groups[0]]
    out = {}
    for p in spec.params:
        src = a if take_a[p.group] else b
        if p.kind == "float" and rng.random() < 0.25:
            # blend occasionally inside a group for smoother children
            t = rng.random()
            out[p.name] = p.clamp(a[p.name] * t + b[p.name] * (1 - t))
        else:
            out[p.name] = src[p.name]
    return spec.repair(out)


def style_transfer(spec: TypeSpec, params: dict, style_colours: list[str], rng: random.Random) -> dict:
    """Recolour a design toward another design's palette (cross-type influence)."""
    out = dict(params)
    colour_params = [p for p in spec.params if p.kind == "color"]
    for i, p in enumerate(colour_params):
        if i < len(style_colours) and style_colours[i] in COLORS and rng.random() < 0.7:
            out[p.name] = style_colours[i]
    return spec.repair(out)


def child_surface(rng: random.Random, *surfaces: str) -> str:
    cands = [s for s in surfaces if s in SURFACES]
    if cands and rng.random() < 0.85:
        return rng.choice(cands)
    return rng.choice(list(SURFACES))
