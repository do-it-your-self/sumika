from datetime import UTC, datetime
from pathlib import Path

from scan_pipeline.records import RunStatus, StageRun, stage_runs


def make_run(name: str) -> StageRun:
    return StageRun(
        id=f"id-{name}",
        stage=name,
        status=RunStatus.DONE,
        params={"stages": {name: {"size": 1}}},
        based_on=None,
        message="窓を 3 つ見つけました",
        started_at=datetime(2026, 12, 1, tzinfo=UTC),
    )


def test_records_are_added_one_line_at_a_time(work_dir: Path) -> None:
    records = stage_runs(work_dir)
    assert records.read() == []
    records.append(make_run("a"))
    records.append(make_run("b"))
    assert stage_runs(work_dir).read() == [make_run("a"), make_run("b")]
    text = (work_dir / "records" / "stage_runs.jsonl").read_text(encoding="utf-8")
    assert len(text.splitlines()) == 2
    assert "窓を 3 つ見つけました" in text
