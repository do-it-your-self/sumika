from collections.abc import Mapping, Sequence
from dataclasses import replace
from pathlib import Path

import pytest

from scan_processing.errors import ProcessingError
from scan_processing.splats.ply import count_splats
from scan_processing.training import brush
from scan_processing.training.brush import TrainingPlan, train_splat
from tests.splat_files import write_splats

PLAN = TrainingPlan(steps=10_000, growth_steps=5_000, max_splats=1_000_000, sh_degree=1)


class FakeBrush:
    """学習したふりをして、決まった回ごとに Splat を書き出す。粒の数は、その回数にする。"""

    def __init__(self) -> None:
        self.runs: list[dict[str, float]] = []
        """動かしたときに渡された値。"""
        self.stops_at: int | None = None
        """この回まで進むと、次のファイルを書きかけて止まる。"""
        self.starts: list[int | None] = []
        """始めの Splat の、粒の数。"""

    def __call__(
        self, command: Sequence[str | Path], *, cwd: Path, variables: Mapping[str, str]
    ) -> None:
        _, photos, *arguments = command
        options = dict(argument.removeprefix("--").split("=", 1) for argument in arguments)
        folder, name = Path(options.pop("export-path")), options.pop("export-name")
        self.runs.append({name: float(value) for name, value in options.items()})
        assert (photos / "images" / "000030.jpg").read_text() == "写真"
        assert (photos / "sparse" / "0" / "images.bin").exists()
        start = photos / "init.ply"
        self.starts.append(None)
        if start.exists():
            self.starts[-1] = count_splats(start)

        first, last = int(options["start-iter"]), int(options["total-steps"])
        for step in range(first + 1, last + 1):
            if step % int(options["export-every"]) != 0 and step != last:
                continue
            path = folder / name.replace("{iter}", f"{step:0{len(str(last))}}")
            write_splats(path, [[0, 0, 0]] * step)
            if step == self.stops_at:
                path.write_bytes(path.read_bytes()[:-1])
                self.stops_at = None
                raise KeyboardInterrupt


@pytest.fixture
def fake(monkeypatch: pytest.MonkeyPatch) -> FakeBrush:
    fake = FakeBrush()
    monkeypatch.setattr(brush, "run_program", fake)
    return fake


@pytest.fixture
def photo_set(work_dir: Path) -> Path:
    folder = work_dir / "photos"
    (folder / "images").mkdir(parents=True)
    (folder / "images" / "000030.jpg").write_text("写真")
    (folder / "sparse" / "0").mkdir(parents=True)
    (folder / "sparse" / "0" / "images.bin").touch()
    return folder


def test_leaves_only_the_last_splat(fake: FakeBrush, photo_set: Path, work_dir: Path) -> None:
    output = work_dir / "round_1"
    assert train_splat("brush", photo_set, PLAN, output) == PLAN.steps
    assert [path.name for path in output.iterdir()] == ["splat.ply"]
    assert count_splats(output / "splat.ply") == PLAN.steps
    [run] = fake.runs
    assert fake.starts == [None]
    given = {name: run[name] for name in ("start-iter", "total-steps", "growth-stop-iter")}
    assert given == {"start-iter": 0, "total-steps": 10_000, "growth-stop-iter": 5_000}
    assert (run["max-splats"], run["sh-degree"]) == (1_000_000, 1)
    assert not (photo_set / "init.ply").exists()


def test_goes_on_from_the_last_splat_that_was_written_to_the_end(
    fake: FakeBrush, photo_set: Path, work_dir: Path
) -> None:
    fake.stops_at = 3 * 1001
    with pytest.raises(KeyboardInterrupt):
        train_splat("brush", photo_set, PLAN, work_dir / "round_1")
    assert train_splat("brush", photo_set, PLAN, work_dir / "round_1") == PLAN.steps
    assert fake.starts == [None, 2 * 1001]
    assert [run["start-iter"] for run in fake.runs] == [0, 2 * 1001]
    assert [path.name for path in (work_dir / "round_1").iterdir()] == ["splat.ply"]


def test_writes_the_splat_just_after_splats_were_added(
    fake: FakeBrush, photo_set: Path, work_dir: Path
) -> None:
    train_splat("brush", photo_set, replace(PLAN, steps=25_000), work_dir / "round_1")
    [run] = fake.runs
    assert run["export-every"] % run["refine-every"] == 1
    assert round(25_000 / run["export-every"]) == 10


def test_can_be_stopped_more_than_once(fake: FakeBrush, photo_set: Path, work_dir: Path) -> None:
    for exports in (3, 7):
        fake.stops_at = exports * 1001
        with pytest.raises(KeyboardInterrupt):
            train_splat("brush", photo_set, PLAN, work_dir / "round_1")
    assert train_splat("brush", photo_set, PLAN, work_dir / "round_1") == PLAN.steps
    # 続きからの回数も、始めからの回数で数える
    assert [run["start-iter"] for run in fake.runs] == [0, 2 * 1001, 6 * 1001]
    assert fake.starts == [None, 2 * 1001, 6 * 1001]


def test_a_short_training_is_not_written_at_every_step(
    fake: FakeBrush, photo_set: Path, work_dir: Path
) -> None:
    train_splat("brush", photo_set, replace(PLAN, steps=1_000), work_dir / "round_1")
    assert fake.runs[0]["export-every"] == 201


@pytest.mark.parametrize("rate", ["lr-mean", "lr-scale"])
def test_the_learning_rates_go_on_falling_where_they_were(
    fake: FakeBrush, photo_set: Path, work_dir: Path, rate: str
) -> None:
    fake.stops_at = 5 * 1001
    with pytest.raises(KeyboardInterrupt):
        train_splat("brush", photo_set, PLAN, work_dir / "round_1")
    train_splat("brush", photo_set, PLAN, work_dir / "round_1")
    whole, rest = fake.runs

    def find_rate(run: dict[str, float], steps: int) -> float:
        """Brush は、動かし始めてからの回数だけで、値を下げる。"""
        first, last = run[rate], run[f"{rate}-end"]
        return first * (last / first) ** (steps / PLAN.steps)

    done = 4 * 1001
    assert rest[rate] < whole[rate]
    for step in (done, done + 1, PLAN.steps):
        assert find_rate(rest, step - done) == pytest.approx(find_rate(whole, step))


def test_does_not_go_on_from_a_result_of_another_plan(
    fake: FakeBrush, photo_set: Path, work_dir: Path
) -> None:
    fake.stops_at = 8 * 1001
    with pytest.raises(KeyboardInterrupt):
        train_splat("brush", photo_set, PLAN, work_dir / "round_1")
    shorter = replace(PLAN, steps=6_000)
    assert train_splat("brush", photo_set, shorter, work_dir / "round_1") == 6_000
    assert fake.starts == [None, None]
    assert [path.name for path in (work_dir / "round_1").iterdir()] == ["splat.ply"]


def test_tells_when_the_last_splat_could_not_be_written(
    monkeypatch: pytest.MonkeyPatch, photo_set: Path, work_dir: Path
) -> None:
    def run_out_of_space(_command: Sequence[str | Path], *, cwd: Path, **_: object) -> None:
        write_splats(cwd / "01001.ply", [[0, 0, 0]])

    monkeypatch.setattr(brush, "run_program", run_out_of_space)
    with pytest.raises(ProcessingError, match="10000 回のうち 1001 回目まで.*ディスクの空き"):
        train_splat("brush", photo_set, PLAN, work_dir / "round_1")
    assert not (work_dir / "round_1" / "splat.ply").exists()
