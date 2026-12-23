import re
from dataclasses import replace
from pathlib import Path

import pytest

from scan_pipeline import settings as settings_module
from scan_pipeline.decisions.point import Judge
from scan_pipeline.errors import PipelineError
from scan_pipeline.settings import load_settings
from scan_pipeline.stages import STAGES
from tests.scan_pipeline.samples import MODEL, SampleParams, SampleScan, write_settings


def test_fills_in_what_the_file_leaves_out(scan: SampleScan) -> None:
    settings = scan.settings()
    house = scan.work_dir / "house"
    assert settings.folders.all() == (
        house / "frames",
        house / "cameras-1",
        house / "v1" / "training",
        house / "v1",
    )
    assert settings.inputs.video == house / "input" / "walk.mov"
    assert settings.inputs.reference == house / "reference"
    assert settings.params["locate"] == SampleParams(size=1)
    assert settings.judges == {"keep_opening": Judge.RULE, "land_range": Judge.HUMAN}
    assert settings.answers == {}
    assert settings.claude is None


def test_uses_what_the_file_says(scan: SampleScan) -> None:
    text = """
[stages.locate]
size = 5
[judges]
keep_opening = "human"
[answers.keep_opening]
keep = true
reason = "図面にある"
"""
    settings = scan.settings(text + MODEL, training="house/v0/training")
    assert settings.folders.training == scan.work_dir / "house" / "v0" / "training"
    assert settings.params["locate"] == SampleParams(size=5)
    assert settings.params["train"] == SampleParams(size=1)
    assert settings.judges["keep_opening"] is Judge.HUMAN
    assert settings.answers == {"keep_opening": {"keep": True, "reason": "図面にある"}}
    assert settings.claude.model == "some-model"
    assert settings.claude.max_usd == 1


@pytest.mark.parametrize(
    ("text", "message"),
    [
        ("[stages.locat]\nsize = 1", "stages.locat: "),
        ("[stages.locate]\nsiz = 1", "stages.locate.siz: "),
        ('[stages.locate]\nsize = "大"', "stages.locate.size: "),
        ('[judges]\nkeep = "rule"', "judges.keep: "),
        ('[judges]\nland_range = "rule"', "judges.land_range: Input should be 'human'"),
        ('[judges]\nland_range = "claude"', "judges.land_range: Input should be 'human'"),
        ("[answers.keep]\nkeep = true", "answers.keep: "),
        ("[answers.keep_opening]\nkeep = true", "judges.keep_opening が human のときだけ"),
        ('[judges]\nkeep_opening = "claude"', "keep_opening を claude に任せるので、[claude]"),
        ("[claude]\noutput_usd_per_million = 20", "claude.model: "),
        ('[claude]\nmodel = "some-model"', "claude.input_usd_per_million: "),
        ("[stage.locate]\nsize = 1", "stage: "),
        ("[stages", "TOML の形になっていません"),
    ],
)
def test_a_mistake_in_the_file_is_pointed_out(scan: SampleScan, text: str, message: str) -> None:
    with pytest.raises(PipelineError) as error:
        scan.settings(text)
    assert message in str(error.value)


@pytest.mark.parametrize(
    "path", ["/house/c", "C:/house/c", "C:c", "../c", "house/../../c", "house\\\\c", "", "."]
)
def test_only_paths_under_the_work_folder_are_accepted(scan: SampleScan, path: str) -> None:
    with pytest.raises(PipelineError) as error:
        scan.settings(cameras=path)
    [_, line] = str(error.value).splitlines()
    assert line == "folders.cameras: 作業用のフォルダーの下のパスを、/ で区切って書いてください"


@pytest.mark.parametrize(
    "path", ["house/frames", "House/Frames", "house/frames/", "./house/frames"]
)
def test_two_kinds_of_results_cannot_share_a_folder(scan: SampleScan, path: str) -> None:
    with pytest.raises(PipelineError, match="folders: 同じフォルダーを 2 か所に書くと"):
        scan.settings(cameras=path)


@pytest.mark.parametrize(
    ("name", "values"),
    [
        ("input_usd_per_million", ["0", "-1", "nan", "inf"]),
        ("output_usd_per_million", ["0", "-1", "nan", "inf"]),
        ("max_usd", ["-1", "nan", "inf"]),
    ],
)
def test_a_price_that_never_reaches_the_limit_is_refused(
    scan: SampleScan, name: str, values: list[str]
) -> None:
    for value in values:
        with pytest.raises(PipelineError) as error:
            scan.settings(re.sub(f"{name} = .*", f"{name} = {value}", MODEL))
        [_, line] = str(error.value).splitlines()
        assert line.startswith(f"claude.{name}: ")


def test_a_limit_of_nothing_is_accepted(scan: SampleScan) -> None:
    assert scan.settings(MODEL.replace("max_usd = 1", "max_usd = 0")).claude.max_usd == 0


def test_a_missing_file_is_pointed_out(scan: SampleScan) -> None:
    with pytest.raises(PipelineError, match="設定のファイルを読めません.*none.toml"):
        load_settings(scan.work_dir / "none.toml", scan.work_dir, scan.stages)


def test_a_file_with_a_byte_order_mark_can_be_read(scan: SampleScan) -> None:
    path = write_settings(scan.work_dir)
    path.write_text(path.read_text(encoding="utf-8"), encoding="utf-8-sig")
    assert load_settings(path, scan.work_dir, scan.stages) == scan.settings()


@pytest.mark.parametrize("encoding", ["cp932", "utf-16"])
def test_a_file_in_another_encoding_is_pointed_out(scan: SampleScan, encoding: str) -> None:
    path = write_settings(scan.work_dir, "# 東の家")
    path.write_text(path.read_text(encoding="utf-8"), encoding=encoding)
    with pytest.raises(PipelineError, match="scan.toml を、文字コードを UTF-8 にして保存し直して"):
        load_settings(path, scan.work_dir, scan.stages)


def test_collects_the_settings_that_affect_each_stage(scan: SampleScan) -> None:
    answers = '[judges]\nkeep_opening = "human"\n[answers.keep_opening]\nkeep = true'
    affecting = scan.settings(answers).affecting
    assert affecting["choose"] == {
        "folders": {},
        "inputs": {"video": "house/input/walk.mov"},
        "stages": {"choose": {"size": 1}},
        "judges": {},
        "answers": {},
        "input_bytes": {"video": 5},
    }
    assert affecting["label"] == {
        "folders": {
            "frames": "house/frames",
            "cameras": "house/cameras-1",
            "training": "house/v1/training",
        },
        "inputs": {},
        "stages": {"label": {"size": 1}},
        "judges": {"keep_opening": "human", "land_range": "human"},
        "answers": {"keep_opening": {"keep": True}},
        "input_bytes": {},
    }


def test_the_size_of_an_input_folder_is_that_of_everything_in_it(scan: SampleScan) -> None:
    model = scan.work_dir / "house" / "reference" / "sparse" / "0"
    model.mkdir(parents=True)
    (model / "images.bin").write_bytes(b"123")
    (model.parent.parent / "notes.txt").write_bytes(b"4567")
    scan.stages[0] = replace(scan.stages[0], inputs=("video", "reference"))
    assert scan.settings().affecting["choose"]["input_bytes"] == {"video": 5, "reference": 7}


def test_the_written_example_can_be_read(work_dir: Path) -> None:
    # 判断の名前は、読む人が書き換える所なので除く
    example = settings_module.__doc__.split("\n\n", 1)[1]
    tables = [part for part in example.split("\n\n") if "<判断の名前>" not in part]
    path = work_dir / "scan.toml"
    path.write_text("\n".join(tables), encoding="utf-8")
    settings = load_settings(path, work_dir, STAGES)
    assert settings.params["frames_extract"].every == 30
    assert settings.claude.max_usd == 20
