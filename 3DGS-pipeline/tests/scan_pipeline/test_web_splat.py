from pathlib import Path

import pytest

from scan_pipeline.errors import PipelineError
from scan_pipeline.installed_tools import InstalledTools
from scan_pipeline.records import stage_runs
from scan_pipeline.settings import load_settings
from scan_pipeline.stages.web_splat import STAGES
from scan_pipeline.workflow.runner import run_stages
from scan_processing.errors import ProgramFailed
from scan_processing.splats.ply import read_splats
from tests.scan_pipeline.samples import write_settings
from tests.splat_files import write_splats

BOX = """
[stages.web_build]
box = { min = [0, 0, -9], max = [9, 9, 9] }
"""


@pytest.mark.parametrize(
    ("text", "heights"), [("", [-3, 1, 2]), (BOX, [1, 2])], ids=["全部", "箱の中"]
)
def test_makes_the_splat_for_the_browser_and_reads_it_back(
    tools: InstalledTools, work_dir: Path, text: str, heights: list[float]
) -> None:
    version = work_dir / "house" / "v1"
    (version / "training").mkdir(parents=True)
    # y は下を向くので、ブラウザーでは符号が逆になる
    write_splats(version / "training" / "splat.ply", [[1, -1, 5], [2, 3, 5], [3, -2, 5]])
    run_stages(STAGES, load_settings(write_settings(work_dir, text), work_dir, STAGES), tools)
    assert (version / "out" / "splat" / "splat.sog").exists()
    splats = read_splats(version / "web_splats.ply")
    assert sorted(splats["y"].tolist()) == pytest.approx(heights, abs=0.001)
    assert f"粒 {len(heights)} 個" in stage_runs(version).read()[-1].message


def test_a_box_without_any_splats(tools: InstalledTools, work_dir: Path) -> None:
    training = work_dir / "house" / "v1" / "training"
    training.mkdir(parents=True)
    write_splats(training / "splat.ply", [[1, 3, 5]])
    settings = load_settings(write_settings(work_dir, BOX), work_dir, STAGES)
    with pytest.raises(ProgramFailed, match=r"No Gaussians to write(.|\n)*粒が 1 つも入って"):
        run_stages(STAGES, settings, tools)


def test_a_box_with_the_corners_the_wrong_way_round_is_refused(work_dir: Path) -> None:
    text = BOX.replace("[9, 9, 9]", "[9, 0, 9]")
    with pytest.raises(PipelineError, match="min を max より小さくしてください"):
        load_settings(write_settings(work_dir, text), work_dir, STAGES)
