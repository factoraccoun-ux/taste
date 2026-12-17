# Taste: prototype handoff

**This runs unattended.** Sam won't be there. Never stop to ask, wait or request sign-off, and treat this file as the approved design even if a skill or plugin wants a brainstorming step. Where something is open, pick the simplest good option, log it in `docs/DECISIONS.md` and keep going.

**Stay inside this cloud session.** Use only the shell, files, subagents, the installed Chrome and package registries. Built-in web search and fetch are fine for research. Don't use connectors, MCP servers, design tools, image or video generators, or any paid API. Don't create accounts, buy anything, send messages, post anything or publish anything publicly. Draft it all, ready for Sam to use.

## The idea

An endless feed of things that don't exist. Shoes, hats, bags, glasses, all imagined. You just scroll. It notices what you linger on, and the designs drift toward your taste. When enough people want the same thing, it gets made.

**Sam's thesis:** people enjoy window shopping and imagining their life with things more than buying them. Shopping agents that skip to checkout take away the best part. Taste is built around the best part.

**Where it goes,** from his earlier chats: feed, then a taste profile for every person, then people who spot hits early get paid, then makers plug in, then rooms, trips and homes. His worry is that a clothing brand alone is too small. So the taste profile is visible from day one.

## The problem that makes or breaks it

**Every item has to look real enough to want.** There's no image generator in this session, and Sam said he wants his own engine anyway. So build one.

- **The engine is a designer, not a filter.** Each product type is a Blender script with many controls: shape, proportion, material, colour, hardware, stitching, finish. A design is a set of values. That makes it possible to breed, mutate and steer designs.
- **Start with what renders beautifully:** sunglasses, rings, watches, handbags, caps, mugs, lamps and chairs. Sneakers once those are great. Clothes on a body are a slot for an image service later. Don't fake them.
- **Taste in the designs themselves.** Write rules like a design director would: limited palettes, proportion, one bold choice per item, materials that belong together. Add families with a point of view, as if from 12 imaginary studios.
- **Kill ugly things.** A checker rejects broken or boring designs before they reach the feed. Aim to throw away at least half.

## The taste model

- It learns from lingering, returning, zooming and skipping. No like button needed.
- Compare three simple approaches using simulated people with hidden tastes. Report how quickly each finds what they love, and whether it gets stuck showing one thing.
- Always leave room for surprise. Roughly one item in eight comes from outside what it thinks you like.
- **Your taste profile** is written in plain words a person would screenshot: "You like heavy things that look soft." Never creepy, and you can correct it.
- **It isn't a trap.** A natural end to each session, no tricks to keep you scrolling, and you can see, reset or export your data.

## Getting close to AAA with this stack

Be honest about what code can and can't do here. Code alone can reach a very high level on systems, interface, camera, light, motion, effects, sound design, pacing and polish. It can't reach it on hand-made characters, painted art, voice acting or sheer volume of content. So:

1. **Choose a style that code is good at.** The art direction below was picked for that. Don't attempt realistic people or detailed painted art.
2. **Build the real pipeline now**, so finished art drops in later without code changes.
3. **Make one slice superb** before making more of anything.

### The scaffolding

- [ ] **Art bible.** Before styling, write `docs/ART_BIBLE.md`: shapes, light, palette, materials, motion, type, camera and sound, with 5 things this must never look like. Include the default "vibe coded" look: purple gradients, glass cards, emoji icons, a centred column of rounded boxes.
- [ ] **Asset slots.** Every character, background, prop, sound and voice line loads by name from one manifest. Each slot has a good stand-in, a size and format, and checks that reject a bad file.
- [ ] **`docs/ART_NEEDED.md`.** The shopping list for Sam, most valuable first: what it is, the exact file name and format, where to drop it, and a ready-to-paste prompt for an image or 3D generator. Say how much better each one would make the product.
- [ ] **Direction system.** Camera moves, light changes, effects, sound and dialogue run on one timeline that designers edit as data. Moments can be skipped and replayed.
- [ ] **Character system.** States such as idle, listen, think, talk and react, blended smoothly, with blinking, breathing, looking at things and mouth movement from sound.
- [ ] **Sound system.** Synthesized stand-ins, separate volume for music, effects and voice, music that shifts with tension, and ducking under speech.
- [ ] **Tuning panel**, for development only: change timing, light and feel live, then save to a file.
- [ ] **Quality levels** for phones and laptops, plus reduced motion, captions, keyboard and screen reader support.

### The quality loop

- [ ] Pick the slice's five most important moments. For each, write what the player should feel.
- [ ] Capture each as a strip of frames. Have a fresh subagent critique it as a demanding art director who hasn't seen the code: first thing noticed, what looks cheap, what looks default, one fix. Do at least 6 rounds. Keep before and after in `preview/`.
- [ ] This machine has no graphics card, so frame rates here mean nothing. Use WebGL2, judge stills, and keep to budgets instead: under 150 draw calls, under 300,000 triangles, and under 5 MB before the first interaction. Log that real devices still need testing.

### Real 3D art with Blender

Blender installs here as a Python package and renders on the processor. It was tested on 17 December 2026 on a similar cloud machine: `uv venv --python 3.11 .blender && uv pip install --python .blender/bin/python bpy`, then run scripts with that Python. If that fails, try Python 3.13. A 720 px Cycles render at 64 samples with denoising took about 85 seconds on 2 cores.

- Model with scripts kept in `art/blender/`, so every asset can be changed and rebuilt. Use bevels, subdivision, good materials, soft area lights and a real lens. Look at every render and improve it.
- Export GLB for live 3D, and render stills, sprites and turntables for everything else. Pre-rendered frames often look far better than live 3D on a phone.
- Draft at low size and few samples. Run big batches in the background, at most 2 at once, and reuse what hasn't changed.
- Great for objects, rooms, stylised creatures and scenery. Still not good enough for appealing human or anime characters, so leave those as slots.

## Art direction

A quiet gallery at night. One object at a time, huge, beautifully lit, on a coloured surface that suits it. Almost no interface. The object is the interface.

**Signature moment:** you stop scrolling. The light shifts slightly, the object turns a few degrees, and a line appears: "312 people stopped here too."

In this prototype those people are simulated. Say so on screen, and never show invented numbers as real.

## Build

- [ ] **The engine:** at least 6 product types, with rendering, variations, breeding and the checker.
- [ ] **A launch collection:** 400 or more items that passed the checker, rendered in batches in the background. Two sizes each, and a short turn for the best 40.
- [ ] **The feed:** phone first, instant, with things loading before you reach them.
- [ ] **Steering:** the next batch of designs is bred from what you lingered on. Show it working from one real browser session.
- [ ] **Your taste:** the profile, its history, and a share card.
- [ ] **The drop:** items that cross the line, a weekly moment, and a page per item. Ordering is a mock, clearly marked.
- [ ] **Making it real:** `docs/business/MANUFACTURING.md`, with what it would take to make the first item, real minimum orders and costs from sources, and which product type to start with.
- [ ] **Too close to a real brand?** Write a checker and a review step for designs that resemble known products, and log its limits.

## Prototype is done when

- [ ] A browser test scrolls 200 items, builds a profile and reaches a drop, with no keys.
- [ ] Simulated people with different tastes end up with clearly different feeds, with the results shown.
- [ ] Fresh subagents shown 30 random feed items, told only "a shopping app", list which ones look fake and why. Repeat until few do.
- [ ] The feed's first 10 items have been through at least 8 rounds of the quality loop.

## The business, kept small for now

This is a prototype, so don't make ads, videos or a blog yet. Marketing made before the art is good would have to be thrown away. In `docs/business/`:

- [ ] `ONE_PAGER.md`: who it's for, what they do today, the one-sentence pitch, the main number to watch, and the strongest reason this fails.
- [ ] `MARKET.md`: real competitors found with web search, linked and dated, with what each does better.
- [ ] `ECONOMICS.csv`: what one active user costs and earns. Label every input as sourced or a guess.
- [ ] `TEST_PLAN.md`: how Sam can find out in one week, with 10 people, whether it's worth continuing.

No fake users, quotes or numbers anywhere.

In `ONE_PAGER.md`, answer Sam's own worry directly: how does this become more than a small clothing brand, and what would have to be true?

## How to run the work

**Foundation first, under an hour:** `CLAUDE.md` with these rules and "read docs/PROGRESS.md first", `docs/HANDOFF.md` as an unedited copy of this file, `docs/PROGRESS.md`, `docs/DECISIONS.md`, `docs/PASSES.md`, `docs/START_HERE.md`, the art bible, the project scaffold, tests and CI.

**Then, throughout:**

- Use up to 6 subagents at once on separate pieces, each in its own folder. One lead session merges and keeps it feeling like one product.
- Commit and push after every finished task. The machine can be reclaimed.
- Look at every screen you make. Compiling doesn't mean it looks right.
- Save key screenshots to `preview/` with a `preview/README.md` that shows them in order, so Sam can judge it on GitHub from his phone.
- Never weaken a test to pass it. Only report what you ran and saw.
- Every outside service has a mock and an `.env.example` entry. Nothing needs a real key to run.
- Check that every font, model, sound and library allows commercial use. List them in `docs/LICENSES.md`.
- If blocked or denied, log it and take the next task. After a restart, read `docs/PROGRESS.md` and continue.

**When a live AI is part of the product:** put it behind one server module with a mock. To test it for real, give fresh subagents only the production prompt and that turn's input, and have others play against them. Save the transcripts. Say in the notes that the final model may behave differently. Default models are `claude-sonnet-5-5` and `claude-haiku-5-5`, set in config. Confirm ids in Anthropic's docs.

## Improvement passes, until usage runs out

When the prototype is done, keep going with numbered passes in `docs/PASSES.md`. Each has a number, what was found, what changed and the evidence.

1. Pick the weakest part of the product right now, and say why.
2. Have a fresh subagent meet it cold in a real browser or as a first-time reader, with no background.
3. Fix the biggest problem, then check again that it's better.
4. Run all tests, commit and push.

Move between craft, use and reliability. Don't change things just to look busy. If a pass finds nothing worth fixing, log that and move on.

## Keep `docs/START_HERE.md` current

Usage can run out without warning, so update this from the first hour. It covers:

- What works, what doesn't and what's only mocked
- How to run it on a Mac, in copy-and-paste commands
- The five things to look at first
- Which keys or accounts turn on each real feature
- Decisions waiting for Sam, each with your stand-in choice
