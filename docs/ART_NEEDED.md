# Art needed

The shopping list for Sam, most valuable first. Every item has a slot in `web/public/assets/manifest.json`, a working stand-in, and a checker (`cd web && npm run check-assets`). Drop the file at the path and it replaces the stand-in with no code changes.

| # | What | File (exact) | Format & size | Value |
|---|---|---|---|---|
| 1 | Ambient gallery music loop | `web/public/assets/sound/gallery_loop.ogg` | OGG Vorbis, 60–180 s seamless loop, ≤ 2.5 MB, -18 LUFS | **High.** The synth pad is competent but generic; real music makes the room feel inhabited |
| 2 | Narrator voice, 3 lines | `web/public/assets/voice/first_1.ogg`, `drop_1.ogg`, `end_1.ogg` | OGG, mono, ≤ 4 s, ≤ 200 KB each | **High.** The three key moments currently use captions only |
| 3 | Signature-moment swell | `web/public/assets/sound/swell.ogg` | OGG, ≤ 3.5 s, ≤ 250 KB | Medium |
| 4 | Felt tick and wooden knock | `web/public/assets/sound/tick.ogg`, `knock.ogg` | OGG, ≤ 0.4 s / ≤ 1.2 s | Medium |
| 5 | Home-screen icon | `web/public/assets/img/icon-512.png` | PNG 512×512, ≤ 200 KB | Low–medium |
| 6 | Paper texture for the share card | `web/public/assets/img/share_paper.webp` | WEBP 1080×1350, ≤ 400 KB | Low |
| 7 | Optional guide character | `web/public/assets/character/guide.webp` | WEBP 4096×512 sprite, 8 cells of 512 px: idle, listen, think, talk-a, talk-b, react, blink, look | Optional. The gallery light is the character today |
| 8 | Gallery environment map (live 3D) | `web/public/assets/env/gallery.hdr` | Radiance HDR, ≤ 4 MB | Low until live 3D ships |

## Ready-to-paste prompts

**1. Music** (for a music generator): "Sparse ambient piece for a quiet art gallery at night. Warm analogue synth pads, long reverb, very slow movement, pentatonic, no drums, no melody hook, a faint felt-piano note every 15–20 seconds. Calm, attentive, expensive. 120 seconds, seamless loop, -18 LUFS."

**2. Voice** (for a voice generator, one take per line): "Calm, close, unhurried voice of a gallery curator speaking softly at night. Neutral accent, warm low register, no smile in the voice, short pause before the last word." Lines: "Scroll. Stop when something stops you." / "This one crossed the line. It will be made." / "That's the room for tonight."

**3. Swell**: "Soft warm swell, three sine-like tones rising in volume over 0.9 s and fading over 1.7 s, like a light being turned up in a quiet room. No whoosh, no shimmer."

**4. Tick / knock**: "Single soft felt-covered tick, very short, no reverb." / "Single low wooden knock on a thick oak table, close-miked, short decay."

**5. Icon**: "Minimal app icon: the word Taste in a refined high-contrast serif, warm paper-white on near-black #0E0D0C, a tiny warm brass dot after the word. No gradients, no glass, flat."

**7. Character** (image generator, then cut into cells): "A small abstract brass gallery spotlight with a soft warm glow, eight poses on a dark background for a sprite sheet: resting, leaning in, tilted thinking, speaking (two frames), brightening, dimmed blink, looking left. Product-render style, no face."

## What code can't make here

Product images are rendered by the engine and don't need outside art. What would lift them most is **reference photography of real materials** (leather, glaze, brass) to tune the shaders against — see the open questions in `docs/PROGRESS.md`.
