"""Taste local server: breeding + live rendering + the AI writer (mock by default).

    .blender/bin/python server/app.py            # listens on 127.0.0.1:8787; Vite proxies /api

Endpoints
  GET  /api/health
  POST /api/breed      {"parents": [{"id": "...", "w": 3.2}, ...], "n": 3}  -> {"job": "j1"}
  GET  /api/jobs/<id>  -> {"done": bool, "items": [catalogue entries], "log": [...]}
  POST /api/curator    {"sentences": [...], "held": [names]}  -> {"text": "...", "model": "mock" | id}

Standard library only, so it runs from the Blender venv with no installs.
"""
from __future__ import annotations

import json
import os
import random
import subprocess
import sys
import threading
import time
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "engine"), str(ROOT / "art"), str(ROOT / "server")]

from taste_engine import types as ttypes  # noqa: E402
from taste_engine.breed import child_surface, crossover, mutate, style_transfer  # noqa: E402
from taste_engine.generate import annotate  # noqa: E402

import ai  # noqa: E402

DESIGNS = ROOT / "art" / "designs"
BRED = DESIGNS / "bred.json"
RENDERS = ROOT / "art" / "out"
WEB = ROOT / "web" / "public"
PY = os.environ.get("TASTE_BLENDER_PYTHON") or str(ROOT / ".blender" / "bin" / "python")
LIVE_WIDTH = int(os.environ.get("TASTE_LIVE_WIDTH", "720"))
LIVE_SAMPLES = int(os.environ.get("TASTE_LIVE_SAMPLES", "24"))

_lock = threading.Lock()
_jobs: dict[str, dict] = {}


def all_designs() -> dict[str, dict]:
    out: dict[str, dict] = {}
    for f in sorted(DESIGNS.glob("*.json")):
        data = json.loads(f.read_text())
        for d in data.get("accepted", []) if isinstance(data, dict) else data:
            out[d["id"]] = d
    return out


def save_bred(ds: list[dict]) -> None:
    with _lock:
        cur = json.loads(BRED.read_text()) if BRED.exists() else {"accepted": []}
        cur["accepted"].extend(ds)
        BRED.write_text(json.dumps(cur, indent=1))


def breed_children(parents: list[dict], weights: list[float], n: int, rng: random.Random, max_tries: int = 60) -> tuple[list[dict], list[str]]:
    """Breed up to n designs that pass the checker. Same-type parents cross; otherwise mutate + borrow palette."""
    log: list[str] = []
    out: list[dict] = []
    tries = 0
    while len(out) < n and tries < max_tries:
        tries += 1
        a = rng.choices(parents, weights=weights)[0]
        spec = ttypes.get(a["type"])
        mates = [p for p in parents if p["type"] == a["type"] and p["id"] != a["id"]]
        if mates and rng.random() < 0.75:
            b = rng.choice(mates)
            params = crossover(spec, a["params"], b["params"], rng)
            params = mutate(spec, params, rng, strength=0.08, rate=0.2)
            par = [a["id"], b["id"]]
        else:
            params = mutate(spec, a["params"], rng, strength=0.14, rate=0.35)
            other = [p for p in parents if p["type"] != a["type"]]
            par = [a["id"]]
            if other and rng.random() < 0.5:
                o = rng.choice(other)
                params = style_transfer(spec, params, list(ttypes.get(o["type"]).colours(o["params"])), rng)
                par.append(o["id"])
        seed = rng.randrange(10**6, 10**7)
        d = {
            "id": f"{spec.name}-b{seed}", "type": spec.name, "studio": a["studio"], "seed": seed,
            "generation": max(p.get("generation", 0) for p in parents if p["id"] in par) + 1,
            "parents": par, "params": params, "surface": child_surface(rng, a["surface"]),
        }
        annotate(spec, d)
        if d["check"]["ok"]:
            out.append(d)
        else:
            log.append(f"rejected child of {'+'.join(par)}: {(d['check']['hard'] or d['check']['notes'])[:1]}")
    return out, log


def run_job(job_id: str, parent_refs: list[dict], n: int) -> None:
    job = _jobs[job_id]
    try:
        designs = all_designs()
        parents = [designs[p["id"]] for p in parent_refs if p["id"] in designs]
        weights = [max(0.1, float(p.get("w", 1))) for p in parent_refs if p["id"] in designs]
        if not parents:
            job.update(done=True, error="no known parents")
            return
        kids, log = breed_children(parents, weights, n, random.Random(uuid.uuid4().int & 0xFFFFFFFF))
        job["log"] += log
        job["log"].append(f"bred {len(kids)} children from {len(parents)} parents; rendering")
        save_bred(kids)
        tmp = RENDERS / f"_job_{job_id}.json"
        tmp.write_text(json.dumps(kids))
        t0 = time.time()
        subprocess.run([str(ROOT / "art/blender/r.sh"), PY, str(ROOT / "art/blender/render.py"), "--designs", str(tmp),
                        "--out", str(RENDERS), "--width", str(LIVE_WIDTH), "--samples", str(LIVE_SAMPLES), "--threads", "2"],
                       check=False, capture_output=True, timeout=1800)
        tmp.unlink(missing_ok=True)
        job["log"].append(f"rendered in {time.time() - t0:.0f}s")
        import pipeline
        rep = pipeline.process(RENDERS, {k["id"]: k for k in kids}, WEB, ids=[k["id"] for k in kids])
        for e in rep["ok"]:
            e["live"] = True
        job["items"] = rep["ok"]
        job["log"] += [f"image checker rejected {r['id']}: {r.get('notes')}" for r in rep["rejected"]]
        job["done"] = True
    except Exception as e:  # keep the server alive; report the failure to the client
        job.update(done=True, error=repr(e))


class H(BaseHTTPRequestHandler):
    def _json(self, code: int, obj: object) -> None:
        body = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("content-type", "application/json")
        self.send_header("content-length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _body(self) -> dict:
        n = int(self.headers.get("content-length") or 0)
        return json.loads(self.rfile.read(n) or b"{}")

    def do_GET(self) -> None:  # noqa: N802
        if self.path == "/api/health":
            return self._json(200, {"ok": True, "ai": ai.writer().name, "live_render": Path(PY).exists()})
        if self.path.startswith("/api/jobs/"):
            j = _jobs.get(self.path.rsplit("/", 1)[-1])
            return self._json(200 if j else 404, j or {"error": "no such job"})
        self._json(404, {"error": "not found"})

    def do_POST(self) -> None:  # noqa: N802
        if self.path == "/api/breed":
            b = self._body()
            jid = uuid.uuid4().hex[:8]
            _jobs[jid] = {"done": False, "items": [], "log": [], "started": time.time()}
            threading.Thread(target=run_job, args=(jid, b.get("parents", [])[:6], min(6, int(b.get("n", 3)))), daemon=True).start()
            return self._json(202, {"job": jid})
        if self.path == "/api/curator":
            b = self._body()
            w = ai.writer()
            return self._json(200, {"text": w.curator_note(b.get("sentences", []), b.get("held", [])), "model": w.name})
        self._json(404, {"error": "not found"})

    def log_message(self, fmt: str, *args) -> None:
        sys.stderr.write("[server] " + fmt % args + "\n")


def main() -> None:
    port = int(os.environ.get("TASTE_PORT", "8787"))
    srv = ThreadingHTTPServer(("127.0.0.1", port), H)
    print(f"Taste server on http://127.0.0.1:{port} (AI writer: {ai.writer().name})", flush=True)
    srv.serve_forever()


if __name__ == "__main__":
    main()
