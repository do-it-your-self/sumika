"""テストで使う、小さな工程と判断と、設定のファイル。"""

import logging
import sys
from pathlib import Path

from pydantic import BaseModel

from scan_pipeline.decisions.point import Answer, DecisionPoint, Judge, Question
from scan_pipeline.records import StageRun, stage_runs
from scan_pipeline.settings import ScanSettings, load_settings
from scan_pipeline.workflow.runner import run_stages
from scan_pipeline.workflow.stage import Stage, StageParams, StageWork

logger = logging.getLogger("scan_processing.sample")


class Opening(BaseModel):
    """判断の材料。"""

    width_m: float


class Verdict(Answer):
    keep: bool


def _judge_by_width(opening: Opening) -> Verdict:
    return Verdict(keep=opening.width_m >= 0.5, reason=f"幅が {opening.width_m} m")


def _ask_about(opening: Opening) -> Question:
    return Question(f"幅が {opening.width_m} m の窓を残しますか")


KEEP_OPENING = DecisionPoint(
    name="keep_opening",
    title="窓を残すか",
    answer_type=Verdict,
    default_judge=Judge.RULE,
    rule=_judge_by_width,
    question=_ask_about,
)
LAND_RANGE = DecisionPoint(
    name="land_range", title="敷地の範囲", answer_type=Verdict, default_judge=Judge.HUMAN
)

MODEL = """
[claude]
model = "some-model"
input_usd_per_million = 4
output_usd_per_million = 20
max_usd = 1
"""


def write_settings(work_dir: Path, text: str = "", **folders: str) -> Path:
    """フォルダーと入力だけを書いた設定に、text を足す。"""
    paths = {"frames": "house/frames", "cameras": "house/cameras-1", "version": "house/v1"}
    paths |= folders
    lines = ["[folders]", *(f'{name} = "{path}"' for name, path in paths.items())]
    lines += ["[inputs]", 'video = "house/input/walk.mov"', 'reference = "house/reference"', text]
    path = work_dir / "scan.toml"
    path.write_text("\n".join(lines), encoding="utf-8")
    return path


def link_folder(link: Path, target: Path) -> None:
    if sys.platform == "win32":
        # シンボリックリンクと違って、管理者でなくても作れる
        import _winapi

        _winapi.CreateJunction(str(target), str(link))
    else:
        link.symlink_to(target, target_is_directory=True)


class SampleParams(StageParams):
    size: int = 1


class SampleScan:
    """小さな工程を 4 つ流し、どれが動いたかを覚える。"""

    def __init__(self, work_dir: Path):
        self.work_dir = work_dir
        self.video = work_dir / "house" / "input" / "walk.mov"
        self.video.parent.mkdir(parents=True)
        self.video.write_bytes(b"video")
        self.ran: list[str] = []
        self.failures: dict[str, BaseException] = {}
        """工程の名前ごとの、出力を書く前に出す例外。"""
        self.works: dict[str, StageWork] = {}
        self.stages = [
            self._make_stage("choose", "frames", inputs=("video",)),
            self._make_stage("locate", "cameras"),
            self._make_stage("train", "training"),
            self._make_stage("label", "version", decisions=(KEEP_OPENING, LAND_RANGE)),
        ]

    def settings(self, text: str = "", **folders: str) -> ScanSettings:
        return load_settings(
            write_settings(self.work_dir, text, **folders), self.work_dir, self.stages
        )

    def run(self, text: str = "", rerun_from: str | None = None, **folders: str) -> list[str]:
        """流して、動いた工程の名前を返す。"""
        self.ran.clear()
        run_stages(self.stages, self.settings(text, **folders), None, rerun_from)
        return list(self.ran)

    def runs_of(self, folder: str) -> list[StageRun]:
        return stage_runs(self.work_dir / "house" / folder).read()

    def _make_stage(self, name: str, folder: str, **details) -> Stage:
        output = f"{name}.txt"

        def write_output(work: StageWork) -> str:
            self.ran.append(name)
            self.works[name] = work
            logger.debug("%s の細かい経過", name)
            if name in self.failures:
                raise self.failures.pop(name)
            (work.folders.get(folder) / output).write_text(str(work.params.size))
            return f"{name} の結果"

        return Stage(
            name=name,
            title=f"{name} の工程",
            folder=folder,
            outputs=(output,),
            run=write_output,
            params_type=SampleParams,
            **details,
        )
