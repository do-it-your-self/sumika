import sys
from collections.abc import Callable
from dataclasses import replace

import pytest

from scan_pipeline import __main__ as command
from scan_pipeline.locations import WORK_DIR_VARIABLE
from scan_pipeline.settings import ScanSettings
from scan_pipeline.workflow import runner
from scan_processing.errors import ProcessingError
from tests.scan_pipeline.samples import SampleScan, write_settings


@pytest.fixture
def execute(scan: SampleScan, monkeypatch: pytest.MonkeyPatch) -> Callable[..., int]:
    """見本の工程に差し替えて、コマンドを動かす。"""

    def run_command(name: str, *options: str) -> int:
        settings = str(write_settings(scan.work_dir))
        monkeypatch.setattr(sys, "argv", ["scan_pipeline", name, settings, *options])
        return command.main()

    monkeypatch.setattr(command, "STAGES", scan.stages)
    monkeypatch.setenv(WORK_DIR_VARIABLE, str(scan.work_dir))
    return run_command


def test_run_shows_each_stage_and_its_result(
    execute: Callable[..., int], capsys: pytest.CaptureFixture[str]
) -> None:
    assert execute("run") == 0
    lines = capsys.readouterr().out.splitlines()
    assert lines[:2] == ["[1/4] choose choose の工程", "choose の結果"]
    assert lines[-1] == "すべての工程が済んでいます"
    assert len(lines) == 9


def test_run_says_why_it_stopped_once(
    execute: Callable[..., int], scan: SampleScan, capsys: pytest.CaptureFixture[str]
) -> None:
    scan.failures["locate"] = ProcessingError("メモリーが足りません")
    assert execute("run") == 1
    output = capsys.readouterr()
    assert output.err.splitlines() == ["止まりました: メモリーが足りません"]
    assert "メモリーが足りません" not in output.out


def test_run_can_be_interrupted(
    execute: Callable[..., int], scan: SampleScan, capsys: pytest.CaptureFixture[str]
) -> None:
    scan.failures["locate"] = KeyboardInterrupt()
    assert execute("run") == 130
    assert capsys.readouterr().err == "中断しました。もう一度流すと、続きから進みます\n"


def test_an_interrupted_rerun_tells_to_leave_out_the_option(
    execute: Callable[..., int], scan: SampleScan, capsys: pytest.CaptureFixture[str]
) -> None:
    """付けたままでは、途中まで流した結果を消して、また初めから流してしまう。"""
    scan.failures["locate"] = KeyboardInterrupt()
    assert execute("run", "--rerun-from", "choose") == 130
    message = "中断しました。--rerun-from を付けずに、もう一度流すと、続きから進みます\n"
    assert capsys.readouterr().err == message


def test_a_rerun_interrupted_before_it_started_tells_to_ask_again(
    execute: Callable[..., int],
    scan: SampleScan,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def interrupt() -> None:
        raise KeyboardInterrupt

    scan.stages[1] = replace(scan.stages[1], uses_gpu=lambda _: True)
    monkeypatch.setattr(runner, "hold_gpu", interrupt)
    assert execute("run", "--rerun-from", "locate") == 130
    assert "もう一度 --rerun-from を付けて" in capsys.readouterr().err
    # 前の工程からのやり直しなら、そこまでは済んでいる
    assert execute("run", "--rerun-from", "choose") == 130
    assert "--rerun-from を付けずに" in capsys.readouterr().err


def test_run_can_go_back_to_a_stage(
    execute: Callable[..., int], scan: SampleScan, capsys: pytest.CaptureFixture[str]
) -> None:
    execute("run")
    scan.ran.clear()
    capsys.readouterr()
    assert execute("run", "--rerun-from", "train") == 0
    assert scan.ran == ["train", "label"]
    assert capsys.readouterr().out.startswith("[3/4] train train の工程\n")


def test_run_refuses_a_stage_that_does_not_exist(execute: Callable[..., int]) -> None:
    with pytest.raises(SystemExit) as error:
        execute("run", "--rerun-from", "trane")
    assert error.value.code == 2


def test_status_only_looks(
    execute: Callable[..., int], scan: SampleScan, capsys: pytest.CaptureFixture[str]
) -> None:
    assert execute("status") == 0
    assert "まだ  choose" in capsys.readouterr().out
    assert scan.ran == []


def test_a_mistake_in_the_settings_is_shown_without_a_traceback(
    scan: SampleScan, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(sys, "argv", ["scan_pipeline", "run", str(scan.work_dir / "none.toml")])
    assert command.main() == 1
    assert capsys.readouterr().err.startswith("止まりました: 設定のファイルを読めません")


def test_accept_keeps_the_result_and_shows_what_changed(
    execute: Callable[..., int], scan: SampleScan, capsys: pytest.CaptureFixture[str]
) -> None:
    execute("run")
    scan.video.write_bytes(b"another video")
    capsys.readouterr()
    assert execute("accept", "choose") == 0
    [first, change] = capsys.readouterr().out.splitlines()
    assert first == "choose の結果を、作り直さずに使います。認めた変更:"
    assert change.endswith("video: 5 → 13")
    scan.ran.clear()
    assert execute("run") == 0
    assert scan.ran == []


def test_answer_says_what_to_do_next(
    execute: Callable[..., int], monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    def ask(_stages: object, settings: ScanSettings, name: str, port: int) -> str:
        return f"{settings.name} の {name} を {port} で答えました"

    monkeypatch.setattr(command, "ask_person", ask)
    assert execute("answer", "land_range") == 0
    assert execute("answer", "object_review", "--port", "5300") == 0
    assert capsys.readouterr().out.splitlines() == [
        "house/v1 の land_range を 5200 で答えました",
        "house/v1 の object_review を 5300 で答えました",
    ]


def test_answer_can_be_left_without_an_answer(
    execute: Callable[..., int], monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    def leave(*_arguments: object) -> str:
        raise KeyboardInterrupt

    monkeypatch.setattr(command, "ask_person", leave)
    assert execute("answer", "land_range") == 130
    assert capsys.readouterr().err == "答えを保存せずに終わりました\n"
