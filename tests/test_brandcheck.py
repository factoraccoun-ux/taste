from taste_engine import brandcheck, types
from taste_engine.generate import make_design


def test_flags_an_aviator_clone_and_passes_an_unrelated_design():
    spec = types.get("sunglasses")
    d = make_design(spec, "lido", 77)
    d["params"].update(lens_shape="aviator", bridge="double_bar", frame_material="gold_18k", lens_color="olive", rim=1.0)
    hits = brandcheck.check(d)
    assert hits and hits[0]["signature"] == "aviator_classic"
    d["params"].update(lens_shape="hexagon", bridge="keyhole", frame_material="acetate")
    assert not brandcheck.check(d)


def test_review_queue_only_lists_matches():
    spec = types.get("mug")
    assert brandcheck.review_queue([make_design(spec, "halde", i) for i in range(20)]) == []
