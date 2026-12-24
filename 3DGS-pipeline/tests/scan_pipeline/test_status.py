from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import replace

import anthropic
import pytest

from scan_pipeline.errors import NeedsPerson
from scan_pipeline.status_report import print_status
from scan_pipeline.workflow import runner
from scan_pipeline.workflow.acceptance import accept_result
from scan_pipeline.workflow.run_lock import hold_folders
from scan_pipeline.workflow.stage import StageWork
from scan_processing.errors import ProcessingError
from tests.scan_pipeline.fake_claude import FakeClaude
from tests.scan_pipeline.samples import KEEP_OPENING, MODEL, Opening, SampleScan


class StatusReader:
    def __init__(self, scan: SampleScan, capsys: pytest.CaptureFixture[str]):
        self._scan = scan
        self._capsys = capsys

    def read(self, text: str = "", **folders: str) -> list[str]:
        """見出しを除いた行を返す。"""
        print_status(self._scan.stages, self._scan.settings(text, **folders))
        [_, *lines] = self._capsys.readouterr().out.splitlines()
        return [" ".join(line.split()) for line in lines]


@pytest.fixture
def status(scan: SampleScan, capsys: pytest.CaptureFixture[str]) -> StatusReader:
    return StatusReader(scan, capsys)


def test_nothing_has_run_yet(status: StatusReader, scan: SampleScan) -> None:
    assert status.read() == [
        "まだ choose choose の工程",
        "まだ locate locate の工程",
        "まだ train train の工程",
        "まだ label label の工程",
    ]
    assert [path.name for path in (scan.work_dir / "house").iterdir()] == ["input"]


def test_the_model_to_ask_is_not_needed_to_look(status: StatusReader) -> None:
    assert len(status.read('[judges]\nkeep_opening = "claude"')) == 4


def test_shows_the_result_of_finished_stages(status: StatusReader, scan: SampleScan) -> None:
    scan.run()
    assert status.read()[:4] == [
        "済み choose choose の工程",
        "choose の結果",
        "済み locate locate の工程",
        "locate の結果",
    ]


@pytest.mark.parametrize(
    ("error", "lines"),
    [
        (NeedsPerson("敷地の範囲を\n決めてください"), ["待ち", "敷地の範囲を", "決めてください"]),
        (ProcessingError("メモリーが足りません"), ["失敗", "メモリーが足りません"]),
    ],
)
def test_shows_why_it_stopped(
    status: StatusReader, scan: SampleScan, error: Exception, lines: list[str]
) -> None:
    scan.failures["train"] = error
    with pytest.raises(type(error)):
        scan.run()
    shown = status.read()[4:]
    assert shown == [f"{lines[0]} train train の工程", *lines[1:], "まだ label label の工程"]


def test_tells_a_running_stage_from_one_that_was_cut_off(
    status: StatusReader, scan: SampleScan
) -> None:
    scan.run()
    folder = scan.work_dir / "house" / "cameras-1"
    records = folder / "records" / "stage_runs.jsonl"
    records.write_text(records.read_text(encoding="utf-8").splitlines()[0] + "\n", encoding="utf-8")
    with hold_folders([folder]):
        [state, detail] = status.read()[2:4]
    assert state == "途中 locate locate の工程"
    assert detail.endswith("から流しています")
    assert status.read()[2:4] == [
        "途中 locate locate の工程",
        "途中で切れました。次に流すと、この工程から進みます",
    ]


def test_shows_that_a_stage_waits_for_the_gpu(
    status: StatusReader, scan: SampleScan, monkeypatch: pytest.MonkeyPatch
) -> None:
    shown = []

    @contextmanager
    def hold_gpu() -> Iterator[None]:
        shown.extend(status.read()[2:6])
        yield

    def show_and_run(work: StageWork) -> str:
        shown.extend(status.read()[2:5])
        return locate.run(work)

    monkeypatch.setattr(runner, "hold_gpu", hold_gpu)
    locate = scan.stages[1]
    scan.stages[1] = replace(locate, uses_gpu=lambda _: True, run=show_and_run)
    scan.run()
    [state, started, waiting, following, *while_running] = shown
    assert state == "途中 locate locate の工程"
    assert started.endswith("から流しています")
    assert waiting == "ほかのスキャンが GPU を使い終わるのを待っています"
    assert following == "まだ train train の工程"
    assert while_running == [state, started, following]


@pytest.mark.usefixtures("own_gpu_lock")
def test_shows_the_earlier_result_after_stopping_while_waiting_for_the_gpu(
    status: StatusReader, scan: SampleScan, monkeypatch: pytest.MonkeyPatch
) -> None:
    def interrupt() -> None:
        raise KeyboardInterrupt

    scan.stages[1] = replace(scan.stages[1], uses_gpu=lambda _: True)
    scan.run()
    finished = status.read()
    monkeypatch.setattr(runner, "hold_gpu", interrupt)
    with pytest.raises(KeyboardInterrupt):
        scan.run(rerun_from="locate")
    assert status.read() == finished
    # ほかの工程を流している間も、待っているとは見なさない
    with hold_folders([scan.work_dir / "house" / "cameras-1"]):
        assert status.read() == finished


def test_shows_the_differences_that_were_accepted(status: StatusReader, scan: SampleScan) -> None:
    text = "[stages.locate]\nsize = 2"
    scan.run()
    accept_result(scan.stages, scan.settings(text), "locate")
    assert status.read(text)[2:7] == [
        "済み locate locate の工程",
        "locate の結果",
        "次の違いを認めて、作り直さずに使っています",
        "stages.locate.size: 1 → 2",
        "済み train train の工程",
    ]


def test_counts_the_decisions_that_claude_could_not_make(
    status: StatusReader, scan: SampleScan, monkeypatch: pytest.MonkeyPatch
) -> None:
    claude = FakeClaude()
    monkeypatch.setattr(anthropic, "Anthropic", claude.create_client)
    text = '[judges]\nkeep_opening = "claude"\n' + MODEL
    scan.run(text)
    for number, answered in enumerate((500, 500, 200)):
        claude.status = answered
        scan.works["label"].desk.decide(KEEP_OPENING, Opening(width_m=1.0), f"opening:{number}")
    assert status.read(text)[-2:] == [
        "label の結果",
        "Claude の答えを使えず、規則で決めた判断が 2 件あります。--rerun-from label で聞き直せます",
    ]
    scan.run(text, rerun_from="label")
    assert status.read(text)[-1] == "label の結果"


def test_shows_what_will_run_again(status: StatusReader, scan: SampleScan) -> None:
    scan.run()
    scan.failures["train"] = ProcessingError("だめでした")
    with pytest.raises(ProcessingError):
        scan.run(rerun_from="locate")
    assert status.read()[-2:] == [
        "古い label label の工程",
        "前の工程が新しくなったので、次に流すときにやり直します",
    ]


def test_stages_after_a_new_one_will_run_again(status: StatusReader, scan: SampleScan) -> None:
    new = scan.stages.pop(1)
    scan.run()
    scan.stages.insert(1, new)
    states = [line.split()[0] for line in status.read() if line.endswith("の工程")]
    assert states == ["済み", "まだ", "古い", "古い"]


def test_shows_that_another_scan_ran_a_shared_stage_again(
    status: StatusReader, scan: SampleScan
) -> None:
    scan.run()
    scan.run(version="house/v2", training="house/v1/training", rerun_from="train")
    assert status.read()[-2:] == [
        "変更 label label の工程",
        "別のスキャン（house/v2）が、前の工程の train を流し直した",
    ]


def test_a_changed_setting_leaves_the_later_stages_as_they_are(
    status: StatusReader, scan: SampleScan
) -> None:
    scan.run()
    lines = status.read("[stages.locate]\nsize = 2")
    assert lines[2:5] == [
        "変更 locate locate の工程",
        "stages.locate.size: 1 → 2",
        "済み train train の工程",
    ]
