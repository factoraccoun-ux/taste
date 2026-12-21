# Improvement passes

Each pass: number, weakest part and why, what a cold reviewer found, what changed, evidence (test output, screenshot paths). Passes start once every "Prototype is done when" item passes.

(none yet)

## Quality loop and fake-test log (pre-passes; prototype not yet done)

| Round | What | Finding | Change | Evidence |
|---|---|---|---|---|
| QL1 | Fresh art-director subagent, 5 moments | 5/10. Seams top and bottom, social-proof line jammed in the seam, "237 of 150 needed" broken copy, template chrome | Mirror-extended photo edges, line moved to wall-label position, names 38–52 px, honest line copy, full-width reserve, full-bleed numbered drop, quiet captions | `preview/loop/round-1/` → `round-2/` |
| QL2 | Fresh art-director subagent | 5/10. Light shift clips to white, line unreadable on pale floors, brown band behind title, hard edge on item photo, floors look default | Highlight-safe relight (+0.4 EV max, soft shoulder), dark floor scrim behind type, stronger line contrast, faded hero edge | `preview/loop/round-2/` |
| F1 | Fresh subagent shown 30 random items, told "a shopping app" | **14/30 look fake.** Rigid lamp cords (6), hovering watches with blank dials (3), lopsided armchair backs (3), broken glasses rims (1), blob ring head (1) | Lamp cord rerouted along the floor in a loose S; lamps queued for re-render. Watches and chair backs still open | `preview/fake_test_r1_*.png` |
