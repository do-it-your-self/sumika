from datetime import UTC, datetime
from pathlib import Path

import pytest

from scan_pipeline.errors import PipelineError
from scan_pipeline.records import RunStatus, StageRun, stage_runs


def make_run(name: str) -> StageRun:
    return StageRun(
        id=f"id-{name}",
        stage=name,
        scan="house/v1",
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


@pytest.mark.parametrize(
    "cut_off",
    [
        make_run("x").model_dump_json().encode()[:40],
        # 文字の途中で切れた形と、最後の改行だけが無い形
        '{"message":"窓'.encode()[:-1],
        make_run("x").model_dump_json().encode(),
        b"\0" * 300,
        b"\n",
    ],
)
def test_a_last_line_that_was_cut_off_is_as_if_it_was_never_written(
    work_dir: Path, cut_off: bytes
) -> None:
    records = stage_runs(work_dir)
    records.append(make_run("a"))
    with (work_dir / "records" / "stage_runs.jsonl").open("ab") as file:
        file.write(cut_off)
    assert records.read() == [make_run("a")]
    records.append(make_run("b"))
    assert records.read() == [make_run("a"), make_run("b")]


def test_a_broken_line_in_the_middle_is_pointed_out(work_dir: Path) -> None:
    records = stage_runs(work_dir)
    for name in ("a", "b", "c"):
        records.append(make_run(name))
    path = work_dir / "records" / "stage_runs.jsonl"
    path.write_bytes(path.read_bytes().replace(b'"id-b"', b'"id-b'))
    with pytest.raises(PipelineError, match=r"stage_runs.jsonl の 2 行目を読めません\n.*JSON"):
        records.read()


def test_a_last_line_with_other_items_is_not_taken_for_one_that_was_cut_off(
    work_dir: Path,
) -> None:
    records = stage_runs(work_dir)
    records.append(make_run("a"))
    path = work_dir / "records" / "stage_runs.jsonl"
    path.write_bytes(path.read_bytes().replace(b'"stage"', b'"step"'))
    before = path.read_bytes()
    with pytest.raises(PipelineError, match="1 行目を読めません\nstage: "):
        records.read()
    records.append(make_run("b"))
    assert path.read_bytes().startswith(before)
