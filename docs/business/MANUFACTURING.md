# Making it real: what the first item would take

Researched with web search on **2026-12-21**. Almost every number below comes from a supplier's own page, a marketplace listing or a sourcing blog — **not a quote Taste received**. Treat them as the right order of magnitude, then get three written quotes before promising anything. Where I did a sum myself, it says "my calculation".

## The line

The **line** is how many reservations an item needs before a maker would plausibly produce it. The app uses these (`web/src/crowd.ts`):

| Type | Line | What the sources say | Agrees? |
|---|---:|---|---|
| Ring (sterling / gold-plated) | **50** | 10–50 pieces per design at US casters; 5–30 overseas | Yes — 50 matches the stricter US figure |
| Chair | **60** | Dining chairs 20–100 pcs; lounge chairs 2–20 pcs (one Foshan factory) | Yes, mid-range |
| Table lamp | **150** | Custom-mould lamps viable from ~50–100 per model; basic stock lamps 500 | Higher than the low end, on purpose — see below |
| Mug (custom stoneware) | **300** | Stock shapes: 20–500. **New shapes at a factory: 1,200 to ~10,000** | **Only true with a small slip-casting studio**, not a factory — see below |
| Sunglasses (acetate) | **300** | 300 per model incl. 3 colours is the common custom minimum | Yes |
| Watch (microbrand) | **300** | 300–500 per model typical; 300 is the entry point for a new case | Yes |

The line values are unchanged, but the mug and lamp rows carry caveats.

---

## Rings — sterling silver or gold-plated

**How it's made:** the Blender genome exports a mesh → 3D-printed wax or resin → lost-wax cast → finished, polished, plated. No moulds or tooling are required to start.

| Fact | Value | Source |
|---|---|---|
| MOQ, Hoover & Strong (US) | 10 pieces on silver orders | https://makersrow.com/?p=51756 |
| MOQ, HarperCrown (US) | 50 per design (flexible) | same |
| MOQ, Ross Metals / Stuller custom wax | No minimum | same |
| CAD design, Ross Metals | from $150 simple / $250 complex | same |
| 3D wax print, Ross Metals | from $100 | same |
| Overseas maker (Hong Factory) | $2,000 minimum order, 5 pcs per design | https://www.hongfactory.com/?p=24855 (via search summary) |
| Casting labour (one shop, forum post, date unknown) | ~$2–5 per item | https://orchid.ganoksin.com/t/casting-service-recommendations/18053 |
| Shapeways 3D-printed silver | $48 per cm³, $30 minimum | https://shapeways.com/blog/?p=609 |
| Silver spot price | ~$42.14 / troy oz (16 Dec 2026) | https://fortune.com/article/current-price-of-silver-12-16-2026/ |

**Unit cost, my calculation:** a 6 g sterling band holds about 5.6 g of fine silver ≈ 0.18 troy oz ≈ **$7.60 of metal** at $42/oz. Add casting $2–5, plus finishing and plating (**guess** $8–15), plus packaging (**guess** $3). That's **about $20–30 a ring** at 50 pieces, plus a one-off $250–400 for CAD and wax. Gold plating and stones add more. Ring sizes split a run of 50 into perhaps 6–8 sizes, which raises the effective minimum per size unless the caster prints each size on demand.

## Ceramic mugs — custom stoneware

| Fact | Value | Source |
|---|---|---|
| Decorated stock stoneware mug, MOQ | 24–144 depending on reseller | https://www.customink.com/products/drinkware/mugs/15-oz-melrose-matte-stoneware-mug/1817600 · https://www.qualitylogoproducts.com/custom-mugs/stoneware-coffee-mug11oz.htm |
| Decorated stock mug, unit price | ~$5–6 at 72–144 | https://www.promotionalproductinc.com/field-co-stoneware-mug-11oz |
| Handmade studio (KJ Pottery) | $25 classic / $30–35 custom wholesale; 20 branded minimum; $700 opening order | https://new.express.adobe.com/webpage/bIpKJfN45m7Ax |
| US stoneware studio (Grey Fox) | reorder minimum 72; custom glazes case by case; shape not offered | https://greyfoxpottery.com/?p=19334 |
| China factory, stock shape | MOQ 500, ~$2.60 at ≥1,000 | Global Sources listing (search summary; not opened) |
| China factory, **new shape** | "usually 10,000 pieces for new shape"; $100 new-shape fee | Liling factory listing (search summary; not opened) |
| China factory, novelty shape | MOQ 1,200, $300 new-shape fee, 45–60 days | Made-in-China/china.org.ru listing (search summary; not opened) |
| One potter's factory run | planned minimum 2,400 pieces; $500 for three prototypes; many seconds in first shipment | https://ceramicartsnetwork.org/daily/article/going-industrial-one-potter-shares-his-experience-with-the-mass-production-of-his-pottery/ |

**Line note:** Taste's mugs are new shapes (the genome changes the body, handle and foot). A factory wants 1,200+ for that. **300 only works with a small studio that slip-casts from a mould made from Taste's 3D print**, at studio prices (~$25–35 wholesale). Mugs are also food-contact items, so the glaze needs to be lead/cadmium safe — use the studio's tested glazes.

## Acetate sunglasses

| Fact | Value | Source |
|---|---|---|
| MOQ, custom acetate frames | 300 per model incl. 3 standard colours; special colours 300–500 per colour | https://eyewearbeyond.com/moq |
| Range across makers | 100–300 per model; another 450 | Global Sources / ChinaImportal guides (search summary) |
| Price, custom-logo acetate polarized (marketplace) | $23.90 at ≥300 (from $29.90 at 1–49) | Alibaba listing (search summary) |
| Price, another acetate model | $18–22 at MOQ 200 | Pietra Studio sourcing page (search summary) |
| Lead time | ~45–60 days | Global Sources listing (search summary) |

**Notes:** a new frame shape needs its own model at 300. Sunglasses have lens safety and UV rules to meet in each market (I didn't check what testing costs). Taste could vary colour and hinge hardware within one approved frame shape to pool reservations.

## Table lamps

| Fact | Value | Source |
|---|---|---|
| Designer table/floor lamps, small factory | $55–199, 4–10 pcs | https://www.alibaba.com/price-comparison/design-table-lamp-producer |
| Basic LED touch lamp | $8.50 at 500 pcs | https://www.alibaba.com/price-comparison/touch-table-lamp-producer |
| Custom moulds | tooling fees apply; viable from ~50–100 per model; 15–21 days | sourcing guide in the same search (supplier content) |

**Line note:** 150 is above the 50–100 low end because a lamp is an electrical product sold into homes. It needs a certified cord, switch and socket, and probably a listing such as UL or CE for the finished lamp. **I did not find a sourced certification cost; uncertain.** A run that can't absorb certification is not worth making.

## Watches (microbrand)

| Fact | Value | Source |
|---|---|---|
| Typical MOQ | 300–500 per model | Watch sourcing guides (search summary) |
| New case from scratch | 300 (Swiss Made) / 500 (Japanese movement) | same (search summary; not opened) |
| Example minimums | $8,500 / 50 units; $21,000 / 100; $24,000 / 300 | https://besseronwatch.blogspot.com/2026/03/understanding-low-moq-thresholds-in.html |
| Small-run premium vs 1,000 units | +38% at 50, +22% at 100, +9% at 300 | same (unsourced table on a single blog) |
| Water-resistance test | $800–1,200 per batch | same |

**My calculation:** $24,000 / 300 ≈ **$80 a watch**, so about **$24,000 committed** before the first one ships. That's the highest-risk first item.

## Chairs

| Fact | Value | Source |
|---|---|---|
| Dining chair MOQ | 20–100 pcs | https://chiuchiufurniture.com/blogs/chiu-blog/furniture-moq-for-custom-orders |
| Lounge chair / armchair MOQ | 2–20 pcs | same |
| Trial order, one Chinese chair maker | 100 units | Alibaba (search summary) |
| Unit price | **not found** | — |

**Notes:** no published price per design. Freight for a chair is a large share of its cost (volume, not weight), and returns are expensive. Sample and finish-matching costs fall on small orders.

---

## Recommendation: start with **the ring**

1. **The lowest commitment of any type.** US casters take 10–50 per design, some with no minimum, and there's no tooling. The first run costs roughly **$1,000–1,500 (my calculation)**, against **~$24,000 for watches**.
2. **The engine output is the manufacturing file.** Lost-wax casting starts from a 3D print. Taste's Blender ring is already a mesh, so the step from "imagined" to "made" is the shortest here. No other type gets that.
3. **Cheap to ship, no electrical or food-contact rules,** and small enough to hold stock in a drawer.
4. **The line is reachable.** 50 reservations is the lowest of any type, so the first drop has the best chance of making something real. That's the story the whole product needs.
5. **A maker market already exists** (Arcade, Stuller, Ross Metals), so "makers plug in" can be tested right away.

**Against it:** ring sizing splits demand; renders of rings are judged hard on metal realism; and jewellery is crowded. The second choice is **the mug, from a small slip-casting studio** (low risk and very photogenic, but studio pricing). Avoid watches and lamps for the first item.

**What it would take for the first ring (steps):** pick the item that crosses its line → export the mesh at each size → order a 3D-printed sample from a US caster (CAD/wax $100–250) → photograph it next to the render; if it doesn't look like the render, stop → take real deposits only after the sample passes → cast 50 → finish, plate, pack → ship. Ordering is still a mock in the prototype; real deposits need a payments provider and terms.
