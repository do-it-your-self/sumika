"""流し始める前の確認。

何時間も流したあとや、前の結果を消したあとで、止まる理由が見つかることが無いようにする。
"""

from collections.abc import Sequence
from pathlib import Path

from scan_pipeline.decisions.point import Judge
from scan_pipeline.errors import NeedsPerson, PipelineError
from scan_pipeline.installed_tools import InstalledTools
from scan_pipeline.records import StageRun, read_runs
from scan_pipeline.settings import ScanSettings
from scan_pipeline.workflow.progress import StageProgress, State, check_stages
from scan_pipeline.workflow.stage import Stage


def find_finished(
    stages: Sequence[Stage], settings: ScanSettings, rerun_from: str | None
) -> list[StageRun]:
    """先頭から続く、済んでいる工程の記録。

    済んだあとで何かが変わった工程があれば、どうするかを人に決めてもらうために止まる。
    rerun_from の工程と、その後ろの工程は、どのみち流し直すので見ない。
    """
    finished = []
    for number, progress in enumerate(check_stages(stages, settings)):
        if progress.stage.name == rerun_from:
            break
        if progress.state is State.CHANGED:
            raise NeedsPerson(_describe_choices(progress, can_accept=len(finished) == number))
        if progress.state is State.DONE:
            finished.append(progress.last_run)
    return finished


def _describe_choices(progress: StageProgress, *, can_accept: bool) -> str:
    name = progress.stage.name
    message = (
        f"{name}（{progress.stage.title}）が済んだあとで、結果を左右するものが変わっています。"
        f"もとに戻すか、--rerun-from {name} を付けて流し直してください"
    )
    if can_accept:
        message += f"。作り直さずに今の結果を使うなら、accept で {name} を認めてください"
    return "\n".join([message, *progress.changes])


def require_ready(stages: Sequence[Stage], settings: ScanSettings, tools: InstalledTools) -> None:
    """ソフトと入力がそろっていて使え、流しても、使う人が置いたファイルを消さないことを確かめる。"""
    _require_model(stages, settings)
    for stage in stages:
        for name in stage.tools:
            # 入っていなければ、入れ方を書いた PipelineError が出る
            getattr(tools, name)
        _require_inputs(stage, settings)
        folder = settings.folders.get(stage.folder)
        _refuse_links(stage, folder)
        if not read_runs(folder, stage.name):
            _refuse_placed_files(stage, folder)


def _require_model(stages: Sequence[Stage], settings: ScanSettings) -> None:
    points = [point.name for stage in stages for point in stage.decisions]
    names = [name for name in points if settings.judges[name] is Judge.CLAUDE]
    if names and settings.claude is None:
        raise PipelineError(
            f"{'、'.join(names)} を claude に任せるので、設定のファイルの [claude] に"
            "使うモデルが要ります"
        )


def _require_inputs(stage: Stage, settings: ScanSettings) -> None:
    for path in (getattr(settings.inputs, name) for name in stage.inputs):
        if not path.exists():
            raise PipelineError(
                f"{path} がありません。設定のファイルの [inputs] を確かめてください"
            )
    if stage.check_inputs is not None:
        stage.check_inputs(settings.inputs, settings.params[stage.name])


def _refuse_links(stage: Stage, folder: Path) -> None:
    """リンクの先は、このスキャンの外にあるので、前の結果として消してはいけない。"""
    for path in (folder / output for output in stage.outputs):
        if path.is_symlink() or path.is_junction():
            raise PipelineError(
                f"{stage.name}（{stage.title}）の前の結果の {path} は、別の場所へのリンクなので"
                "消せません。リンクを取り除いてから、もう一度流してください"
            )


def _refuse_placed_files(stage: Stage, folder: Path) -> None:
    """一度も流していないのに出力があれば、使う人が置いたものなので、消さずに断る。"""
    for path in (folder / output for output in stage.outputs):
        empty = path.is_dir() and not any(path.iterdir())
        if path.exists() and not empty:
            raise PipelineError(
                f"{path} が、{stage.name}（{stage.title}）を流す前からあります。消さずに"
                "止まったので、移すか、設定のファイルの [folders] に別のフォルダーを書いてください"
            )
