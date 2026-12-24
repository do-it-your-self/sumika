"""2 回の学習の工程を通しで流す。学習・描画・修復のソフトだけを、小さなふりに差し替える。"""

from collections.abc import Iterator, Sequence
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pycolmap
import pytest
from PIL import Image

from scan_pipeline.decision_points.training_budget import TrainingPhotos
from scan_pipeline.decisions.desk import mark_material
from scan_pipeline.records import decisions, stage_runs
from scan_pipeline.settings import load_settings
from scan_pipeline.stages import splat_training
from scan_pipeline.workflow.runner import run_stages
from scan_processing.training import exposure, eye_views, scoring
from scan_processing.training.brush import TrainingPlan
from scan_processing.training.exposure import read_gains
from scan_processing.training.restoration import Fixer
from tests.camera_models import PINHOLE, look_from, make_model
from tests.scan_pipeline.samples import write_settings
from tests.splat_files import write_splats

pytestmark = pytest.mark.usefixtures("own_gpu_lock")

STAGES = splat_training.STAGES
NAMES = [f"{number:06}.jpg" for number in range(0, 300, 30)]
HELD_OUT = NAMES[4:6]
TOOLS = SimpleNamespace(
    brush="brush", rendering_python="python", fixer=Fixer("docker", "fixer", Path("weights"))
)
SMALL = """
[stages.eye_views]
places = 2
"""


class FakeSoftware:
    """学習・描画・修復のふりをして、何を渡されたかを覚える。"""

    def __init__(self) -> None:
        self.trained: list[tuple[Path, TrainingPlan]] = []
        """学習した写真の一式と、計画。"""
        self.gray = {"round_1": 100, "round_2": 100}
        """それぞれの回の Splat を描いたときの明るさ。"""

    def train(self, _brush: str, photo_set: Path, plan: TrainingPlan, output: Path) -> int:
        self.trained.append((photo_set, plan))
        output.mkdir()
        write_splats(output / "splat.ply", [[0, 0, 0]] * 5)
        return 5

    def draw(
        self, _python: str, splat: Path, model: pycolmap.Reconstruction, names: Sequence[str]
    ) -> Iterator[np.ndarray]:
        for name in names:
            camera = model.camera(model.find_image_with_name(name).camera_id)
            yield np.full((camera.height, camera.width, 3), self.gray[splat.parent.name], np.uint8)

    def restore(self, _fixer: Fixer, pictures: Path, output: Path) -> None:
        """1 か所目の最後の画面だけ、うまく直せなかったことにする。"""
        output.mkdir()
        sharp = np.random.default_rng(0).integers(0, 255, (576, 1024, 3), np.uint8)
        for path in pictures.iterdir():
            Image.fromarray(sharp).save(output / path.name)
        Image.new("RGB", (1024, 576)).save(output / "eye_000_2.png")


@pytest.fixture
def software(monkeypatch: pytest.MonkeyPatch) -> FakeSoftware:
    software = FakeSoftware()
    monkeypatch.setattr(splat_training, "train_splat", software.train)
    monkeypatch.setattr(splat_training, "restore_pictures", software.restore)
    for module in (exposure, eye_views, scoring):
        monkeypatch.setattr(module, "render_photos", software.draw)
    return software


@pytest.fixture
def house(work_dir: Path) -> Path:
    """学習に使う写真の一式がそろった家。写真の明るさは 120。"""
    house = work_dir / "house"
    poses = {name: look_from([number, -1.6, 0]) for number, name in enumerate(NAMES)}
    learned = {name: pose for name, pose in poses.items() if name not in HELD_OUT}
    for folder, chosen in (("photos", poses), ("training_photos", learned)):
        write_photo_set(house / "cameras-1" / folder, chosen)
    (house / "cameras-1" / "held_out.txt").write_text("\n".join(HELD_OUT), encoding="utf-8")
    write_photo_set(house / "reference", {"a.jpg": look_from([50, -1.6, 0])})
    return house


def write_photo_set(folder: Path, poses: dict[str, pycolmap.Rigid3d]) -> None:
    (folder / "images").mkdir(parents=True)
    for name in poses:
        photo = Image.new("RGB", (PINHOLE.width, PINHOLE.height), (120, 120, 120))
        photo.save(folder / "images" / name)
    (folder / "sparse" / "0").mkdir(parents=True)
    make_model(poses).write(folder / "sparse" / "0")


def train_twice(house: Path, text: str = "") -> Path:
    """学習の工程を流し、結果のフォルダーを返す。"""
    settings = load_settings(write_settings(house.parent, SMALL + text), house.parent, STAGES)
    run_stages(STAGES, settings, TOOLS)
    return house / "v1" / "training"


def test_the_second_round_learns_from_restored_views_as_well(
    software: FakeSoftware, house: Path
) -> None:
    training = train_twice(house)
    [(first_set, first), (second_set, second)] = software.trained
    assert first_set == house / "cameras-1" / "training_photos"
    assert second_set == training / "second_photos"
    assert (first.steps, first.growth_steps, first.max_splats) == (5_000, 2_500, 3_000_000)
    assert first.sh_degree == second.sh_degree == 1

    # 基準の写真は 1 枚なので、視点は 1 か所だけになる
    views = pycolmap.Reconstruction(training / "eye_views" / "sparse" / "0")
    names = [f"eye_000_{turn}.png" for turn in range(3)]
    assert sorted(image.name for image in views.images.values()) == names
    assert {image.projection_center()[0] for image in views.images.values()} == {50}

    images = second_set / "images"
    copies = {f"eye_000_{turn}_{copy}.jpg" for turn in range(2) for copy in range(2)}
    learned = {*NAMES} - {*HELD_OUT}
    assert {path.name for path in images.iterdir()} == learned | copies
    with Image.open(images / NAMES[0]) as photo:
        assert photo.convert("L").getpixel((9, 9)) == pytest.approx(100, abs=1)


def test_the_brightness_of_every_photo_is_measured(software: FakeSoftware, house: Path) -> None:
    gains = read_gains(train_twice(house) / "gains.csv")
    assert [*gains] == NAMES
    for gain in gains.values():
        assert gain.tolist() == pytest.approx([1.2] * 3, abs=0.02)


@pytest.mark.parametrize(
    ("second_gray", "chosen"), [(100, "round_2"), (90, "round_1")], ids=["同じ", "悪い"]
)
def test_uses_the_round_that_is_closer_to_the_photos_kept_aside(
    software: FakeSoftware, house: Path, second_gray: int, chosen: str
) -> None:
    software.gray["round_2"] = second_gray
    training = train_twice(house)
    assert (training / "splat.ply").samefile(training / chosen / "splat.ply")
    [decision] = [record for record in decisions(training).read() if record.point == "round_choice"]
    assert decision.context["first"]["photos"] == len(HELD_OUT)
    last = stage_runs(training).read()[-1]
    assert last.message.startswith({"round_1": "1 回目", "round_2": "2 回目"}[chosen])


def test_the_steps_of_each_round_can_be_decided_by_a_person(
    software: FakeSoftware, house: Path
) -> None:
    # 明るさをそろえた写真 8 枚と、くっきりした画面 2 枚を 2 枚ずつ
    seen = TrainingPhotos(photos=12, uses_per_photo=16, max_splats=3_000_000)
    answer = f"""
[judges]
training_budget_2 = "human"
[answers.training_budget_2]
material = "{mark_material(seen)}"
steps = 7000
growth_steps = 3000
max_splats = 400000
reason = "庭が広い"
"""
    train_twice(house, answer)
    [(_, first), (_, second)] = software.trained
    assert first.steps == 5_000
    assert second == TrainingPlan(steps=7_000, growth_steps=3_000, max_splats=400_000, sh_degree=1)
