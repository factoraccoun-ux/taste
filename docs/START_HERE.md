# Start here

Taste is an endless feed of things that don't exist. You scroll; it notices what you linger on; the designs drift toward your taste. This is a working prototype. Updated continuously — see `docs/PROGRESS.md` for the live status.

## What works, what doesn't, what's mocked

| Part | State |
|---|---|
| Design engine (genomes, 12 studios, taste rules, breeding, checker) | Works. `engine/` |
| Blender rendering (gallery sweep, spot key, real lens, DOF) | Works on CPU for six types: mug, lamp, chair, sunglasses, ring, watch. Watches still hover and some dials read blank; a few chairs are lopsided. Handbag, cap, sneaker not built |
| Feed (phone first, snap, signals, signature moment) | Works with what's rendered so far |
| Taste model (three approaches compared) | Works; see docs/SIMULATION.md. Default: breed |
| Profile in plain words, corrections, history, share card, data export/reset | Works (local only) |
| Drop page, item pages | Works. **Ordering is a mock.** |
| "People who stopped here" numbers | **Simulated people**, labelled on screen |
| Live breeding + render of new designs | Works when the local server runs (`server/app.py`) |
| Curator note from a live AI | **Mock by default.** Real with `TASTE_AI=live` + an Anthropic key |
| Sound | Synthesized stand-ins; real files drop into `web/public/assets/` slots |
| Clothes on a body | Not built. A slot for an image service, never faked |

## Run it on a Mac

Feed only (no keys, nothing else needed):

```bash
cd web && npm ci && npm run dev
```

Then open http://localhost:5173 (on your phone: use your Mac's local IP).

With live breeding (needs Blender as a Python module, ~360 MB download):

```bash
uv venv --python 3.11 .blender && uv pip install --python .blender/bin/python bpy pillow pytest
```

```bash
.blender/bin/python server/app.py
```

Run the tests:

```bash
.blender/bin/python -m pytest tests -q
```

```bash
cd web && npm test && npm run e2e
```

## The five things to look at first

1. `preview/README.md` — screenshots in order, readable on a phone.
2. The feed on a phone: stop on something for a second and watch the light.
3. `docs/ART_BIBLE.md` — the look, and what it must never look like.
4. `docs/SIMULATION.md` — how the taste model learns, with simulated people.
5. `docs/business/ONE_PAGER.md` — the case, and the strongest reason it fails.

## Keys and accounts that turn on real features

| Feature | What turns it on | Without it |
|---|---|---|
| Curator note written by Claude | `TASTE_AI=live` and `ANTHROPIC_API_KEY` (or `ant auth login`), `pip install anthropic` | Deterministic mock note |
| Live rendering of bred designs | Blender venv (`.blender/`) | Nearest existing design stands in |
| Clothes on a body | `TASTE_IMAGE_SERVICE_URL` + key (future) | Slot stays empty |
| Real orders | A payments provider (future) | Mock reservation, clearly marked |

## Decisions waiting for Sam

0. **Brand review queue** — 13 designs are held in `art/brand_review.json` until a person clears them (docs/BRAND_CHECK.md).

Each has a stand-in choice already in place (details in `docs/DECISIONS.md`).

1. **Which product to make first** — stand-in: the ring (small minimum orders, no tooling; see `docs/business/MANUFACTURING.md`).
2. **Name** — "Taste" kept as the working name.
3. **Whether the taste model runs on the phone or the server** — stand-in: on the phone (privacy, honest data controls).
4. **The drop's day and time** — stand-in: Sunday 19:00 local.
5. **Session length before the natural end** — stand-in: 40 things.
