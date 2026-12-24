from scan_pipeline.stages import STAGES


def test_the_stages_run_in_this_order() -> None:
    """どの工程が、どの入力の差し替えに気づくかも並べる。"""
    assert [(stage.name, stage.folder, stage.inputs) for stage in STAGES] == [
        ("frames_score", "frames", ("video",)),
        ("frames_extract", "frames", ("video",)),
        ("colmap_match", "cameras", ()),
        ("colmap_map", "cameras", ()),
        ("align_reference", "cameras", ("reference",)),
        ("repair_register", "cameras", ("reference",)),
        ("repair_move", "cameras", ("reference",)),
        ("repair_trim", "cameras", ("reference",)),
        ("alignment_gate", "cameras", ()),
        ("prep_dataset", "cameras", ()),
    ]
