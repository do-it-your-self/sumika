"""まだ済んでいない工程を、順に流す。"""

import logging
import shutil
from collections.abc import Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from uuid import uuid4

import anthropic

from scan_pipeline.decisions.claude_judge import ClaudeJudge
from scan_pipeline.decisions.desk import DecisionDesk
from scan_pipeline.errors import InterruptedInQueue, NeedsPerson, PipelineError
from scan_pipeline.installed_tools import InstalledTools
from scan_pipeline.records import (
    RunStatus,
    StageRun,
    api_calls,
    decisions,
    read_runs,
    stage_runs,
)
from scan_pipeline.settings import ScanSettings
from scan_pipeline.workflow.gpu_lock import hold_gpu
from scan_pipeline.workflow.preflight import find_finished, require_ready
from scan_pipeline.workflow.run_lock import hold_folders
from scan_pipeline.workflow.stage import Stage, StageWork
from scan_pipeline.workflow.stage_log import write_to
from scan_processing.errors import ProcessingError, ProgramFailed

logger = logging.getLogger(__name__)
WAITING_FOR_GPU = "ほかのスキャンが GPU を使い終わるのを待っています"


def run_stages(
    stages: Sequence[Stage],
    settings: ScanSettings,
    tools: InstalledTools,
    rerun_from: str | None = None,
) -> None:
    """rerun_from を指定すると、その工程と後ろの工程は、済んでいても流し直す。"""
    with hold_folders(settings.folders.all()):
        finished = find_finished(stages, settings, rerun_from)
        remaining = stages[len(finished) :]
        require_ready(remaining, settings, tools)
        previous_id = None
        if finished:
            previous_id = finished[-1].id
        for number, stage in enumerate(remaining, start=len(finished) + 1):
            logger.info("[%d/%d] %s %s", number, len(stages), stage.name, stage.title)
            afresh = stage.name == rerun_from
            previous_id = _run_stage(stage, settings, tools, previous_id, afresh)


def _run_stage(
    stage: Stage,
    settings: ScanSettings,
    tools: InstalledTools,
    previous_id: str | None,
    afresh: bool,
) -> str:
    """流して記録し、その記録の id を返す。

    afresh なら、途中まで流した結果が残っていても、初めから流す。
    """
    # 前の工程を流している間に変わったかもしれないので、前の結果を消す前に、もう一度確かめる
    require_ready([stage], settings, tools)
    folder = settings.folders.get(stage.folder)
    records = stage_runs(folder)
    earlier = read_runs(folder, stage.name)
    run = StageRun(
        id=uuid4().hex,
        stage=stage.name,
        scan=settings.name,
        status=RunStatus.QUEUED,
        params=settings.affecting[stage.name],
        based_on=previous_id,
        started_at=datetime.now(UTC),
    )
    work = StageWork(
        params=settings.params[stage.name],
        folders=settings.folders,
        inputs=settings.inputs,
        tools=tools,
        desk=_open_desk(stage, settings, run.id),
        remakes=afresh and bool(earlier) and earlier[-1].params == run.params,
    )

    def record(**changes: Any) -> None:
        nonlocal run
        run = run.model_copy(update=changes)
        records.append(run)

    def finish(status: RunStatus, message: str) -> None:
        if run.status is RunStatus.QUEUED:
            # 始めていないので、前の結果はそのまま使える
            status = RunStatus.QUEUED
        record(status=status, message=message, finished_at=datetime.now(UTC))

    def clear_and_compute() -> str:
        record(status=RunStatus.RUNNING, cleared=continues, message=None)
        if continues:
            logger.info(
                "途中まで流した結果があるので、続きから流します。"
                "初めから流すには、--rerun-from %s を付けてください",
                stage.name,
            )
        else:
            _clear_outputs(stage, folder)
            record(cleared=True)
        return _compute(stage, work)

    continues = not afresh and _can_continue(stage, earlier, run)
    with write_to(settings.folders.version / "logs" / f"{stage.name}.log"):
        try:
            if stage.uses_gpu is not None and stage.uses_gpu(work):
                record(message=WAITING_FOR_GPU)
                with hold_gpu():
                    # 待っている間に、入力が変わったかもしれない
                    require_ready([stage], settings, tools)
                    summary = clear_and_compute()
            else:
                summary = clear_and_compute()
        except NeedsPerson as error:
            finish(RunStatus.STOPPED, str(error))
            raise
        except KeyboardInterrupt as error:
            finish(RunStatus.FAILED, "途中で止められました")
            if afresh and run.status is RunStatus.QUEUED:
                raise InterruptedInQueue from error
            raise
        except Exception as error:
            logger.debug("失敗しました", exc_info=True)
            finish(RunStatus.FAILED, _describe(error))
            raise
        finish(RunStatus.DONE, summary)
        logger.info("%s", summary)
    return run.id


def _can_continue(stage: Stage, earlier: Sequence[StageRun], now: StageRun) -> bool:
    """今の設定で途中まで流した結果だけが、残っているか。"""
    if not stage.resumable or not earlier:
        return False
    last = earlier[-1]
    same = (last.params, last.based_on) == (now.params, now.based_on)
    return same and last.cleared and last.status is not RunStatus.DONE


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
