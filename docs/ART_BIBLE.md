# Taste — Art Bible

**One line:** a quiet gallery at night. One object at a time, huge, beautifully lit, on a coloured surface that suits it. Almost no interface. The object is the interface.

Everything below serves that line. When in doubt, remove something.

---

## 1. Shapes

- **The object is the only complex shape on screen.** Interface shapes are lines, hairlines and type. No cards, no pills, no chips, no floating rounded boxes.
- Interface geometry is **rectilinear and thin**: 1 px hairlines at 24–40% opacity, square corners (radius 0), generous space.
- The object fills **62–72% of the frame height** in the feed. It is never small and centred in a box. It sits on a surface with a horizon line, like a photograph of a plinth.
- Products themselves follow the design rules in `engine/taste_rules.py`: one dominant mass, a clear silhouette readable at 120 px, at most one bold move per item.

## 2. Light

- **Low key, soft, directional.** One large soft key (area light, 2–4 m equivalent) from high camera-left or right, a dim fill at 1/8 to 1/4 of the key, and a rim or kicker to separate the silhouette from the surface.
- Shadows are soft and **contact shadows are mandatory**: the object must sit *on* the surface. Floating objects are a defect.
- The surface falls off into darkness toward the top of the frame (a sweep or vignette from the light, not a CSS gradient).
- Highlights may clip only on metal speculars. Never clip a large area.
- Filmic tone mapping (Blender AgX), slightly lifted blacks (never pure #000 in renders), no bloom halos, no lens flares.
- **Light shift** (signature moment): the key light moves 6–10° and warms by ~200 K over 1.2 s. It should be felt, not noticed.

## 3. Palette

Night gallery base, coloured surfaces per object.

| Role | Value | Notes |
|---|---|---|
| Night (page) | `#0E0D0C` | warm near-black, never blue-black |
| Ink (text) | `#EDE7DD` | warm paper white |
| Ink dim | `#EDE7DD` at 56% | labels |
| Hairline | `#EDE7DD` at 18% | rules |
| Signal | `#E8C27A` | the only accent colour in the interface: brass. Used for "people stopped here" and the drop. |

**Surfaces** (the coloured plinth each object sits on) come from a curated set of 16 muted, deep tones: oxblood `#4A1F1C`, moss `#2F3A2A`, ink blue `#1E2633`, terracotta `#7A3B26`, bone `#CFC6B5`, sand `#B49C7B`, slate `#3B3F44`, plum-brown `#3A2630`, ochre `#8C6A2C`, sage `#7D8770`, chalk `#E3DED3`, tobacco `#5A3C24`, petrol `#1F3B3D`, clay `#A0634A`, graphite `#26272A`, mist `#9AA3A6`. Each object picks a surface that complements or quietly contrasts its own palette (rules in `engine/taste_rules.py`).

**Object palettes** are limited: max 3 colours per item, one of which may be bold. Studios own palettes (see `engine/studios.py`).

## 4. Materials

Materials must belong together. Allowed families, with physically plausible values:

- **Metals:** brushed steel, polished steel, brass (aged/polished), gold 18k, silver, gunmetal, bronze, anodised aluminium (muted colours only).
- **Ceramics:** glazed stoneware (speckle, pooling at edges via edge-wear mask), matte porcelain, raw clay.
- **Wood:** oak, walnut, ash, ebonised — always with grain direction.
- **Polymers:** acetate (translucent with depth), tortoiseshell, matte nylon, rubber.
- **Leather & textiles:** smooth calf, pebbled leather, suede, canvas, felt, wool. Always with visible stitching or edge paint where real objects have it.
- **Glass:** clear, smoked, tinted lenses with real refraction.

Never: plastic-looking metal (low-roughness grey with no reflections), perfectly uniform roughness on handmade things, untextured leather.

## 5. Motion

- **Slow, weighted, and rare.** The page is still. Motion exists to reward attention.
- Default easing: `cubic-bezier(0.22, 0.61, 0.36, 1)` (out), 480–900 ms. Nothing bounces. Nothing springs past its target.
- Scrolling is vertical, one object per screen, snap with weight.
- The **signature moment** (you stop scrolling → light shifts, object turns a few degrees, a line fades in) runs on the direction timeline (`web/src/direction/moments.json`).
- Reduced motion: no turns or light shifts; lines fade only.

## 6. Type

- **Display:** Instrument Serif (OFL). Used for the item name and the signature line, italic for the line. Sizes 28–44 px on phone.
- **Labels:** IBM Plex Mono (OFL). Small caps feel via uppercase + letterspacing 0.08em, 10–12 px. Museum wall-label tone: studio, material, edition.
- Maximum two text elements visible on the feed at once. No paragraph copy in the feed.
- Numbers use Plex Mono, tabular.

## 7. Camera

- Real lens: 85–105 mm equivalent for small objects (rings, glasses, watches), 50–70 mm for furniture and lamps. Never wide-angle distortion.
- Camera height slightly above the object's midline, looking down 6–14°. Products are photographed like products, not like game assets.
- Depth of field: subtle, focus on the front of the object; background surface softens toward the horizon.
- Composition: object on the lower-centre third, horizon of the surface visible in the upper half, darkness above. Portrait 4:5 master frame (1080×1350), safe area for phone crops to 9:19.5.

## 8. Sound

- Mostly silence. A low **room tone** (filtered noise, -38 dBFS) like a gallery after hours.
- **Music**: a slow, sparse synth pad on a pentatonic set; tension raises filter cutoff and adds a pulse (used at the drop countdown).
- **Effects**: a soft felt "tick" on snap, a low wooden knock when an item crosses the line, a warm swell for the signature moment. Never cartoon blips.
- **Voice**: a slot for a calm narrator voice (one per moment). Stand-in is captions only. Music ducks -9 dB under voice.
- Sound is off until the first deliberate tap (and respects the device mute).

---

## 5 things Taste must never look like

1. **The default "vibe coded" site.** Purple/indigo-to-pink gradients, glassmorphism cards with blur, emoji used as icons, a centred column of rounded boxes with drop shadows, Inter at 16 px everywhere, "✨" anywhere.
2. **A marketplace grid.** Rows of thumbnails with prices, star ratings, badges, "Add to cart" buttons and red sale tags.
3. **A 3D asset store preview.** Grey studio void, object floating with no contact shadow, harsh CG lighting, a visible ground grid, plastic default material.
4. **A social app.** Like hearts, follower counts, avatars, comment bubbles, notification dots, streaks, confetti.
5. **A dashboard.** Charts, progress bars and percentages on the main feed. Data belongs on the profile page and is written in words first.

## Checks before anything ships

- Squint test: at 25% size the object is the first and only thing you see.
- Screenshot it next to a premium brand's product page. Does it hold up? If it looks like a template, redo it.
- Count interface elements on the feed screen: ≤ 4 (line, name, label, a quiet menu mark).
