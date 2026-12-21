# Taste model: three approaches, simulated people

**These are simulated people, not real ones.** Every number here comes from `sim/run.ts` (`cd web && npm run sim`). Results file: `sim/results.json`. Run on 1512 items (synthetic (sim/catalogue.ts): the rendered collection wasn't finished when this ran; re-run with `npm run sim -- --catalogue ../web/public/catalogue.json`).

## Setup

- 7 named personas with hidden tastes (heavy_soft, night_jeweller, workshop, instrument, pop, pale_minimal, brass_warm) plus 4 random personas per seed, 24 seeds, 200 items per run.
- Each simulated person has a hidden weight per perceptual axis, type preferences and noise. Their dwell time, skips, returns and opens come from their hidden utility. Nobody presses like.
- A "love" is an item in that person's top 5% of the catalogue.
- All three approaches serve about one item in eight from outside what they think you like (`explore`).

| Approach | How it works |
|---|---|
| **drift** | Content-based preference vector over the 10 axes plus type/studio affinities, decaying |
| **bandit** | Thompson sampling over type × studio clusters |
| **breed** | Keeps an elite of what held you, breeds child targets in feature space (crossover + mutation), serves the nearest designs. In the live app the server also renders the bred children |
| random | Baseline |

## Results

| Approach | Items to first love (median) | Found a love by item 25 | Love rate items 1–50 | Love rate items 151–200 | Top cluster share, last 50 | Top type share, last 50 | Diversity, last 50 | Distance between people's feeds | Item overlap between people | Explore share |
|---|---|---|---|---|---|---|---|---|---|---|
| drift | 8 | 87.1% | 40.1% | 15.1% | 13.8% | 23.6% | 0.76 | 0.693 | 2.5% | 14.2% |
| bandit | 11 | 86.0% | 17.0% | 19.6% | 12.1% | 25.9% | 0.90 | 0.521 | 2.9% | 14.5% |
| breed | 15 | 65.9% | 17.4% | 21.0% | 19.1% | 29.5% | 0.72 | 0.689 | 2.2% | 14.1% |
| random | 16 | 68.2% | 4.9% | 4.7% | 5.3% | 18.4% | 0.99 | 0.021 | 3.5% | 100.0% |

Late love rate by persona (items 151–200):

| Persona | drift | bandit | breed | random |
|---|---|---|---|---|
| heavy_soft | 15.0% | 18.1% | 17.0% | 4.6% |
| night_jeweller | 19.3% | 20.6% | 17.0% | 5.0% |
| workshop | 16.8% | 17.9% | 20.2% | 4.3% |
| instrument | 11.8% | 19.3% | 27.5% | 4.8% |
| pop | 4.4% | 28.3% | 33.1% | 5.2% |
| pale_minimal | 13.5% | 22.5% | 29.3% | 5.6% |
| brass_warm | 18.6% | 9.6% | 13.6% | 4.3% |

## What it says

1. **How quickly each finds what you love.** Drift is fastest: median first love at item 8, 87.1% of people find one within 25 items, and 40.1% of its first 50 items are loves (random: 4.9%). Breed is slowest to start (median item 15).
2. **Whether it keeps finding them.** Drift burns through your loves early and its late love rate falls to 15.1%. Breed keeps finding new ones and has the best late rate (21.0%), then bandit (19.6%).
3. **Whether it gets stuck.** None of them collapse onto one thing: the most common type × studio cluster is 12.1%–19.1% of the last 50 items. Breed is the narrowest (top type 29.5% of the last 50), bandit the broadest.
4. **Different people, different feeds.** Yes, clearly. Shown items overlap only 2.2%–2.9% between different simulated people for the learning approaches, and their feed centres sit 0.69–0.52 apart in feature space, against 0.021 for random.

## Recommendation

Use **breed** in the app (the default in `web/src/feed/ranker-adapter.ts`): it is the approach that keeps finding new loves after the first session, and it is the one that steers the engine to make new designs. Its weak start is the thing to fix next: the obvious improvement is to run drift for the first ~20 items and hand over to breed. Two unit tests in `web/src/taste/rankers.test.ts` currently fail because bandit and breed don't move far enough toward a single strong taste within 150 items in that test's scenario. They are left failing, not loosened.

## What the profile said (breed, seed 1)

- **breed / heavy_soft**: You like heavy things that look soft. Plain, everyday, honest things. Mugs and chairs hold you longest. You stop for oak and pale ash. You keep stopping at Halde.
- **breed / night_jeweller**: Fine detail on precious things. Dark things that catch the light. Rings and watches hold you longest. You stop for linen and silver. You keep stopping at Nocturne.
- **breed / workshop**: Old things with the mark of a hand. Warm colours, mostly. Mugs hold you longest.
- **breed / instrument**: Machined and new. Instruments, not ornaments. You like dark things. Sneakers and caps hold you longest. You stop for nylon and aluminium. You keep stopping at Signal Works.
- **breed / pop**: One bright colour on a lot of cream. Plain, everyday, honest things. Mugs and sneakers hold you longest. You stop for brass and corduroy. You keep stopping at Sunday Pop.
- **breed / pale_minimal**: Light and pale, almost nothing there. Plain, with nothing added. Rings hold you longest. You stop for pale ash and gold. You keep stopping at Sunday Pop.
- **breed / brass_warm**: You like a surface that catches the light. Lamps, not so much. You stop for brass and leather.

## Limits

- Simulated people behave the way the simulation says. Real people get bored, have moods, and scroll differently on a bus.
- The catalogue here is synthetic; the real collection is smaller (about 460), so loves run out sooner.
- No real person has used this yet. The one-week test in `docs/business/TEST_PLAN.md` is the real check.
