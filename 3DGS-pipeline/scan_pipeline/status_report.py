"""工程がどこまで済んだかを表示する。"""

from collections.abc import Sequence
from pathlib import Path

from scan_pipeline.records import StageRun, decisions, find_queued
from scan_pipeline.settings import ScanSettings
from scan_pipeline.workflow.progress import StageProgress, State, check_stages
from scan_pipeline.workflow.run_lock import is_held
from scan_pipeline.workflow.stage import Stage


def print_status(stages: Sequence[Stage], settings: ScanSettings) -> None:
    print("状態  工程")
    for progress in check_stages(stages, settings):
        stage = progress.stage
        folder = settings.folders.get(stage.folder)
        queued = find_queued(folder, stage.name)
        if queued is not None and is_held(folder):
            progress = StageProgress(stage, State.RUNNING, queued)
        print(f"{progress.state}  {stage.name:<18}{stage.title}")
        for line in _details(progress, folder):
            print(f"      {line}")


def _details(progress: StageProgress, folder: Path) -> Sequence[str]:
    if progress.state is State.CHANGED:
        return progress.changes
    if progress.state is State.OUTDATED:
        return ["前の工程が新しくなったので、次に流すときにやり直します"]
    if progress.state is State.RUNNING and is_held(folder):
        started = f"{progress.last_run.started_at.astimezone():%m/%d %H:%M}"
        return [f"{started} から流しています", *(progress.last_run.message or "").splitlines()]
    if progress.state is State.RUNNING:
        return ["途中で切れました。次に流すと、この工程から進みます"]
    if progress.last_run is None:
        return []
    lines = progress.last_run.message.splitlines()
    if progress.changes:
        lines += ["次の違いを認めて、作り直さずに使っています", *progress.changes]
    fallbacks = _count_fallbacks(progress.last_run, folder)
    if fallbacks > 0:
        lines.append(
            f"Claude の答えを使えず、規則で決めた判断が {fallbacks} 件あります。"
            f"--rerun-from {progress.last_run.stage} で聞き直せます"
        )
    return lines


def _count_fallbacks(run: StageRun, folder: Path) -> int:
    return sum(
        decision.stage_run_id == run.id and decision.fell_back is not None
        for decision in decisions(folder).read()
    )
