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
| Launch collection | rendering | 462 selected at 540×675 / 16 spp. Sizes 540×675 and 270×338 (decision 12) |
| Feed web app | done, needs collection | feed, signals, stop moment, relight, item, profile, drop, end slide |
| Taste model + simulation | done on synthetic catalogue | docs/SIMULATION.md, preview/sim_compare.svg. 2 ranker unit tests fail honestly (bandit/breed lean too slowly in that scenario). Re-run sim on real catalogue when collection is done |
| Direction / character / sound / manifest / tuning / quality | done (first version) | |
| Server (breed + live render + AI mock) | done | `server/app.py`; not yet demoed from a browser session |
| Brand-likeness checker | done | 13/462 held for review (docs/BRAND_CHECK.md) |
| Business docs | todo | |
| Quality loop / fake test / e2e 200 | todo | capture script `web/scripts/capture.cjs`; e2e `web/e2e/journey.spec.ts` |
| Improvement passes | not started | |

## Blocked / denied

- 2026-12-17: all six subagents stopped with "weekly limit" rate-limit errors (HTTP 429) mid-task. Their partial work is committed. Lead continued alone.
- Usage expected to run out ~2 h after 2026-12-21 restart; commit every 15 min.

## Log

- 2026-12-21 — Resumed. Committed subagent WIP. Draft-rendered all six types (they work). Started collection render.
- 2026-12-17 — Foundation, engine, Blender stage (spot key on sweep), mug builder, feed app, server, docs. e2e journey timed out (only mugs in catalogue → long dwell every item); fixed test pacing.
