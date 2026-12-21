# Decisions

Open questions resolved without Sam. Each: the decision, why, and how to undo it. Newest last.

| # | Decision | Why | Reversible by |
|---|---|---|---|
| 1 | Blender 5.0.1 via `bpy` wheel on Python 3.11, Cycles on CPU, AgX view transform | Handoff instruction; Eevee needs a GPU | Swap `.blender` venv |
| 2 | Engine in Python (shared with Blender), feed in TypeScript (Vite, no UI framework) | Blender scripts are Python; the feed must be light and instant on phones | — |
| 3 | Taste model runs in the browser; the server only breeds and renders | Your data stays on your device by default, which makes "see, reset, export" trivial and honest | Move model to server |
| 4 | `TASTE.md` at repo root and `docs/HANDOFF.md` are both unedited copies of the handoff | Goal refers to "the handoff .md at the root"; foundation asks for `docs/HANDOFF.md` | — |
| 5 | Key light is a soft spot (gallery track light) onto a photographer's sweep that fades to darkness | A flat floor made a hard CG horizon at a 12° camera; the sweep gives "darkness above" naturally | `art/blender/look.json` |
| 6 | No human character. The "character system" drives the gallery light (pilot light next to the wordmark, light on the object): breathing, blinking, looking, mouth-from-voice | Art bible forbids realistic people; the brief's character checklist still applies to the presence; a drawn guide can bind to the same states later via the `character_guide` slot | `web/src/presence/` |
| 7 | Every "people stopped here" and reservation number comes from a fixed simulated crowd of 4,000, labelled on screen | Brief: simulated, said so, never shown as real | `web/src/crowd.ts` |
| 8 | The drop is weekly, Sunday 19:00 local; the line per product type comes from minimum orders in MANUFACTURING.md | Weekly moment, simple | `web/src/views/drop.ts`, `web/src/crowd.ts` |
| 9 | Sessions end naturally after 40 things with a "That's the room for tonight" slide; you can keep going, nothing pushes you | Not a trap | Settings on the profile page |
| 10 | Live AI is used only for an optional curator note; the profile sentences are deterministic templates | Profile must never be creepy and must work offline; the AI adds colour, not facts | `server/ai.py` |
| 11 | Turns (rotation + light shift) are pre-rendered sprites for the best 40; other items get a WebGL2 light shift and slow push-in | Turns cost ~16 renders each on a CPU | `web/src/gl/relight.ts` |
| 12 | Launch collection rendered at 540×675, 16 samples + denoise; web sizes 540×675 and 270×338 | CPU budget with ~2 h of session left: 720 px took 42 s per still; 540 px ≈ 12 s lets 460 items finish in under an hour; 1080 masters can be re-rendered later with `--width 1080` | `art/pipeline.py` L_SIZE/S_SIZE |
