"""Render designs with Blender (bpy as a Python module).

    .blender/bin/python art/blender/render.py --designs designs.json --out art/out \
        [--ids a,b] [--width 1080] [--samples 64] [--turn 0] [--threads 2] [--skip-existing] [--glb]

`designs.json` is a list of designs or {"accepted": [...]} from taste_engine.generate.
Per design it writes out/<id>/still.png (16-bit master), web sizes are made by art/pipeline.
"""
from __future__ import annotations

import argparse
import importlib
import json
import sys
import time
import traceback
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [str(HERE), str(ROOT / "engine")]

import bpy  # noqa: E402

import geo  # noqa: E402
import stage  # noqa: E402


def load_designs(path: str) -> list[dict]:
    data = json.loads(Path(path).read_text())
    if isinstance(data, dict):
        data = data.get("accepted") or data.get("designs") or []
    return data


def builder(type_name: str):
    mod = importlib.import_module(f"products.{type_name}")
    return mod


def build_scene(design: dict, look: dict, key_az_offset: float = 0.0, warm_offset: float = 0.0):
    stage.reset_scene()
    mod = builder(design["type"])
    objs = mod.build(design)
    cam_cfg = dict(getattr(mod, "CAMERA", {}))
    stats = stage.stage(design, objs, cam_cfg, look, key_az_offset, warm_offset)
    return objs, stats


def render_design(design: dict, out: Path, width: int, samples: int, turn: int, threads: int, glb: bool) -> dict:
    look = stage.load_look()
    h = round(width * look["frame"]["h"] / look["frame"]["w"])
    d = out / design["id"]
    d.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    objs, stats = build_scene(design, look)
    stage.render_settings(look, width, h, samples, threads)
    tris = sum(len(o.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh().loop_triangles) if o.type == "MESH" else 0 for o in objs)
    rt = stage.render_to(d / "still.png")
    meta = {"id": design["id"], "type": design["type"], "width": width, "height": h, "samples": samples,
            "render_s": round(rt, 1), "frame": stats, "tris": tris}
    if glb:
        bpy.ops.object.select_all(action="DESELECT")
        for o in objs:
            o.select_set(True)
        bpy.ops.export_scene.gltf(filepath=str(d / "model.glb"), use_selection=True, export_apply=True)
    if turn:
        tc = look["turn"]
        frames = []
        for i in range(turn):
            t = i / max(1, turn - 1)
            ease = 0.5 - 0.5 * __import__("math").cos(t * 3.14159265)
            objs, _ = build_scene(design, look, key_az_offset=tc["key_shift"] * ease, warm_offset=tc["warm_shift"] * ease)
            root = stage.turn_root(objs)
            stage.set_turn(root, tc["degrees"] * ease)
            stage.render_settings(look, width, h, samples, threads)
            stage.render_to(d / f"turn_{i:02d}.png")
            frames.append(f"turn_{i:02d}.png")
        meta["turn"] = frames
    meta["total_s"] = round(time.time() - t0, 1)
    (d / "meta.json").write_text(json.dumps(meta, indent=1))
    return meta


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--designs", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--ids", default="")
    ap.add_argument("--width", type=int, default=1080)
    ap.add_argument("--samples", type=int, default=64)
    ap.add_argument("--turn", type=int, default=0)
    ap.add_argument("--threads", type=int, default=0)
    ap.add_argument("--skip-existing", action="store_true")
    ap.add_argument("--glb", action="store_true")
    ap.add_argument("--limit", type=int, default=0)
    a = ap.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else None)
    designs = load_designs(a.designs)
    if a.ids:
        want = set(a.ids.split(","))
        designs = [d for d in designs if d["id"] in want]
    if a.limit:
        designs = designs[: a.limit]
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    for i, d in enumerate(designs):
        if a.skip_existing and (out / d["id"] / "meta.json").exists():
            continue
        try:
            m = render_design(d, out, a.width, a.samples, a.turn, a.threads, a.glb)
            print(f"[{i + 1}/{len(designs)}] {d['id']} {m['render_s']}s tris={m['tris']}", flush=True)
        except Exception:
            print(f"[{i + 1}/{len(designs)}] {d['id']} FAILED", flush=True)
            traceback.print_exc()
            (out / d["id"]).mkdir(parents=True, exist_ok=True)
            (out / d["id"] / "error.txt").write_text(traceback.format_exc())


if __name__ == "__main__":
    main()
