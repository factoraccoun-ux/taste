# Decisions

Open questions resolved without Sam. Each: the decision, why, and how to undo it. Newest last.

| # | Decision | Why | Reversible by |
|---|---|---|---|
| 1 | Blender 5.0.1 via `bpy` wheel on Python 3.11, Cycles on CPU, AgX view transform | Handoff instruction; Eevee needs a GPU | Swap `.blender` venv |
| 2 | Engine in Python (shared with Blender), feed in TypeScript (Vite, no UI framework) | Blender scripts are Python; the feed must be light and instant on phones | — |
| 3 | Taste model runs in the browser; the server only breeds and renders | Your data stays on your device by default, which makes "see, reset, export" trivial and honest | Move model to server |
| 4 | `TASTE.md` at repo root and `docs/HANDOFF.md` are both unedited copies of the handoff | Goal refers to "the handoff .md at the root"; foundation asks for `docs/HANDOFF.md` | — |
