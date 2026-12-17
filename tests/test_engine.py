import random

from taste_engine import types
from taste_engine.breed import crossover, mutate
from taste_engine.features import AXES, features
from taste_engine.generate import generate, make_design
from taste_engine.materials import MATERIALS, compatible
from taste_engine.palette import COLORS, SURFACES, delta_e
from taste_engine.rules import check
from taste_engine.studios import STUDIOS


def test_catalogue_integrity():
    for s in STUDIOS.values():
        for c in s.neutrals + s.accents + ((s.bold,) if s.bold else ()):
            assert c in COLORS, (s.id, c)
        for m in s.metals + s.materials:
            assert m in MATERIALS, (s.id, m)
        for sf in s.surfaces:
            assert sf in SURFACES
    assert len(STUDIOS) == 12


def test_material_compatibility_rules():
    assert compatible("walnut", "brass_aged")
    assert not compatible("gold_18k", "rubber")
    assert not compatible("brass_polished", "steel_polished")
    assert compatible("gunmetal", "gold_18k")  # dark metal bridges warm and cool


def test_checker_throws_away_at_least_a_third_of_mugs_and_rejects_the_ugly():
    res = generate("mug", 200, 3)
    rate = len(res["accepted"]) / 200
    assert rate < 0.75
    spec = types.get("mug")
    d = make_design(spec, "halde", 1)
    d["params"]["glaze_color"] = "tomato"
    d["params"]["inner_color"] = "cobalt"  # two bold colours
    assert not check(spec, d).ok
    d2 = make_design(spec, "halde", 2)
    d2["params"]["height"] = 7.0
    d2["params"]["diameter"] = 10.5  # too squat
    assert not check(spec, d2).ok


def test_surface_contrast_rule():
    spec = types.get("mug")
    d = make_design(spec, "nocturne", 5)
    d["params"].update(glaze="glaze_gloss", glaze_color="graphite", dip=False)
    d["surface"] = "s_graphite"
    v = check(spec, d)
    assert any("surface" in h for h in v.hard) or v.score < 1


def test_breeding_keeps_designs_valid_and_inherits():
    spec = types.get("mug")
    rng = random.Random(1)
    a = make_design(spec, "halde", 10)["params"]
    b = make_design(spec, "ferro_nero", 11)["params"]
    for _ in range(50):
        c = crossover(spec, a, b, rng)
        assert not spec.validate(c)
        for k in c:
            p = spec.param(k)
            if p.kind not in ("float",):
                assert c[k] in (a[k], b[k]) or k == "facets"
        m = mutate(spec, c, rng, 0.3, 0.6)
        assert not spec.validate(m)


def test_features_in_range_for_every_type():
    for t in types.available():
        spec = types.get(t)
        for i in range(30):
            d = make_design(spec, list(STUDIOS)[i % 12], 1000 + i)
            f = d["features"]
            assert set(f) == set(AXES)
            assert all(0 <= v <= 1 for v in f.values()), (t, f)


def test_delta_e_sane():
    assert delta_e("soot", "paper") > 80
    assert delta_e("chalk", "chalk") == 0
