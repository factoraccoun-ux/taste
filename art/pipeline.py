"""Collection pipeline: rendered masters -> web images, image checks, catalogue.

Run with the Blender venv Python (it has Pillow):

    .blender/bin/python art/pipeline.py --renders art/out --designs art/designs --web web/public

For every rendered design it:
  1. runs the image checker (framing, exposure, contrast, render errors);
  2. writes web/public/c/<id>/l.webp (1080x1350) and s.webp (540x675) with fine grain against banding;
  3. packs turn frames into a horizontal sprite t.webp (540 px per frame);
  4. writes web/public/catalogue.json for the feed.
"""
from __future__ import annotations

import argparse
import json
import random
import sys
from pathlib import Path

from PIL import Image, ImageStat

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "engine"))

from taste_engine import types as ttypes  # noqa: E402
from taste_engine.materials import MATERIALS  # noqa: E402
from taste_engine.naming import name_for  # noqa: E402
from taste_engine.palette import COLORS, SURFACES  # noqa: E402
from taste_engine.studios import STUDIOS  # noqa: E402

L_SIZE = (540, 675)
S_SIZE = (270, 338)


def grain(im: Image.Image, amount: float = 1.6, seed: int = 0) -> Image.Image:
    """Add fine luminance grain (about +-1.5 levels) so dark gradients don't band after webp."""
    import numpy as np
    if amount <= 0:
        return im
    rng = np.random.default_rng(seed)
    a = np.asarray(im.convert("RGB"), dtype=np.float32)
    n = rng.normal(0.0, amount, size=a.shape[:2])[..., None]
    return Image.fromarray(np.clip(a + n, 0, 255).astype(np.uint8), "RGB")


def to_rgb8(path: Path) -> Image.Image:
    im = Image.open(path)
    if im.mode in ("I;16", "I;16B", "I"):
        im = im.point(lambda v: v / 256).convert("L").convert("RGB")
    return im.convert("RGB")


def image_check(im: Image.Image, frame: dict) -> dict:
    """Reject broken or boring renders. Returns {"ok", "notes", "metrics"}."""
    notes: list[str] = []
    w, h = im.size
    x0, x1 = frame.get("x0", 0.25), frame.get("x1", 0.75)
    y0, y1 = frame.get("y0", 0.2), frame.get("y1", 0.7)
    fill_h, fill_w = y1 - y0, x1 - x0
    if not (0.38 <= fill_h <= 0.82):
        notes.append(f"framing: object fills {fill_h:.0%} of the height")
    if x0 < 0.03 or x1 > 0.97 or y0 < 0.02 or y1 > 0.97:
        notes.append("framing: object touches the edge")
    box = (int(x0 * w), int((1 - y1) * h), int(x1 * w), int((1 - y0) * h))
    obj = im.crop(box).convert("L")
    st = ImageStat.Stat(obj)
    mean = st.mean[0] / 255
    hist = obj.histogram()
    n = max(1, sum(hist))
    clipped = sum(hist[250:]) / n
    crushed = sum(hist[:6]) / n
    if mean < 0.07:
        notes.append(f"exposure: object too dark ({mean:.2f})")
    if clipped > 0.04:
        notes.append(f"exposure: {clipped:.0%} of the object is blown out")
    if crushed > 0.55:
        notes.append(f"exposure: {crushed:.0%} of the object is crushed to black")
    # separation: object box vs a band of surface beside it
    side = im.crop((0, box[1], max(1, box[0]), box[3])).convert("L")
    side_mean = ImageStat.Stat(side).mean[0] / 255 if box[0] > 4 else mean
    sep = abs(mean - side_mean)
    detail = ImageStat.Stat(obj).stddev[0] / 255
    if detail < 0.035:
        notes.append(f"detail: object is flat ({detail:.3f})")
    metrics = {"fill_h": round(fill_h, 3), "fill_w": round(fill_w, 3), "mean": round(mean, 3),
               "clipped": round(clipped, 4), "crushed": round(crushed, 3), "sep": round(sep, 3), "detail": round(detail, 3)}
    return {"ok": not notes, "notes": notes, "metrics": metrics}


def wall_label(d: dict) -> str:
    spec = ttypes.get(d["type"])
    mats = list(dict.fromkeys(spec.materials(d["params"])))
    words = [MATERIALS[m].label for m in mats[:2]]
    return " and ".join(words)


def hexes(d: dict) -> list[str]:
    spec = ttypes.get(d["type"])
    out = []
    for c in spec.colours(d["params"]):
        h = COLORS.get(c) or SURFACES.get(c) or (c if c.startswith("#") else None)
        if h and h not in out:
            out.append(h)
    return out[:3]


def edge_colours(im: Image.Image) -> dict:
    """Average colour of the top and bottom rows, so the page can extend the photograph seamlessly."""
    w, h = im.size
    def avg(box):
        r, g, b = ImageStat.Stat(im.crop(box)).mean[:3]
        return "#%02x%02x%02x" % (round(r), round(g), round(b))
    tops = [avg((x, 0, x + w // 5, 6)) for x in (0, 2 * w // 5, 4 * w // 5)]
    top = min(tops, key=lambda c: sum(int(c[i:i + 2], 16) for i in (1, 3, 5)))
    return {"top": top, "bottom": avg((0, h - 6, w, h)),
            "bl": avg((0, h - 40, 30, h)), "br": avg((w - 30, h - 40, w, h))}


def entry(d: dict, img_check: dict, meta: dict, turn: int, edge: dict | None = None) -> dict:
    st = STUDIOS[d["studio"]]
    spec = ttypes.get(d["type"])
    return {
        "id": d["id"], "type": d["type"], "typeLabel": spec.label, "studio": d["studio"], "studioName": st.name,
        "name": name_for(d), "label": wall_label(d), "pov": st.pov, "features": d["features"],
        "surface": SURFACES[d["surface"]], "colours": hexes(d), "describe": spec.describe(d["params"]),
        "score": d["check"]["score"], "generation": d.get("generation", 0), "parents": d.get("parents", []),
        "img": {"s": f"c/{d['id']}/s.webp", "l": f"c/{d['id']}/l.webp",
                **({"t": f"c/{d['id']}/t.webp", "frames": turn} if turn else {})},
        "tris": meta.get("tris", 0),
        "edge": edge or {},
        "materials": list(dict.fromkeys(spec.materials(d["params"]))),
        "box": [round(meta["frame"].get("x0", 0.25), 4), round(1 - meta["frame"].get("y1", 0.7), 4),
                round(meta["frame"].get("x1", 0.75), 4), round(1 - meta["frame"].get("y0", 0.1), 4)],
    }


def process(renders: Path, designs: dict[str, dict], web: Path, ids: list[str] | None = None, force: bool = False) -> dict:
    report = {"ok": [], "rejected": []}
    cdir = web / "c"
    for rd in sorted(p for p in renders.iterdir() if p.is_dir()):
        if ids and rd.name not in ids:
            continue
        d = designs.get(rd.name)
        meta_p = rd / "meta.json"
        if d is None or not meta_p.exists():
            if (rd / "error.txt").exists():
                report["rejected"].append({"id": rd.name, "notes": ["render: failed"]})
            continue
        meta = json.loads(meta_p.read_text())
        im = to_rgb8(rd / "still.png")
        chk = image_check(im, meta.get("frame", {}))
        if not chk["ok"]:
            report["rejected"].append({"id": rd.name, **chk})
            continue
        out = cdir / rd.name
        out.mkdir(parents=True, exist_ok=True)
        if force or not (out / "l.webp").exists():
            big = grain(im.resize(L_SIZE, Image.LANCZOS) if im.size != L_SIZE else im, 1.4, d["seed"])
            big.save(out / "l.webp", "WEBP", quality=84, method=6)
            big.resize(S_SIZE, Image.LANCZOS).save(out / "s.webp", "WEBP", quality=80, method=6)
        frames = sorted(rd.glob("turn_*.png"))
        if frames and (force or not (out / "t.webp").exists()):
            fw, fh = S_SIZE
            sprite = Image.new("RGB", (fw * len(frames), fh))
            for i, f in enumerate(frames):
                sprite.paste(grain(to_rgb8(f).resize(S_SIZE, Image.LANCZOS), 1.2, i), (i * fw, 0))
            sprite.save(out / "t.webp", "WEBP", quality=78, method=6)
        report["ok"].append(entry(d, chk, meta, len(frames), edge_colours(im)))
    return report


def load_designs(ddir: Path) -> dict[str, dict]:
    out: dict[str, dict] = {}
    for f in sorted(ddir.glob("*.json")):
        data = json.loads(f.read_text())
        for d in (data if isinstance(data, list) else data.get("accepted", [])):
            out[d["id"]] = d
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--renders", default=str(ROOT / "art/out"))
    ap.add_argument("--designs", default=str(ROOT / "art/designs"))
    ap.add_argument("--web", default=str(ROOT / "web/public"))
    ap.add_argument("--force", action="store_true")
    a = ap.parse_args()
    designs = load_designs(Path(a.designs))
    # brand review step: anything flagged stays out of the feed until a person clears it
    review = ROOT / "art" / "brand_review.json"
    if review.exists():
        held = {r["id"] for r in json.loads(review.read_text()) if r.get("status") != "cleared"}
        designs = {k: v for k, v in designs.items() if k not in held}
        print(f"brand review: holding back {len(held)} designs")
    rep = process(Path(a.renders), designs, Path(a.web), force=a.force)
    web = Path(a.web)
    order = sorted(rep["ok"], key=lambda e: -e["score"])
    (web / "catalogue.json").write_text(json.dumps(order, separators=(",", ":")))
    (ROOT / "art" / "image_check_report.json").write_text(json.dumps(rep["rejected"], indent=1))
    print(f"catalogue: {len(order)} items; image checker rejected {len(rep['rejected'])}")


if __name__ == "__main__":
    main()
