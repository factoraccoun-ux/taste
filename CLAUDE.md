# Taste — working rules

**Read `docs/PROGRESS.md` first.** Then `docs/START_HERE.md` and `docs/DECISIONS.md`.

The approved plan is `TASTE.md` (identical copy in `docs/HANDOFF.md`). Treat it as the design. Never edit `docs/HANDOFF.md`.

## Rules

- This runs unattended. Never stop to ask, wait or request sign-off. Where something is open, pick the simplest good option, log it in `docs/DECISIONS.md`, keep going.
- Stay inside this cloud session: shell, files, subagents, the installed Chromium, package registries. Web search/fetch for research only. No connectors, MCP servers, design tools, image/video generators or paid APIs. No accounts, purchases, messages, posts or public publishing.
- Clean slate: this repo is the only background. Don't read, search or save assistant memory or past chats.
- Commit and push after every finished task (`git push -u origin claude/tender-sagan-ksno7i`). The machine can be reclaimed.
- Look at every screen and every render you make. Compiling doesn't mean it looks right.
- Never weaken a test to pass it. Only report what you ran and saw.
- Every outside service has a mock and an `.env.example` entry. Nothing needs a real key to run.
- Every font, model, sound and library must allow commercial use — list it in `docs/LICENSES.md`.
- No fake users, quotes or numbers. Simulated people are labelled as simulated on screen.
- If blocked or denied: log it in `docs/PROGRESS.md`, take the next task.
- Keep `docs/PROGRESS.md`, `docs/START_HERE.md`, `docs/ART_NEEDED.md` and `preview/` current.
- Harsh bar: if it looks like a default AI-made site (purple gradients, glass cards, emoji icons, centred column of rounded boxes), it fails. See `docs/ART_BIBLE.md`.

## Layout

| Path | What |
|---|---|
| `engine/` | Python design engine: product genomes, studios, taste rules, breeding, checker, brand-likeness check |
| `art/blender/` | Blender scripts. `stage.py` (gallery, light, lens, materials), `products/<type>.py` one builder per product |
| `art/out/` | Rendered collection (git-tracked webp only) |
| `server/` | Python API: breed + live render queue, AI writer module (mock by default) |
| `web/` | Vite + TypeScript feed app (phone first) |
| `sim/` | Taste-model comparison with simulated people |
| `tests/` | pytest; web unit tests live in `web/`; e2e in `web/e2e/` |
| `preview/` | Screenshots for Sam, in order, with `preview/README.md` |

## Commands

```bash
uv venv --python 3.11 .blender && uv pip install --python .blender/bin/python bpy   # Blender as a Python module
.blender/bin/python -m pytest tests -q                                             # engine tests
cd web && npm ci && npm test && npm run e2e                                         # web tests
```

Render budget: at most 2 Blender renders at once. Draft at low size and few samples first.
