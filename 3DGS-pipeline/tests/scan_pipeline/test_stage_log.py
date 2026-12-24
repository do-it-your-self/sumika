import logging
from pathlib import Path

import pytest

from scan_pipeline.workflow.stage_log import show_on_screen, write_to

logger = logging.getLogger("scan_processing.sample")


def test_the_file_gets_the_details_and_the_screen_only_the_summary(
    work_dir: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    show_on_screen()
    path = work_dir / "logs" / "stage.log"
    with write_to(path):
        logger.debug("細かい経過")
        logger.info("まとめ")
    logger.info("次の工程")
    text = path.read_text(encoding="utf-8")
    assert "細かい経過" in text
    assert "まとめ" in text
    assert "次の工程" not in text
    assert capsys.readouterr().out.splitlines() == ["まとめ", "次の工程"]


def test_adds_to_the_log_of_the_last_run(work_dir: Path) -> None:
    path = work_dir / "stage.log"
    for number in (1, 2):
        with write_to(path):
            logger.info("%d 回目", number)
    assert [line.split()[-2:] for line in path.read_text(encoding="utf-8").splitlines()] == [
        ["1", "回目"],
        ["2", "回目"],
    ]
