# The slice: five moments

The slice is the feed's opening: the first ten objects and everything that happens around them. These five moments matter most. Each is a timeline in `web/src/direction/moments.json` (except arrival, which is layout + the `first` cue).

| # | Moment | What the person should feel | Timeline |
|---|---|---|---|
| 1 | **Arrival** — the first object, huge, in the dark, with one quiet line | Hushed. "This is a place, not an app." Expensive without trying. | `first` |
| 2 | **The stop** — you stop scrolling; the light warms and shifts, the object turns a few degrees, a line: "312 people stopped here too" | Noticed, gently. Not alone in wanting it. A small private thrill. | `stop` |
| 3 | **Closer** — you open the object: the photograph large, the wall label, the line it needs to cross | Desire with permission to take your time. Curiosity about who made it. | item page |
| 4 | **Recognition** — your taste in plain words | "That's me." Slightly flattered, never watched. In control (Not me, reset, export). | `profile` |
| 5 | **The close / the drop** — the room for tonight ends; something crosses the line | Satisfied, not cut off. Anticipation for Sunday. | `end`, `drop` |

Capture: `node web/scripts/capture.cjs <round>` writes frame strips to `preview/loop/round-<n>/`.
