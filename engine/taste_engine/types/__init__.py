"""Product type registry. Each module defines SPEC: TypeSpec."""
from __future__ import annotations

import importlib

from ..spec import TypeSpec

TYPE_NAMES = ["mug", "lamp", "chair", "sunglasses", "ring", "watch", "handbag", "cap", "sneaker"]

_cache: dict[str, TypeSpec] = {}


def get(name: str) -> TypeSpec:
    if name not in _cache:
        mod = importlib.import_module(f"{__name__}.{name}")
        _cache[name] = mod.SPEC
    return _cache[name]


def available() -> list[str]:
    out = []
    for n in TYPE_NAMES:
        try:
            get(n)
            out.append(n)
        except ModuleNotFoundError:
            pass
    return out
