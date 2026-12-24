"""工程がどこまで済んでいるかを、記録と出力から見分ける。"""

from collections.abc import Sequence
from dataclasses import dataclass, replace
from enum import StrEnum
from typing import Any

from scan_pipeline.records import RunStatus, StageRun, read_runs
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
    """済んだあとで、結果を左右するものが変わった。流し直すかは、人が決める。"""
    OUTDATED = "古い"
    """済んだあとで、このスキャンが前の工程を流し直した。設定が変わっていても、作り直す。"""


STATE_OF_UNFINISHED = {
    RunStatus.RUNNING: State.RUNNING,
    RunStatus.STOPPED: State.WAITING,
    RunStatus.FAILED: State.FAILED,
}


@dataclass(frozen=True)
class StageProgress:
    stage: Stage
    state: State
    last_run: StageRun | None = None
    changes: tuple[str, ...] = ()
    """今の結果を作ったときと違うもの。済みなら、人が認めたもの。"""

    @property
    def usable(self) -> bool:
        """今の結果を、後ろの工程で使えるか。変わったものは、もとに戻すか認めれば済む。"""
        return self.state in (State.DONE, State.CHANGED)


def check_stages(stages: Sequence[Stage], settings: ScanSettings) -> list[StageProgress]:
    """順に並んだ工程を全部調べる。流し直す工程があれば、その後ろの結果は古いとみなす。"""
    progresses = []
    previous = None
    for stage in stages:
        progress = _check_stage(stage, settings, previous)
        states = {earlier.state for earlier in progresses}
        # 別のスキャンの流し直しが途中のときは、変更のままにして、人に決めてもらう
        if State.OUTDATED in states and progress.usable:
            progress = replace(progress, state=State.OUTDATED)
        if progress.state is State.DONE and not all(earlier.usable for earlier in progresses):
            progress = replace(progress, state=State.OUTDATED)
        progresses.append(progress)
        previous = progress
    return progresses


def _check_stage(
    stage: Stage, settings: ScanSettings, previous: StageProgress | None
) -> StageProgress:
    """previous は、1 つ前の工程。"""
    folder = settings.folders.get(stage.folder)
    runs = read_runs(folder, stage.name)
    if not runs:
        return StageProgress(stage, State.NOT_YET)
    last_run = runs[-1]
    if last_run.status is not RunStatus.DONE:
        return StageProgress(stage, STATE_OF_UNFINISHED[last_run.status], last_run)
    if not all((folder / output).exists() for output in stage.outputs):
        return StageProgress(stage, State.NOT_YET, last_run)
    accepted = [each for each in last_run.accepted if each.scan == settings.name]
    usable_with = [last_run, *accepted]
    now = settings.affecting[stage.name]
    # 認めたものとではなく、結果を作ったときの設定と比べて見せる
    changes = _find_changes(last_run.params, now)
    is_changed = all(_find_changes(each.params, now) for each in usable_with)
    previous_run = None
    if previous is not None:
        previous_run = previous.last_run
    if previous_run is not None and last_run.based_on != previous_run.id:
        if previous_run.scan == settings.name:
            # 前の工程が新しくなったので、設定をもとに戻しても、今の結果は使えない
            return StageProgress(stage, State.OUTDATED, last_run)
        is_accepted = any(each.based_on == previous_run.id for each in accepted)
        is_changed = is_changed or not is_accepted
        changes += (_describe_rerun(previous, last_run.based_on, settings),)
    if is_changed:
        return StageProgress(stage, State.CHANGED, last_run, changes)
    return StageProgress(stage, State.DONE, last_run, changes)


def _describe_rerun(rerun: StageProgress, based_on: str | None, settings: ScanSettings) -> str:
    """別のスキャンが rerun の工程を流し直したことと、変わった設定を書く。

    based_on は、流し直す前の記録の id。
    """
    run = rerun.last_run
    text = f"別のスキャン（{run.scan}）が、前の工程の {run.stage} を流し直した"
    if run.scan is None:
        text = f"前の工程の {run.stage} が流し直された（どのスキャンが流したかの記録は無い）"
    before = [
        each
        for each in read_runs(settings.folders.get(rerun.stage.folder), run.stage)
        if each.id == based_on
    ]
    changes = ()
    if before:
        changes = _find_changes(before[-1].params, run.params)
    if not changes:
        return text
    return f"{text}（{'、'.join(changes)}）"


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
