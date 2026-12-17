# Licenses

Everything shipped must allow commercial use.

| Thing | Where used | License | Commercial use | Source |
|---|---|---|---|---|
| Blender (`bpy` 5.0.1) | Offline rendering only; not shipped | GPL-3.0-or-later | Yes — renders you make are yours; Blender output is not covered by the GPL | https://www.blender.org/about/license/ |
| Instrument Serif (`@fontsource/instrument-serif`) | Display type | SIL OFL 1.1 | Yes | https://github.com/Instrument/instrument-serif |
| IBM Plex Mono (`@fontsource/ibm-plex-mono`) | Labels | SIL OFL 1.1 | Yes | https://github.com/IBM/plex |
| Vite, Vitest | Build/test (dev only) | MIT | Yes | npm |
| TypeScript | Build (dev only) | Apache-2.0 | Yes | npm |
| Playwright / @playwright/test | Tests (dev only) | Apache-2.0 | Yes | npm |
| Pillow | Image pipeline (offline) | MIT-CMU (HPND) | Yes | PyPI |
| NumPy | Image pipeline (offline) | BSD-3-Clause | Yes | PyPI |
| pytest | Tests (dev only) | MIT | Yes | PyPI |
| All sounds | Synthesized at runtime in WebAudio by our own code | Ours | Yes | `web/src/audio/sound.ts` |
| All product images and models | Rendered by our own Blender scripts | Ours | Yes | `art/blender/` |
| `anthropic` Python SDK (optional, live AI only) | Server | MIT | Yes | PyPI |
