"""工程がどこまで済んでいるかを、記録と出力から見分ける。"""

from dataclasses import dataclass
from enum import StrEnum
from typing import Any

from scan_pipeline.records import RunStatus, StageRun, stage_runs
from scan_pipeline.settings import INPUT_CONTENTS, ScanSettings
from scan_pipeline.workflow.stage import Stage


class State(StrEnum):
    DONE = "済み"
    NOT_YET = "まだ"
    RUNNING = "途中"
    """始めた記録だけがある。流している最中か、途中で切れた。"""
    WAITING = "待ち"
    """人の答えや確認を待っている。"""
    FAILED = "失敗"
    CHANGED = "変更"
    """済んだあとで、結果を左右する設定が変わった。"""
    OUTDATED = "古い"
    """済んだあとで、前の工程が流し直された。"""


STATE_OF_UNFINISHED = {
    RunStatus.RUNNING: State.RUNNING,
    RunStatus.STOPPED: State.WAITING,
    RunStatus.FAILED: State.FAILED,
}


@dataclass(frozen=True)
class StageProgress:
    state: State
    last_run: StageRun | None = None
    changes: tuple[str, ...] = ()
    """前に流したときと違う設定。"""


def check_stage(stage: Stage, settings: ScanSettings, previous_id: str | None) -> StageProgress:
    """previous_id は、1 つ前の工程の、今の結果を作った記録の id。"""
    folder = settings.folders.get(stage.folder)
    runs = [run for run in stage_runs(folder).read() if run.stage == stage.name]
    if not runs:
        return StageProgress(State.NOT_YET)
    last_run = runs[-1]
    if last_run.status is not RunStatus.DONE:
        return StageProgress(STATE_OF_UNFINISHED[last_run.status], last_run)
    if not all((folder / output).exists() for output in stage.outputs):
        return StageProgress(State.NOT_YET, last_run)
    changes = _find_changes(last_run.params, settings.affecting[stage.name])
    if changes:
        return StageProgress(State.CHANGED, last_run, changes)
    if last_run.based_on != previous_id:
        return StageProgress(State.OUTDATED, last_run)
    return StageProgress(State.DONE, last_run)


def _find_changes(before: dict[str, Any], now: dict[str, Any]) -> tuple[str, ...]:
    before = _flatten(before)
    now = _flatten(now)
    names = {
        name
        for name in before.keys() | now.keys()
        # 使い終わった入力は、片づけてあってもよい
        if name in now or not name.startswith(f"{INPUT_CONTENTS}.")
    }
    return tuple(
        f"{name}: {before.get(name, 'なし')} → {now.get(name, 'なし')}"
        for name in sorted(names)
        if before.get(name) != now.get(name)
    )


def _flatten(values: dict[str, Any], prefix: str = "") -> dict[str, Any]:
    flat = {}
    for name, value in values.items():
        if isinstance(value, dict):
            flat |= _flatten(value, f"{prefix}{name}.")
        else:
            flat[f"{prefix}{name}"] = value
    return flat
