"""まだ済んでいない工程を、順に流す。"""

import logging
import shutil
from collections.abc import Sequence
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

import anthropic

from scan_pipeline.decisions.claude_judge import ClaudeJudge
from scan_pipeline.decisions.desk import DecisionDesk
from scan_pipeline.errors import NeedsPerson, PipelineError
from scan_pipeline.installed_tools import InstalledTools
from scan_pipeline.locations import ScanInputs
from scan_pipeline.records import RunStatus, StageRun, api_calls, decisions, stage_runs
from scan_pipeline.settings import ScanSettings
from scan_pipeline.workflow.progress import State, check_stage
from scan_pipeline.workflow.run_lock import hold_folders
from scan_pipeline.workflow.stage import Stage, StageWork
from scan_pipeline.workflow.stage_log import write_to
from scan_processing.errors import ProcessingError, ProgramFailed

logger = logging.getLogger(__name__)


def run_stages(
    stages: Sequence[Stage],
    settings: ScanSettings,
    tools: InstalledTools,
    rerun_from: str | None = None,
) -> None:
    """rerun_from を指定すると、その工程と後ろの工程は、済んでいても流し直す。"""
    rerun = False
    previous_id = None
    with hold_folders(settings.folders.all()):
        for number, stage in enumerate(stages, start=1):
            rerun = rerun or stage.name == rerun_from
            if not rerun:
                progress = check_stage(stage, settings, previous_id)
                if progress.state is State.CHANGED:
                    changes = "\n".join(progress.changes)
                    raise NeedsPerson(
                        f"{stage.name}（{stage.title}）が済んだあとで、設定か入力が変わっています。"
                        f"もとに戻すか、--rerun-from {stage.name} を付けて流し直してください\n"
                        f"{changes}"
                    )
                if progress.state is State.DONE:
                    previous_id = progress.last_run.id
                    continue
            logger.info("[%d/%d] %s %s", number, len(stages), stage.name, stage.title)
            previous_id = _run_stage(stage, settings, tools, previous_id)


def _run_stage(
    stage: Stage, settings: ScanSettings, tools: InstalledTools, previous_id: str | None
) -> str:
    """流して記録し、その記録の id を返す。"""
    folder = settings.folders.get(stage.folder)
    records = stage_runs(folder)
    _require_inputs(stage, settings.inputs)
    if not any(run.stage == stage.name for run in records.read()):
        _refuse_placed_files(stage, folder)
    started = StageRun(
        id=uuid4().hex,
        stage=stage.name,
        status=RunStatus.RUNNING,
        params=settings.affecting[stage.name],
        based_on=previous_id,
        started_at=datetime.now(UTC),
    )
    work = StageWork(
        params=settings.params[stage.name],
        folders=settings.folders,
        inputs=settings.inputs,
        tools=tools,
        desk=_open_desk(stage, settings, started.id),
    )

    def finish(status: RunStatus, message: str) -> None:
        finished = {"status": status, "message": message, "finished_at": datetime.now(UTC)}
        records.append(started.model_copy(update=finished))

    records.append(started)
    with write_to(settings.folders.version / "logs" / f"{stage.name}.log"):
        try:
            _clear_outputs(stage, folder)
            summary = _compute(stage, work)
        except NeedsPerson as error:
            finish(RunStatus.STOPPED, str(error))
            raise
        except KeyboardInterrupt:
            finish(RunStatus.FAILED, "途中で止められました")
            raise
        except Exception as error:
            logger.debug("失敗しました", exc_info=True)
            finish(RunStatus.FAILED, _describe(error))
            raise
        finish(RunStatus.DONE, summary)
        logger.info("%s", summary)
    return started.id


def _require_inputs(stage: Stage, inputs: ScanInputs) -> None:
    """前の結果を消してから、作り直せないと分かることが無いようにする。"""
    for path in (getattr(inputs, name) for name in stage.inputs):
        if not path.exists():
            raise PipelineError(
                f"{path} がありません。設定のファイルの [inputs] を確かめてください"
            )


def _refuse_placed_files(stage: Stage, folder: Path) -> None:
    """一度も流していないのに出力があれば、使う人が置いたものなので、消さずに断る。"""
    for path in (folder / output for output in stage.outputs):
        if path.exists():
            raise PipelineError(
                f"{path} が、{stage.name}（{stage.title}）を流す前からあります。消さずに"
                "止まったので、移すか、設定のファイルの [folders] に別のフォルダーを書いてください"
            )


def _clear_outputs(stage: Stage, folder: Path) -> None:
    """前に流したときの結果を消す。"""
    for path in (folder / output for output in stage.outputs):
        try:
            if path.is_dir():
                shutil.rmtree(path)
            else:
                path.unlink(missing_ok=True)
        except PermissionError as error:
            raise PipelineError(
                f"前の結果の {error.filename} を消せません。"
                "ほかのソフトで開いていたら、閉じてからもう一度流してください"
            ) from error


def _compute(stage: Stage, work: StageWork) -> str:
    try:
        return stage.run(work)
    except ProgramFailed as error:
        # ソフトの文だけでは、どこを直せばよいのか分からないことが多い
        raise ProgramFailed(f"{error}\n{stage.if_program_fails}".rstrip()) from error


def _describe(error: Exception) -> str:
    if isinstance(error, (PipelineError, ProcessingError)):
        return str(error)
    return f"{type(error).__name__}: {error}"


def _open_desk(stage: Stage, settings: ScanSettings, stage_run_id: str) -> DecisionDesk:
    def spent_usd() -> float:
        return sum(
            call.usd for folder in settings.folders.all() for call in api_calls(folder).read()
        )

    folder = settings.folders.get(stage.folder)
    claude = None
    if settings.claude is not None:
        calls = api_calls(folder)
        claude = ClaudeJudge(settings.claude, stage_run_id, calls, spent_usd, anthropic.Anthropic)
    return DecisionDesk(
        stage_run_id=stage_run_id,
        judges=settings.judges,
        answers=settings.answers,
        records=decisions(folder),
        claude=claude,
    )
