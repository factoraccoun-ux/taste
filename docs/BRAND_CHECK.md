# Too close to a real brand?

`engine/taste_engine/brandcheck.py` compares every design against signatures of well-known products (aviator and trapezoid acetate sunglasses, octagonal and dive watches, rectangular dress watches, interlocked and six-prong rings, mushroom and sprung-arm lamps, cantilever, lounge and wishbone chairs). A design that matches enough traits goes into `art/brand_review.json` with status `needs_review`, and `art/pipeline.py` keeps it out of the feed until a person sets its status to `cleared` (or deletes it).

Run: `PYTHONPATH=engine .blender/bin/python -m taste_engine.brandcheck art/designs/_collection.json`

Last run (2026-12-21): **13 of 462** launch designs held for review — 6 aviator-like sunglasses, 4 watches (octagon or dive language), 2 mushroom lamps, 1 cantilever chair. Tests: `tests/test_brandcheck.py`.

## Review step

1. Open the flagged design's render next to the named reference.
2. If a reasonable shopper could mistake one for the other, or it copies a protected signature element, delete or mutate it.
3. Otherwise set `"status": "cleared"` with your initials and the date.

## Limits

- It only knows the 12 signatures written in code. Unknown famous designs pass silently.
- It reads parameters, not pixels: two designs can look alike through a combination no rule describes.
- The engine never draws logos or wordmarks, so trade-mark copying through text isn't checked.
- Thresholds are judgement, not law. A pass is not a design-rights or trade-dress clearance; anything heading to a factory needs a proper search (EUIPO DesignView, USPTO design patents) by a person.
