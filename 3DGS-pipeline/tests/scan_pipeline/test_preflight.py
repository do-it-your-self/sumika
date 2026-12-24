"""流し始める前の確認。どのテストも、工程を 1 つも流さないうちに止まることを確かめる。"""

from dataclasses import replace

import pytest

from scan_pipeline.errors import NeedsPerson, PipelineError
from scan_pipeline.installed_tools import InstalledTools
from scan_pipeline.locations import ScanInputs
from scan_pipeline.workflow.acceptance import accept_result
from scan_pipeline.workflow.runner import run_stages
from scan_pipeline.workflow.stage import StageWork
from scan_processing.errors import ProcessingError
from tests.scan_pipeline.samples import SampleParams, SampleScan, link_folder

SHARED = {"version": "house/v2", "training": "house/v1/training"}


def test_stops_when_another_scan_ran_a_shared_stage_again(scan: SampleScan) -> None:
    scan.run()
    scan.run(**SHARED, rerun_from="train")
    with pytest.raises(NeedsPerson) as error:
        scan.run()
    assert scan.ran == []
    assert "accept で label を認めてください" in str(error.value)
    [_, *changes] = str(error.value).splitlines()
    assert changes == ["別のスキャン（house/v2）が、前の工程の train を流し直した"]
    assert scan.run(rerun_from="label") == ["label"]
    assert scan.run() == []


def test_stops_when_another_scan_did_not_finish_running_a_shared_stage_again(
    scan: SampleScan,
) -> None:
    scan.run()
    scan.failures["train"] = ProcessingError("途中で止まりました")
    with pytest.raises(ProcessingError):
        scan.run(**SHARED, rerun_from="train")
    with pytest.raises(NeedsPerson, match="別のスキャン（house/v2）が"):
        scan.run()
    assert scan.ran == []


def test_a_stage_of_this_scan_that_ran_again_does_not_need_a_person(scan: SampleScan) -> None:
    scan.run()
    scan.failures["label"] = ProcessingError("途中で止まりました")
    with pytest.raises(ProcessingError):
        scan.run(rerun_from="locate")
    assert scan.run() == ["label"]


@pytest.mark.parametrize("name", ["locate", "label"])
def test_the_rest_of_a_rerun_uses_the_new_settings_without_asking(
    scan: SampleScan, name: str
) -> None:
    """choose だけを流し直した所で止まった。どのみち作り直す結果なので、設定の違いは聞かない。"""
    text = f"[stages.{name}]\nsize = 2"
    scan.run()
    run_stages(scan.stages[:1], scan.settings(text), None, "choose")
    assert scan.run(text) == ["locate", "train", "label"]


def test_shows_what_another_scan_changed_when_it_ran_a_shared_stage_again(
    scan: SampleScan,
) -> None:
    scan.run()
    scan.run("[stages.train]\nsize = 2", **SHARED, rerun_from="train")
    accept_result(scan.stages, scan.settings(), "train")
    with pytest.raises(NeedsPerson, match=r"を流し直した（stages.train.size: 1 → 2）"):
        scan.run()


def test_finds_a_link_in_the_place_of_the_result_of_a_later_stage(scan: SampleScan) -> None:
    scan.run()
    result = scan.work_dir / "house" / "v1" / "label.txt"
    result.unlink()
    link_folder(result, scan.video.parent)
    with pytest.raises(PipelineError, match="label.txt は、別の場所へのリンクなので"):
        scan.run(rerun_from="choose")
    assert scan.ran == []


@pytest.mark.parametrize(
    "placed", ["label.txt", "label.txt/memo.txt"], ids=["ファイル", "中身のあるフォルダー"]
)
def test_finds_what_someone_placed_for_a_later_stage(scan: SampleScan, placed: str) -> None:
    path = scan.work_dir / "house" / "v1" / placed
    path.parent.mkdir(parents=True)
    path.write_text("自分のファイル", encoding="utf-8")
    with pytest.raises(PipelineError, match="label（label の工程）を流す前からあります"):
        scan.run()
    assert scan.ran == []


def test_finds_a_missing_input_of_a_later_stage(scan: SampleScan) -> None:
    scan.stages[2] = replace(scan.stages[2], inputs=("reference",))
    with pytest.raises(PipelineError, match="reference がありません"):
        scan.run()
    assert scan.ran == []


def test_finds_an_input_that_a_later_stage_cannot_use(scan: SampleScan) -> None:
    def refuse(inputs: ScanInputs, params: SampleParams) -> None:
        raise ProcessingError(f"size が {params.size} だと、{inputs.video.name} は使えません")

    scan.stages[2] = replace(scan.stages[2], check_inputs=refuse)
    with pytest.raises(ProcessingError, match="size が 3 だと、walk.mov は使えません"):
        scan.run("[stages.train]\nsize = 3")
    assert scan.ran == []


def test_finds_missing_software_of_a_later_stage(scan: SampleScan) -> None:
    scan.stages[2] = replace(scan.stages[2], tools=("brush",))
    with pytest.raises(PipelineError, match="brush が入っていません"):
        run_stages(scan.stages, scan.settings(), InstalledTools(scan.work_dir))
    assert scan.ran == []


def test_finds_that_a_later_stage_has_no_model_to_ask(scan: SampleScan) -> None:
    with pytest.raises(PipelineError, match="keep_opening を claude に任せるので"):
        scan.run('[judges]\nkeep_opening = "claude"')
    assert scan.ran == []


def test_an_empty_folder_that_was_there_before_the_first_run_is_used(scan: SampleScan) -> None:
    photos = scan.work_dir / "house" / "cameras-1" / "photos"
    photos.mkdir(parents=True)

    def make_photos(_work: StageWork) -> str:
        photos.mkdir()
        return "写真を書きました"

    scan.stages[1] = replace(scan.stages[1], outputs=("photos",), run=make_photos)
    assert scan.run() == ["choose", "train", "label"]
