import random, sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "server"))


def test_mock_writer_is_safe_and_short():
    import ai
    w = ai.MockWriter()
    t = w.curator_note(["You like heavy things that look soft.", "Warm colours, mostly."], ["Low Moon Cup"])
    assert len(t.split()) < 60 and "!" not in t
    assert ai.writer().name == "mock"


def test_breed_children_pass_checker():
    import app
    from taste_engine.generate import generate
    res = generate("mug", 60, 11)
    parents = res["accepted"][:3]
    kids, log = app.breed_children(parents, [3, 2, 1], 3, random.Random(5))
    assert kids, log
    for k in kids:
        assert k["check"]["ok"]
        assert set(k["parents"]) <= {p["id"] for p in parents}
        assert k["generation"] == 1
