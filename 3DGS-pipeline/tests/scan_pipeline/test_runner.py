from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path

import anthropic
import pytest

from scan_pipeline.decisions.desk import mark_material
from scan_pipeline.decisions.point import Judge
from scan_pipeline.errors import NeedsPerson, PipelineError
from scan_pipeline.records import ApiCall, RunStatus, api_calls, decisions, stage_runs
from scan_pipeline.workflow import runner
from scan_pipeline.workflow.run_lock import hold_folders, is_held
from scan_pipeline.workflow.stage import StageWork
from scan_processing.errors import ProcessingError, ProgramFailed
from tests.scan_pipeline.fake_claude import FakeClaude
from tests.scan_pipeline.samples import (
    KEEP_OPENING,
    LAND_RANGE,
    MODEL,
    Opening,
    SampleScan,
    link_folder,
)

ALL = ["choose", "locate", "train", "label"]


def interrupt() -> None:
    raise KeyboardInterrupt


ANSWER = '[judges]\nkeep_opening = "human"\n[answers.keep_opening]\nkeep = true'


def test_runs_every_stage_in_order(scan: SampleScan) -> None:
    assert scan.run() == ALL
    house = scan.work_dir / "house"
    assert (house / "frames" / "choose.txt").exists()
    assert (house / "v1" / "training" / "train.txt").exists()


def test_a_finished_stage_is_not_run_again(scan: SampleScan) -> None:
    scan.run()
    assert scan.run() == []


def test_continues_from_the_stage_that_failed(scan: SampleScan) -> None:
    scan.failures["train"] = ProcessingError("メモリーが足りません")
    with pytest.raises(ProcessingError):
        scan.run()
    assert scan.ran == ["choose", "locate", "train"]
    assert scan.run() == ["train", "label"]


def test_records_the_start_and_the_end_of_a_run(scan: SampleScan) -> None:
    before = datetime.now(UTC)
    scan.run("[stages.locate]\nsize = 5")
    [started, cleared, finished] = scan.runs_of("cameras-1")
    assert (started.stage, started.status, started.message) == ("locate", RunStatus.RUNNING, None)
    assert (started.scan, started.cleared) == ("house/v1", False)
    assert cleared == started.model_copy(update={"cleared": True})
    assert started.finished_at is None
    assert started.params["stages"] == {"locate": {"size": 5}}
    assert started.params["folders"] == {"frames": "house/frames"}
    assert started.based_on == scan.runs_of("frames")[-1].id
    assert (finished.status, finished.message) == (RunStatus.DONE, "locate の結果")
    assert before <= started.started_at <= finished.finished_at
    changed = {"status", "message", "finished_at"}
    assert finished.model_dump(exclude=changed) == cleared.model_dump(exclude=changed)


@pytest.mark.parametrize(
    ("error", "status", "message"),
    [
        (NeedsPerson("範囲を決めてください"), RunStatus.STOPPED, "範囲を決めてください"),
        (PipelineError("動画がありません"), RunStatus.FAILED, "動画がありません"),
        (ProcessingError("写真が足りません"), RunStatus.FAILED, "写真が足りません"),
        (ProgramFailed("ffmpeg が失敗しました"), RunStatus.FAILED, "ffmpeg が失敗しました"),
        (KeyError("size"), RunStatus.FAILED, "KeyError: 'size'"),
        (KeyboardInterrupt(), RunStatus.FAILED, "途中で止められました"),
    ],
)
def test_records_why_a_stage_stopped(
    scan: SampleScan, error: BaseException, status: RunStatus, message: str
) -> None:
    scan.failures["locate"] = error
    with pytest.raises(type(error)):
        scan.run()
    last_run = scan.runs_of("cameras-1")[-1]
    assert (last_run.status, last_run.message) == (status, message)
    assert last_run.finished_at is not None
    assert scan.run() == ["locate", "train", "label"]


@pytest.mark.parametrize(
    ("error", "message"),
    [
        (ProgramFailed("colmap が失敗しました"), "colmap が失敗しました\nGPU を確かめてください"),
        (ProcessingError("写真が足りません"), "写真が足りません"),
    ],
)
def test_tells_what_to_check_when_a_program_failed(
    scan: SampleScan, error: ProcessingError, message: str
) -> None:
    scan.stages[1] = replace(scan.stages[1], if_program_fails="GPU を確かめてください")
    scan.failures["locate"] = error
    with pytest.raises(type(error)) as raised:
        scan.run()
    assert str(raised.value) == message
    assert scan.runs_of("cameras-1")[-1].message == message


def test_a_run_that_was_cut_off_is_run_again(scan: SampleScan) -> None:
    scan.run()
    # 終わりの記録を書く前に、処理ごと落ちた形にする
    records = scan.work_dir / "house" / "cameras-1" / "records" / "stage_runs.jsonl"
    records.write_text(records.read_text(encoding="utf-8").splitlines()[0] + "\n", encoding="utf-8")
    assert scan.run() == ["locate", "train", "label"]


def test_a_missing_output_is_made_again_with_the_stages_after_it(scan: SampleScan) -> None:
    scan.run()
    (scan.work_dir / "house" / "cameras-1" / "locate.txt").unlink()
    assert scan.run() == ["locate", "train", "label"]


def test_stops_when_a_setting_of_a_finished_stage_changed(scan: SampleScan) -> None:
    scan.run()
    with pytest.raises(NeedsPerson) as error:
        scan.run("[stages.locate]\nsize = 2")
    message = str(error.value)
    assert "locate（locate の工程）が済んだあとで、結果を左右するものが変わっています" in message
    assert "--rerun-from locate" in message
    assert "accept で locate を認めてください" in message
    assert message.splitlines()[1:] == ["stages.locate.size: 1 → 2"]
    assert scan.ran == []
    assert (scan.work_dir / "house" / "cameras-1" / "locate.txt").read_text() == "1"


@pytest.mark.parametrize(
    ("before", "after", "changes"),
    [
        (
            "",
            ANSWER,
            ["answers.keep_opening.keep: なし → True", "judges.keep_opening: rule → human"],
        ),
        (
            ANSWER,
            "",
            ["answers.keep_opening.keep: True → なし", "judges.keep_opening: human → rule"],
        ),
    ],
)
def test_a_judge_that_changed_counts_as_a_changed_setting(
    scan: SampleScan, before: str, after: str, changes: list[str]
) -> None:
    scan.run(before)
    with pytest.raises(NeedsPerson) as error:
        scan.run(after)
    assert str(error.value).splitlines()[1:] == changes


def test_a_video_that_was_replaced_counts_as_a_changed_setting(scan: SampleScan) -> None:
    scan.run()
    scan.video.write_bytes(b"another video")
    with pytest.raises(NeedsPerson) as error:
        scan.run()
    assert str(error.value).splitlines()[1:] == ["input_contents.video: 5 → 13"]


def test_a_reference_whose_poses_were_corrected_counts_as_a_changed_setting(
    scan: SampleScan,
) -> None:
    poses = scan.work_dir / "house" / "reference" / "sparse" / "0" / "images.bin"
    poses.parent.mkdir(parents=True)
    poses.write_bytes(b"x=1.0")
    scan.stages[1] = replace(scan.stages[1], inputs=("reference",))
    scan.run()
    poses.write_bytes(b"x=1.1")
    with pytest.raises(NeedsPerson, match="--rerun-from locate") as error:
        scan.run()
    [change] = str(error.value).splitlines()[1:]
    assert change.startswith("input_contents.reference.sparse/0: ")
    poses.write_bytes(b"x=1.0")
    assert scan.run() == []


def test_a_finished_stage_does_not_need_its_video_any_more(scan: SampleScan) -> None:
    scan.run()
    scan.video.unlink()
    assert scan.run() == []


def test_a_rerun_without_the_video_does_not_remove_the_earlier_result(scan: SampleScan) -> None:
    scan.run()
    scan.video.unlink()
    with pytest.raises(PipelineError, match=r"walk.mov がありません。.*\[inputs\]"):
        scan.run(rerun_from="choose")
    assert (scan.work_dir / "house" / "frames" / "choose.txt").exists()
    assert scan.run() == []


def test_an_input_that_was_lost_while_running_does_not_remove_the_earlier_result(
    scan: SampleScan,
) -> None:
    reference = scan.work_dir / "house" / "reference"
    reference.mkdir()
    choose = scan.stages[0]
    scan.stages[1] = replace(scan.stages[1], inputs=("reference",))
    scan.run()

    def lose_the_reference(work: StageWork) -> str:
        reference.rmdir()
        return choose.run(work)

    scan.stages[0] = replace(choose, run=lose_the_reference)
    with pytest.raises(PipelineError, match="reference がありません"):
        scan.run(rerun_from="choose")
    assert scan.ran == ["choose"]
    assert (scan.work_dir / "house" / "cameras-1" / "locate.txt").exists()
    # 残っている結果は古いので、入力が戻れば作り直す
    reference.mkdir()
    assert scan.run() == ALL[1:]


def test_a_changed_setting_of_an_unfinished_stage_is_just_used(scan: SampleScan) -> None:
    scan.failures["locate"] = ProcessingError("だめでした")
    with pytest.raises(ProcessingError):
        scan.run()
    assert scan.run("[stages.locate]\nsize = 2") == ["locate", "train", "label"]


def test_rerun_from_runs_that_stage_and_the_ones_after_it(scan: SampleScan) -> None:
    scan.run()
    assert scan.run("[stages.locate]\nsize = 2", rerun_from="locate") == ALL[1:]
    assert (scan.work_dir / "house" / "cameras-1" / "locate.txt").read_text() == "2"
    assert scan.run("[stages.locate]\nsize = 2") == []


def test_rerun_from_uses_the_new_settings_of_all_the_stages_after_it(scan: SampleScan) -> None:
    scan.run()
    text = "[stages.locate]\nsize = 2\n[stages.label]\nsize = 3"
    assert scan.run(text, rerun_from="locate") == ALL[1:]
    assert (scan.work_dir / "house" / "v1" / "label.txt").read_text() == "3"


def test_a_new_stage_makes_the_ones_after_it_run_again(scan: SampleScan) -> None:
    new = scan.stages.pop(1)
    scan.run()
    scan.stages.insert(1, new)
    assert scan.run() == ["locate", "train", "label"]


def test_an_earlier_result_does_not_stay_when_the_stage_fails(scan: SampleScan) -> None:
    scan.run()
    scan.failures["locate"] = ProcessingError("計算できません")
    with pytest.raises(ProcessingError):
        scan.run(rerun_from="locate")
    assert not (scan.work_dir / "house" / "cameras-1" / "locate.txt").exists()
    assert scan.run() == ALL[1:]


def test_a_file_that_was_there_before_the_first_run_is_not_removed(scan: SampleScan) -> None:
    placed = scan.work_dir / "house" / "cameras-1" / "locate.txt"
    placed.parent.mkdir(parents=True)
    placed.write_text("使う人のファイル", encoding="utf-8")
    # 断ったことを、流したことに数えない。もう一度流しても消さない
    for _ in range(2):
        with pytest.raises(PipelineError, match="locate.txt が、locate（locate の工程）を流す前"):
            scan.run()
    assert placed.read_text(encoding="utf-8") == "使う人のファイル"


def test_a_rerun_that_cannot_remove_the_earlier_result_is_not_taken_for_finished(
    scan: SampleScan, monkeypatch: pytest.MonkeyPatch
) -> None:
    def refuse(path: Path, missing_ok: bool = False) -> None:
        raise PermissionError(13, "使用中です", str(path))

    scan.run()
    with monkeypatch.context() as patch:
        patch.setattr(Path, "unlink", refuse)
        with pytest.raises(PipelineError, match="locate.txt を消せません。ほかのソフトで開いて"):
            scan.run(rerun_from="locate")
    assert scan.runs_of("cameras-1")[-1].status is RunStatus.FAILED
    assert scan.run() == ALL[1:]


def test_a_rerun_does_not_remove_files_through_a_link(scan: SampleScan) -> None:
    scan.run()
    elsewhere = scan.work_dir / "elsewhere"
    elsewhere.mkdir()
    kept = elsewhere / "kept.txt"
    kept.write_text("別の場所のファイル", encoding="utf-8")
    result = scan.work_dir / "house" / "cameras-1" / "locate.txt"
    result.unlink()
    link_folder(result, elsewhere)
    with pytest.raises(PipelineError, match="locate.txt は、別の場所へのリンクなので消せません"):
        scan.run(rerun_from="locate")
    assert kept.exists()


def test_rerun_from_does_not_skip_an_unfinished_stage_before_it(scan: SampleScan) -> None:
    assert scan.run(rerun_from="train") == ALL


def test_an_interrupted_rerun_continues_without_the_option(scan: SampleScan) -> None:
    scan.run()
    scan.failures["train"] = KeyboardInterrupt()
    with pytest.raises(KeyboardInterrupt):
        scan.run(rerun_from="locate")
    assert scan.run() == ["train", "label"]


def test_another_version_uses_the_finished_stages_it_shares(scan: SampleScan) -> None:
    scan.run()
    shared = {"version": "house/v2", "training": "house/v1/training"}
    assert scan.run(**shared) == ["label"]


def write_as_an_earlier_version(scan: SampleScan, folder: str) -> None:
    """どのスキャンが流したかを書かず、入力の中身を別の名前で書いていたころの記録に変える。"""
    path = scan.work_dir / "house" / folder / "records" / "stage_runs.jsonl"
    text = path.read_text(encoding="utf-8")
    assert '"scan":"house/v1",' in text
    text = text.replace('"scan":"house/v1",', "").replace("input_contents", "input_bytes")
    path.write_text(text, encoding="utf-8")


def test_continues_a_scan_that_an_earlier_version_ran(scan: SampleScan) -> None:
    scan.failures["train"] = ProcessingError("止まりました")
    with pytest.raises(ProcessingError):
        scan.run()
    for folder in ("frames", "cameras-1", "v1/training"):
        write_as_an_earlier_version(scan, folder)
    assert scan.run() == ["train", "label"]
    assert scan.run() == []


def test_asks_when_nobody_knows_which_scan_ran_the_stage_before(scan: SampleScan) -> None:
    """ほかのスキャンが流し直したのかもしれないので、長い計算を、黙ってやり直さない。"""
    scan.run()
    scan.failures["label"] = ProcessingError("止まりました")
    records = scan.work_dir / "house" / "v1" / "records" / "stage_runs.jsonl"
    before = records.read_bytes()
    with pytest.raises(ProcessingError):
        scan.run(rerun_from="train")
    # train だけが流し直されたことにする
    records.write_bytes(before)
    (scan.work_dir / "house" / "v1" / "label.txt").touch()
    write_as_an_earlier_version(scan, "v1/training")
    with pytest.raises(NeedsPerson, match="前の工程の train が流し直された（どのスキャンが"):
        scan.run()
    assert scan.run(rerun_from="label") == ["label"]


def test_only_a_stage_that_uses_the_gpu_reserves_it(
    scan: SampleScan, monkeypatch: pytest.MonkeyPatch
) -> None:
    @contextmanager
    def hold_gpu() -> Iterator[None]:
        scan.ran.append("GPU を取る")
        yield
        scan.ran.append("GPU を離す")

    monkeypatch.setattr(runner, "hold_gpu", hold_gpu)
    scan.stages[1] = replace(scan.stages[1], uses_gpu=lambda work: work.params.size == 1)
    assert scan.run() == ["choose", "GPU を取る", "locate", "GPU を離す", "train", "label"]
    assert scan.run("[stages.locate]\nsize = 2", "locate") == ["locate", "train", "label"]


@pytest.mark.usefixtures("own_gpu_lock")
@pytest.mark.parametrize(
    ("rerun_from", "rest"),
    [("locate", []), ("choose", ["locate", "train", "label"])],
    ids=["待っていた工程からのやり直し", "前の工程からのやり直し"],
)
def test_the_earlier_result_can_be_used_when_stopped_while_waiting_for_the_gpu(
    scan: SampleScan, monkeypatch: pytest.MonkeyPatch, rerun_from: str, rest: list[str]
) -> None:
    scan.stages[1] = replace(scan.stages[1], uses_gpu=lambda _: True)
    scan.run()
    with monkeypatch.context() as patch, pytest.raises(KeyboardInterrupt):
        patch.setattr(runner, "hold_gpu", interrupt)
        scan.run(rerun_from=rerun_from)
    assert (scan.work_dir / "house" / "cameras-1" / "locate.txt").exists()
    # 前の工程が新しくなっていれば、前の結果は使えない
    assert scan.run() == rest


@pytest.mark.usefixtures("own_gpu_lock")
def test_a_half_result_is_continued_after_stopping_while_waiting_for_the_gpu(
    scan: SampleScan, monkeypatch: pytest.MonkeyPatch
) -> None:
    half = scan.work_dir / "house" / "cameras-1" / "locate.txt"
    found = []

    def run(work: StageWork) -> str:
        found.append(half.exists())
        half.write_text("途中", encoding="utf-8")
        return locate.run(work)

    locate = scan.stages[1]
    scan.stages[1] = replace(locate, uses_gpu=lambda _: True, resumable=True, run=run)
    scan.failures["locate"] = ProcessingError("途中で止まりました")
    with pytest.raises(ProcessingError):
        scan.run()
    with monkeypatch.context() as patch, pytest.raises(KeyboardInterrupt):
        patch.setattr(runner, "hold_gpu", interrupt)
        scan.run()
    scan.run()
    assert found == [False, True]


@pytest.mark.usefixtures("own_gpu_lock")
def test_an_input_that_was_lost_while_waiting_does_not_remove_the_earlier_result(
    scan: SampleScan, monkeypatch: pytest.MonkeyPatch
) -> None:
    @contextmanager
    def lose_the_video() -> Iterator[None]:
        scan.video.unlink()
        yield

    scan.stages[0] = replace(scan.stages[0], uses_gpu=lambda _: True)
    scan.run()
    monkeypatch.setattr(runner, "hold_gpu", lose_the_video)
    with pytest.raises(PipelineError, match="walk.mov がありません"):
        scan.run(rerun_from="choose")
    assert (scan.work_dir / "house" / "frames" / "choose.txt").exists()
    assert scan.run() == []


def test_pointing_to_another_folder_counts_as_a_changed_setting(scan: SampleScan) -> None:
    scan.run()
    with pytest.raises(NeedsPerson) as error:
        scan.run(cameras="house/cameras-2")
    assert scan.ran == []
    assert "--rerun-from train" in str(error.value)
    assert "folders.cameras: house/cameras-1 → house/cameras-2" in str(error.value)
    # locate がまだ済んでいないので、train の今の結果を使うことはできない
    assert "accept" not in str(error.value)


@pytest.mark.parametrize("folder", ["frames", "cameras-1", "v1/training", "v1"])
def test_does_not_run_while_another_run_uses_a_folder(scan: SampleScan, folder: str) -> None:
    path = scan.work_dir / "house" / folder
    with (
        hold_folders([path]),
        pytest.raises(PipelineError, match="ほかで流れています") as error,
    ):
        scan.run()
    assert str(path) in str(error.value)
    assert scan.ran == []


def test_holds_the_folders_only_while_running(scan: SampleScan) -> None:
    scan.failures["locate"] = ProcessingError("だめでした")
    with pytest.raises(ProcessingError):
        scan.run()
    assert not any(is_held(folder) for folder in scan.settings().folders.all())


def test_writes_the_log_of_every_stage_in_the_version(scan: SampleScan) -> None:
    scan.failures["locate"] = KeyError("size")
    with pytest.raises(KeyError):
        scan.run()
    logs = scan.work_dir / "house" / "v1" / "logs"
    assert "choose の細かい経過" in (logs / "choose.log").read_text(encoding="utf-8")
    failed = (logs / "locate.log").read_text(encoding="utf-8")
    assert "Traceback" in failed
    assert "choose" not in failed


def test_gives_a_stage_what_it_needs(scan: SampleScan) -> None:
    scan.run("[stages.locate]\nsize = 5")
    settings = scan.settings()
    work = scan.works["locate"]
    assert work.params.size == 5
    assert (work.folders, work.inputs) == (settings.folders, settings.inputs)


def test_a_decision_is_recorded_with_the_run_it_was_made_in(scan: SampleScan) -> None:
    scan.run()
    scan.works["label"].desk.decide(KEEP_OPENING, Opening(width_m=1.0))
    version = scan.work_dir / "house" / "v1"
    [decision] = decisions(version).read()
    assert decision.stage_run_id == stage_runs(version).read()[-1].id
    assert decision.judge == Judge.RULE


def test_a_decision_uses_the_judges_and_answers_of_the_settings(scan: SampleScan) -> None:
    wide = Opening(width_m=1.0)
    answer = f'material = "{mark_material(wide)}"\nkeep = true\nreason = "図面どおり"'
    scan.run(f"[answers.land_range]\n{answer}")
    answer = scan.works["label"].desk.decide(LAND_RANGE, wide)
    assert answer.reason == "図面どおり"


def test_an_api_call_is_recorded_in_the_folder_of_the_stage(
    scan: SampleScan, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(anthropic, "Anthropic", FakeClaude().create_client)
    scan.run('[judges]\nkeep_opening = "claude"\n' + MODEL)
    scan.works["label"].desk.decide(KEEP_OPENING, Opening(width_m=1.0))
    version = scan.work_dir / "house" / "v1"
    [call] = api_calls(version).read()
    assert call.stage_run_id == stage_runs(version).read()[-1].id


def test_the_budget_covers_every_folder_of_the_scan(
    scan: SampleScan, monkeypatch: pytest.MonkeyPatch
) -> None:
    def refuse() -> None:
        raise AssertionError("上限に達しているのに、聞こうとした")

    monkeypatch.setattr(anthropic, "Anthropic", refuse)
    scan.run('[judges]\nkeep_opening = "claude"\n' + MODEL)
    for folder in ("cameras-1", "v1"):
        _record_spending(scan.work_dir / "house" / folder, usd=0.5)
    scan.works["label"].desk.decide(KEEP_OPENING, Opening(width_m=1.0))
    [decision] = decisions(scan.work_dir / "house" / "v1").read()
    assert decision.judge == Judge.RULE
    assert "費用が上限の 1.0 ドルに達した" in decision.fell_back


def _record_spending(folder: Path, usd: float) -> None:
    call = {"id": "c", "stage_run_id": "r", "label": "x", "model": "m", "request_id": None}
    call |= {"input_tokens": 1, "output_tokens": 1}
    call |= {"usd": usd, "stop_reason": "end_turn", "created_at": datetime.now(UTC)}
    api_calls(folder).append(ApiCall(**call))
