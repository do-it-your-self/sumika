import pytest

from scan_pipeline.errors import NeedsPerson, PipelineError
from scan_pipeline.workflow.acceptance import accept_result
from scan_pipeline.workflow.run_lock import hold_folders
from scan_pipeline.workflow.runner import run_stages
from scan_processing.errors import ProcessingError
from tests.scan_pipeline.samples import SampleScan

SHARED = {"version": "house/v2", "training": "house/v1/training"}

BIGGER = "[stages.locate]\nsize = 2"
BIGGEST = "[stages.locate]\nsize = 3"


def test_an_accepted_result_is_used_as_it_is(scan: SampleScan) -> None:
    scan.run()
    made = scan.runs_of("cameras-1")[-1]
    changes = accept_result(scan.stages, scan.settings(BIGGER), "locate")
    assert changes == ("stages.locate.size: 1 → 2",)
    assert scan.run(BIGGER) == []
    assert (scan.work_dir / "house" / "cameras-1" / "locate.txt").read_text() == "1"
    # 結果を作ったときの設定も、記録に残る
    accepted = scan.runs_of("cameras-1")[-1]
    assert accepted.model_copy(update={"accepted": ()}) == made
    assert [each.params["stages"] for each in accepted.accepted] == [{"locate": {"size": 2}}]


def test_every_setting_that_was_accepted_can_be_used(scan: SampleScan) -> None:
    scan.run()
    for text in (BIGGER, BIGGEST):
        accept_result(scan.stages, scan.settings(text), "locate")
    # もとの設定で同じフォルダーを使う、ほかのスキャンも止めない
    assert [scan.run(text) for text in ("", BIGGER, BIGGEST)] == [[], [], []]


def test_another_change_is_shown_against_how_the_result_was_made(scan: SampleScan) -> None:
    scan.run()
    accept_result(scan.stages, scan.settings(BIGGER), "locate")
    with pytest.raises(NeedsPerson, match="stages.locate.size: 1 → 3"):
        scan.run(BIGGEST)


def test_accepts_that_another_scan_ran_the_stage_before_it_again(scan: SampleScan) -> None:
    scan.run()
    scan.run(**SHARED, rerun_from="train")
    accept_result(scan.stages, scan.settings(), "label")
    assert scan.run() == []


def test_the_scan_that_accepted_a_shared_result_uses_it(scan: SampleScan) -> None:
    scan.run()
    scan.run(**SHARED)
    run_stages(scan.stages[:2], scan.settings(), None, "locate")
    accept_result(scan.stages, scan.settings(**SHARED), "train")
    assert scan.run(**SHARED) == []


def test_what_was_accepted_for_another_scan_does_not_count(scan: SampleScan) -> None:
    """v3 が locate だけを流し直した所で止まり、train の今の結果を、v1 だけが認める。"""
    scan.run()
    scan.run(**SHARED)
    another = {"version": "house/v3", "training": "house/v1/training"}
    run_stages(scan.stages[:2], scan.settings(**another), None, "locate")
    accept_result(scan.stages, scan.settings(), "train")
    assert scan.run() == []
    with pytest.raises(NeedsPerson, match="別のスキャン（house/v3）が、前の工程の locate を"):
        scan.run(**SHARED)
    # 自分で流し直したあとの古い結果は、ほかのスキャンが認めても、聞かずに作り直す
    assert scan.run(**another) == ["train", "label"]


def test_a_result_is_accepted_only_until_the_stage_before_it_runs_again(scan: SampleScan) -> None:
    scan.run()
    run_stages(scan.stages[:2], scan.settings(**SHARED), None, "locate")
    accept_result(scan.stages, scan.settings(), "train")
    run_stages(scan.stages[:2], scan.settings(**SHARED), None, "locate")
    with pytest.raises(NeedsPerson, match="別のスキャン（house/v2）が、前の工程の locate を"):
        scan.run()


def test_refuses_a_stage_without_a_change(scan: SampleScan) -> None:
    scan.run()
    with pytest.raises(PipelineError, match="認める変更がありません（今の状態は「済み」です）"):
        accept_result(scan.stages, scan.settings(), "locate")


def test_refuses_while_another_run_uses_a_folder(scan: SampleScan) -> None:
    scan.run()
    settings = scan.settings(BIGGER)
    with hold_folders([settings.folders.cameras]), pytest.raises(PipelineError, match="ほかで"):
        accept_result(scan.stages, settings, "locate")


def test_refuses_when_another_scan_has_not_finished_the_stage_before_it(scan: SampleScan) -> None:
    scan.run()
    scan.failures["train"] = ProcessingError("だめでした")
    with pytest.raises(ProcessingError):
        scan.run(**SHARED, rerun_from="train")
    with pytest.raises(PipelineError, match="前の train がまだ済んでいないので"):
        accept_result(scan.stages, scan.settings(), "label")


@pytest.mark.parametrize("name", ["train", "label"])
def test_refuses_when_this_scan_ran_an_earlier_stage_again(scan: SampleScan, name: str) -> None:
    """設定も変わっていると、認めれば済むように見える。"""
    text = f"[stages.{name}]\nsize = 2"
    scan.run()
    run_stages(scan.stages[:2], scan.settings(text), None, "locate")
    with pytest.raises(PipelineError, match="今の状態は「古い」です"):
        accept_result(scan.stages, scan.settings(text), name)
