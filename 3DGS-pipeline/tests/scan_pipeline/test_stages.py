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
        ("train_r1", "training", ()),
        ("eye_views", "training", ("reference",)),
        ("fixer", "training", ()),
        ("dataset_r2", "training", ()),
        ("train_r2", "training", ()),
        ("evaluate", "training", ()),
        ("round_choice", "training", ()),
        ("web_build", "version", ()),
        ("label_list", "version", ()),
        ("sam3", "version", ()),
        ("label_vote", "version", ()),
        ("objects", "version", ()),
        ("land", "version", ("reference",)),
        ("link_photos", "version", ()),
        ("object_review", "version", ()),
        ("levels", "version", ("reference",)),
        ("openings", "version", ()),
        ("judge_scene", "version", ()),
        ("refine_openings", "version", ()),
    ]


def test_every_stage_on_the_gpu_tells_what_to_check_when_it_fails() -> None:
    """GPU のソフトは、GPU が見えないときやメモリーが足りないときに、理由を書かずに終わる。"""
    silent = [stage.name for stage in STAGES if stage.uses_gpu and not stage.if_program_fails]
    assert silent == []
