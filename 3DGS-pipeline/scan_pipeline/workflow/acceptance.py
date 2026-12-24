"""結果を左右するものが変わっても、済んだ工程の結果を作り直さずに使うと、人が認める。"""

from collections.abc import Sequence
from datetime import UTC, datetime

from scan_pipeline.errors import PipelineError
from scan_pipeline.records import Accepted, stage_runs
from scan_pipeline.settings import ScanSettings
from scan_pipeline.workflow.progress import State, check_stages
from scan_pipeline.workflow.run_lock import hold_folders
from scan_pipeline.workflow.stage import Stage


def accept_result(stages: Sequence[Stage], settings: ScanSettings, name: str) -> tuple[str, ...]:
    """name の工程の今の結果を認め、認めた変更を返す。"""
    number = [stage.name for stage in stages].index(name)
    with hold_folders(settings.folders.all()):
        [*before, progress] = check_stages(stages[: number + 1], settings)
        if progress.state is not State.CHANGED:
            raise PipelineError(
                f"{name} には、認める変更がありません（今の状態は「{progress.state}」です）"
            )
        unfinished = [earlier.stage.name for earlier in before if not earlier.usable]
        if unfinished:
            raise PipelineError(
                f"前の {unfinished[0]} がまだ済んでいないので、{name} の今の結果を認められません"
            )
        previous_id = None
        if before:
            previous_id = before[-1].last_run.id
        accepted = Accepted(
            scan=settings.name,
            params=settings.affecting[name],
            based_on=previous_id,
            accepted_at=datetime.now(UTC),
        )
        stage_runs(settings.folders.get(stages[number].folder)).append(
            progress.last_run.model_copy(
                update={"accepted": (*progress.last_run.accepted, accepted)}
            )
        )
    return progress.changes
