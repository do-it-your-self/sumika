"""スキャン 1 つ分の設定。次の形の TOML で書く。

# 結果を置くフォルダー。どのパスも、作業用のフォルダーの下の位置を書く
[folders]
frames = "my-house/2026-12-01/frames"
cameras = "my-house/2026-12-01/cameras-1"
version = "my-house/2026-12-01/v1"
training = "my-house/2026-12-01/v1/training"  # 省くと、version の下の training

[inputs]
video = "my-house/2026-12-01/input/walk.mov"
# 基準のスキャン。同じ家の写真を images/ に、撮影位置を COLMAP の形で sparse/0/ に置く
# 撮影位置は、1 が 1 m で、y 軸が下を向く座標にする
reference = "my-house/reference"

# 工程の設定値。標準から変えるものだけを書く
[stages.frames_extract]
every = 30

# 判断を、rule（規則）・claude・human（人）のどれに任せるか。標準から変えるものだけを書く
[judges]
<判断の名前> = "human"

# human に任せた判断の答え。material は、見て決めた材料の印で、答えを待って止まったときに出る
# 答えるページのある判断は、answer で開くページで答えれば、書かなくてよい
[answers.<判断の名前>]
material = "0a1b2c3d"
reason = "そう決めた理由"

# claude に任せる判断があるときに要る。モデルの名前と、100 万トークンあたりの単価（ドル）
[claude]
model = "<モデルの名前>"
input_usd_per_million = 1.0
output_usd_per_million = 5.0
max_usd = 20  # このスキャンに使ってよい費用の上限
"""

import tomllib
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path, PurePosixPath, PureWindowsPath
from typing import Annotated, Any, Literal, Self

from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    Field,
    ValidationError,
    create_model,
    model_validator,
)

from scan_pipeline.decisions.claude_judge import ClaudeSettings
from scan_pipeline.decisions.point import Judge
from scan_pipeline.decisions.saved_answers import read_answer
from scan_pipeline.errors import PipelineError, describe_invalid
from scan_pipeline.input_contents import describe_contents
from scan_pipeline.locations import ScanFolders, ScanInputs, folders_before
from scan_pipeline.workflow.stage import Stage, StageParams

STRICT = ConfigDict(extra="forbid", frozen=True)
INPUT_CONTENTS = "input_contents"


@dataclass(frozen=True)
class ScanSettings:
    name: str
    """ほかのスキャンと見分ける名前。version のフォルダーを、設定に書いたとおりに使う。"""
    folders: ScanFolders
    inputs: ScanInputs
    params: Mapping[str, StageParams]
    """工程の名前ごとの設定値。"""
    judges: Mapping[str, Judge]
    """判断の名前ごとの、任せる役。"""
    answers: Mapping[str, dict[str, Any]]
    claude: ClaudeSettings | None
    affecting: Mapping[str, dict[str, Any]]
    """工程の名前ごとの、結果を左右する設定。流したときに記録し、次に流すときに見比べる。"""


def load_settings(path: Path, work_dir: Path, stages: Sequence[Stage]) -> ScanSettings:
    try:
        # 先頭に BOM を付けて保存するソフトがある
        text = path.read_text(encoding="utf-8-sig")
        written = _file_type(stages).model_validate(tomllib.loads(text))
    except OSError as error:
        raise PipelineError(f"設定のファイルを読めません: {error}") from error
    except UnicodeDecodeError as error:
        raise PipelineError(f"{path} を、文字コードを UTF-8 にして保存し直してください") from error
    except tomllib.TOMLDecodeError as error:
        raise PipelineError(f"{path} が TOML の形になっていません: {error}") from error
    except ValidationError as error:
        raise PipelineError(f"{path} が正しくありません\n{describe_invalid(error)}") from error
    inputs = ScanInputs(**_resolve(written.inputs, work_dir))
    contents = describe_contents(inputs)
    folders = ScanFolders(**_resolve(written.folders, work_dir))
    judges = {name: Judge(judge) for name, judge in written.judges}
    answers = written.answers.model_dump(exclude_none=True)
    for point in (point for stage in stages for point in stage.decisions if point.has_page):
        if point.name not in answers:
            saved = read_answer(folders.version, point.name)
            if saved is not None:
                answers[point.name] = saved
    return ScanSettings(
        # 末尾に / を足しただけで、別のスキャンと見なさないようにする
        name=PurePosixPath(written.folders.version).as_posix(),
        folders=folders,
        inputs=inputs,
        params=dict(written.stages),
        judges=judges,
        answers=answers,
        claude=written.claude,
        affecting={
            stage.name: _pick_affecting(written, stage, contents, answers) for stage in stages
        },
    )


def _check_work_path(text: str) -> str:
    # Windows の書き方で調べれば、どの OS で書いた絶対パスも見分けられる
    path = PureWindowsPath(text)
    if path.anchor or ".." in path.parts or "\\" in text or not path.parts:
        raise ValueError("作業用のフォルダーの下のパスを、/ で区切って書いてください")
    return text


type WorkPath = Annotated[str, AfterValidator(_check_work_path)]


class _Folders(BaseModel):
    model_config = STRICT

    frames: WorkPath
    cameras: WorkPath
    version: WorkPath
    training: WorkPath = Field(default_factory=lambda given: f"{given['version']}/training")

    @model_validator(mode="after")
    def _require_separate_folders(self) -> Self:
        # 大文字と小文字や、末尾の / だけが違うものも、同じフォルダーとみなす
        if len({PureWindowsPath(path) for _, path in self}) < len(dict(self)):
            raise ValueError("同じフォルダーを 2 か所に書くと、結果が混ざります")
        return self


class _Inputs(BaseModel):
    model_config = STRICT

    video: WorkPath
    reference: WorkPath


def _file_type(stages: Sequence[Stage]) -> type[BaseModel]:
    """今ある工程と判断の名前だけを書ける、設定のファイルの形。"""
    points = [point for stage in stages for point in stage.decisions]
    stages_type = _section({stage.name: (stage.params_type, {}) for stage in stages})
    judges_type = _section(
        {
            point.name: (Literal[tuple(map(str, point.judges()))], point.default_judge)
            for point in points
        }
    )
    answers_type = _section({point.name: (dict[str, Any] | None, None) for point in points})

    class SettingsFile(BaseModel):
        model_config = STRICT

        folders: _Folders
        inputs: _Inputs
        stages: stages_type = Field(default={}, validate_default=True)
        judges: judges_type = Field(default={}, validate_default=True)
        answers: answers_type = Field(default={}, validate_default=True)
        claude: ClaudeSettings | None = None

        @model_validator(mode="after")
        def _require_human_for_answers(self) -> Self:
            for name in self.answers.model_dump(exclude_none=True):
                if getattr(self.judges, name) != Judge.HUMAN:
                    raise ValueError(
                        f"answers.{name} は、judges.{name} が human のときだけ使います"
                    )
            return self

        @model_validator(mode="after")
        def _require_model_for_claude(self) -> Self:
            names = [name for name, judge in self.judges if judge == Judge.CLAUDE]
            if names and self.claude is None:
                raise ValueError(
                    f"{'、'.join(names)} を claude に任せるので、[claude] に使うモデルが要ります"
                )
            return self

    return SettingsFile


def _section(items: dict[str, tuple[Any, Any]]) -> type[BaseModel]:
    config = ConfigDict(**STRICT, validate_default=True)
    return create_model("Section", __config__=config, **items)


def _resolve(paths: BaseModel, work_dir: Path) -> dict[str, Path]:
    return {name: work_dir / path for name, path in paths}


def _pick_affecting(
    written: BaseModel,
    stage: Stage,
    contents: Mapping[str, Any],
    answers: Mapping[str, dict[str, Any]],
) -> dict[str, Any]:
    points = {point.name for point in stage.decisions}
    affecting = written.model_dump(
        mode="json",
        include={
            "folders": set(folders_before(stage.folder)),
            "inputs": set(stage.inputs),
            "stages": {stage.name},
            "judges": points,
        },
    )
    affecting["answers"] = {name: answers[name] for name in points if name in answers}
    affecting[INPUT_CONTENTS] = {name: contents[name] for name in stage.inputs if name in contents}
    return affecting
