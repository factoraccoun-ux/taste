# Progress

Read this first after any restart. Newest log entries at the top.

## How to resume cold

1. `git log --oneline | head` and this file.
2. Blender: `.blender/bin/python` (recreate with `uv venv --python 3.11 .blender && uv pip install --python .blender/bin/python bpy pillow pytest`).
3. Collection render: designs selected in `art/designs/_collection.json` (462 items, 77 per type). Render with
   `art/blender/r.sh .blender/bin/python art/blender/render.py --designs art/designs/_collection.json --out art/out --width 540 --samples 16 --threads 2 --skip-existing`
   (run two copies at most; `--skip-existing` makes it resumable). Then `.blender/bin/python art/pipeline.py` writes `web/public/c/*` and `web/public/catalogue.json`.
4. Tests: `.blender/bin/python -m pytest tests -q`, `cd web && npx vitest run && npx tsc --noEmit && npm run e2e`.

## Status board

| Area | State | Notes |
|---|---|---|
| Foundation (docs, scaffold, CI) | done | |
| Engine (genomes, 12 studios, rules, breeding, checker) | done | `engine/taste_engine/` |
| Builders | mug done (lead); lamp, chair, sunglasses, ring, watch written by subagents that stopped at a rate limit mid-iteration | Draft renders look good. Known defects: lamps not lit (no shade glow), watches hover a few mm and dials read blank, ring setting sometimes odd, lamp cord floats. Handbag, cap, sneaker not started |
| Launch collection | rendering, ~95/462 at 22:50 UTC 21 Dec | 462 selected at 540×675 / 16 spp, about 5 per minute with two renders. **Resume:** see "How to resume" step 3. After it finishes, re-render lamps rendered before the cord fix: `rm -r art/out/lamp-*` then run step 3 again, then the pipeline |
| Feed web app | done, needs collection | feed, signals, stop moment, relight, item, profile, drop, end slide |
| Taste model + simulation | done on synthetic catalogue | docs/SIMULATION.md, preview/sim_compare.svg. 2 ranker unit tests fail honestly (bandit/breed lean too slowly in that scenario). Re-run sim on real catalogue when collection is done |
| Direction / character / sound / manifest / tuning / quality | done (first version) | |
| Server (breed + live render + AI mock) | done | `server/app.py`; not yet demoed from a browser session |
| Brand-likeness checker | done | 13/462 held for review (docs/BRAND_CHECK.md) |
| Business docs | done | docs/business/ (subagent, web-sourced; start with the ring) |
| Quality loop | 2 of 8 rounds | Rounds logged in docs/PASSES.md; capture `node web/scripts/capture.cjs <n>` with `npx vite --port 5173` running |
| Fake test | round 1: 14/30 fake | Fixes needed: watches (hover + blank dials, `art/blender/products/watch.py`), chair back symmetry, glasses rims. Lamp cord fixed |
| e2e 200 items | **passing** (3.2 min, 21 Dec, 95-item catalogue) | `cd web && npm run e2e`; profile screenshot `preview/shots/e2e_profile.png` |
| Improvement passes | not started | |

## Blocked / denied

- 2026-12-17: all six subagents stopped with "weekly limit" rate-limit errors (HTTP 429) mid-task. Their partial work is committed. Lead continued alone.
- Usage expected to run out ~2 h after 2026-12-21 restart; commit every 15 min.

## Log

- 2026-12-21 22:50 — QL rounds 1–2 done and fixed, fake test 1 (14/30), brand checker, business docs, sim report. Next: finish render, re-render lamps, fix watch pose/dials, rerun fake test, QL rounds 3–8, then improvement passes.

- 2026-12-21 — Resumed. Committed subagent WIP. Draft-rendered all six types (they work). Started collection render.
- 2026-12-17 — Foundation, engine, Blender stage (spot key on sweep), mug builder, feed app, server, docs. e2e journey timed out (only mugs in catalogue → long dwell every item); fixed test pacing.
