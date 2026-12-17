"""Genome format.

A product type is a `TypeSpec`: a list of params (the controls) plus hooks that let the
type sample sensibly from a studio, describe its perceptual features, and add its own
rules. A design is a JSON-able dict:

    {"id": "mug-0001", "type": "mug", "studio": "halde", "seed": 1, "generation": 0,
     "parents": [], "params": {...}, "surface": "s_bone"}
"""
from __future__ import annotations

import math
import random
from dataclasses import dataclass, field
from typing import Any, Callable

from .palette import COLORS


@dataclass
class Param:
    name: str
    kind: str                      # float | int | choice | color | material | bool
    lo: float = 0.0
    hi: float = 1.0
    options: list[Any] = field(default_factory=list)
    group: str = "shape"           # shape | color | material | hardware | finish | detail
    doc: str = ""

    # --- normalised view used by breeding and the taste model -------------
    def to_unit(self, v: Any) -> float:
        if self.kind in ("float", "int"):
            return 0.0 if self.hi == self.lo else (float(v) - self.lo) / (self.hi - self.lo)
        if self.kind == "bool":
            return 1.0 if v else 0.0
        opts = self.all_options()
        return opts.index(v) / max(1, len(opts) - 1) if v in opts else 0.5

    def all_options(self) -> list[Any]:
        if self.kind == "color" and not self.options:
            return list(COLORS)
        return list(self.options)

    def clamp(self, v: Any) -> Any:
        if self.kind == "float":
            return round(min(self.hi, max(self.lo, float(v))), 4)
        if self.kind == "int":
            return int(min(self.hi, max(self.lo, round(v))))
        return v

    def random(self, rng: random.Random) -> Any:
        if self.kind == "float":
            return round(rng.uniform(self.lo, self.hi), 4)
        if self.kind == "int":
            return rng.randint(int(self.lo), int(self.hi))
        if self.kind == "bool":
            return rng.random() < 0.5
        return rng.choice(self.all_options())


def F(name: str, lo: float, hi: float, group: str = "shape", doc: str = "") -> Param:
    return Param(name, "float", lo, hi, group=group, doc=doc)


def I(name: str, lo: int, hi: int, group: str = "shape", doc: str = "") -> Param:
    return Param(name, "int", lo, hi, group=group, doc=doc)


def C(name: str, options: list[Any], group: str = "shape", doc: str = "") -> Param:
    return Param(name, "choice", options=options, group=group, doc=doc)


def COL(name: str, group: str = "color", doc: str = "") -> Param:
    return Param(name, "color", group=group, doc=doc)


def MAT(name: str, options: list[str], group: str = "material", doc: str = "") -> Param:
    return Param(name, "material", options=options, group=group, doc=doc)


def B(name: str, group: str = "detail", doc: str = "") -> Param:
    return Param(name, "bool", group=group, doc=doc)


@dataclass
class TypeSpec:
    name: str                 # "mug"
    label: str                # "Mug" (singular, for labels)
    params: list[Param]
    # sample(rng, studio) -> params dict biased by the studio's point of view
    sample: Callable[[random.Random, Any], dict]
    # colours(params) -> colour names in order of visual area (largest first)
    colours: Callable[[dict], list[str]]
    # materials(params) -> material ids in order of visual area
    materials: Callable[[dict], list[str]]
    # shape_features(params) -> partial perceptual axes from geometry (0..1)
    shape_features: Callable[[dict], dict[str, float]]
    # bold_moves(params) -> names of bold choices (colour boldness is added generically)
    bold_moves: Callable[[dict], list[str]] = lambda p: []
    # rules(params) -> list of (rule, severity 0..1 penalty, hard_fail, note)
    rules: Callable[[dict], list[tuple[str, float, bool, str]]] = lambda p: []
    # repair(params) -> params after breeding (enforce internal constraints)
    repair: Callable[[dict], dict] = lambda p: p
    # names/feature words for wall labels
    describe: Callable[[dict], str] = lambda p: ""
    scale: float = 0.5        # visual scale cue for the taste model: tiny ring 0 .. chair 1

    def param(self, name: str) -> Param:
        for p in self.params:
            if p.name == name:
                return p
        raise KeyError(name)

    def validate(self, params: dict) -> list[str]:
        errs = []
        for p in self.params:
            if p.name not in params:
                errs.append(f"missing {p.name}")
                continue
            v = params[p.name]
            if p.kind in ("float", "int") and not (p.lo - 1e-9 <= v <= p.hi + 1e-9):
                errs.append(f"{p.name}={v} outside [{p.lo},{p.hi}]")
            if p.kind in ("choice", "material", "color") and v not in p.all_options():
                errs.append(f"{p.name}={v!r} not an option")
        return errs

    def unit_vector(self, params: dict) -> list[float]:
        return [p.to_unit(params[p.name]) for p in self.params]


def biased(rng: random.Random, lo: float, hi: float, target: float, spread: float = 0.18) -> float:
    """Sample in [lo, hi] around a 0..1 target with gaussian spread (in unit space)."""
    u = min(1.0, max(0.0, rng.gauss(target, spread)))
    return round(lo + (hi - lo) * u, 4)


def pick(rng: random.Random, options: list[Any], prefer: list[Any] | None = None, p_prefer: float = 0.8) -> Any:
    pref = [o for o in (prefer or []) if o in options]
    if pref and rng.random() < p_prefer:
        return rng.choice(pref)
    return rng.choice(options)


def unit_distance(spec: TypeSpec, a: dict, b: dict) -> float:
    va, vb = spec.unit_vector(a), spec.unit_vector(b)
    return math.sqrt(sum((x - y) ** 2 for x, y in zip(va, vb)) / max(1, len(va)))
