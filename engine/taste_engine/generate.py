"""Generate candidate designs, run the checker, write accepted/rejected JSON.

    python -m taste_engine.generate --type mug --n 200 --seed 1 --out art/designs/mug.json
"""
from __future__ import annotations

import argparse
import json
import random
from pathlib import Path

from . import types
from .breed import child_surface
from .features import features
from .naming import name_for
from .rules import check, novelty_filter
from .studios import STUDIOS


def make_design(spec, studio_id: str, seed: int, generation: int = 0, parents: list[str] | None = None,
                params: dict | None = None, surface: str | None = None) -> dict:
    rng = random.Random(seed)
    st = STUDIOS[studio_id]
    params = params if params is not None else spec.sample(rng, st)
    d = {
        "id": f"{spec.name}-{seed:06d}",
        "type": spec.name,
        "studio": studio_id,
        "seed": seed,
        "generation": generation,
        "parents": parents or [],
        "params": params,
        "surface": surface or child_surface(rng, *st.surfaces),
    }
    return annotate(spec, d)


def annotate(spec, d: dict) -> dict:
    v = check(spec, d)
    d["check"] = v.to_dict()
    d["features"] = features(spec, d["params"])
    d["name"] = name_for(d)
    return d


def generate(type_name: str, n: int, seed: int) -> dict:
    spec = types.get(type_name)
    rng = random.Random(seed)
    studios = list(STUDIOS)
    cands = []
    for i in range(n):
        sid = studios[i % len(studios)] if i < len(studios) * 2 else rng.choice(studios)
        cands.append(make_design(spec, sid, seed * 100000 + i))
    passed = [d for d in cands if d["check"]["ok"]]
    failed = [d for d in cands if not d["check"]["ok"]]
    kept, dupes = novelty_filter(spec, passed)
    for d in dupes:
        d["check"]["ok"] = False
        d["check"]["hard"].append("novelty: too close to another accepted design")
    return {"type": type_name, "candidates": n, "accepted": kept, "rejected": failed + dupes}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--type", required=True)
    ap.add_argument("--n", type=int, default=100)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    res = generate(a.type, a.n, a.seed)
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out).write_text(json.dumps(res, indent=1))
    print(f"{a.type}: {len(res['accepted'])}/{a.n} accepted, {len(res['rejected'])} rejected")


if __name__ == "__main__":
    main()
