import json
import re
from collections.abc import Iterator, Sequence
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest
from PIL import Image

from scan_pipeline.errors import NeedsPerson
from scan_pipeline.records import decisions, stage_runs
from scan_pipeline.settings import ScanSettings, load_settings
from scan_pipeline.stages import object_labels
from scan_pipeline.workflow.runner import run_stages
from scan_processing.labels.catalog import Label, read_known_labels
from scan_processing.labels.files import read_labels
from tests.camera_models import PINHOLE, look_from, make_model
from tests.scan_pipeline.samples import write_settings
from tests.splat_files import write_splats

LIST, SEGMENT, NAME, SPLIT = object_labels.STAGES
TOOLS = SimpleNamespace(segmentation_python="python", sam3_weights=Path("weights"))
RULE = '[judges]\nlabel_list = "rule"\n'
HUMAN = '[judges]\nlabel_list = "human"\n'
IDS = {label.name: label.id for label in read_known_labels()}
pytestmark = pytest.mark.usefixtures("own_gpu_lock")


@pytest.fixture
def version(work_dir: Path) -> Path:
    """写真が 5 枚ある、学習まで済んだスキャン。どの写真も、z の向きを正面から見る。"""
    photo_set = work_dir / "house" / "cameras-1" / "photos"
    (photo_set / "images").mkdir(parents=True)
    names = [f"{number:06}.jpg" for number in range(0, 50, 10)]
    for shade, name in enumerate(names):
        size = (PINHOLE.width, PINHOLE.height)
        Image.new("RGB", size, (50 * shade, 0, 0)).save(photo_set / "images" / name)
    (photo_set / "sparse" / "0").mkdir(parents=True)
    poses = {name: look_from([0.001 * number, 0, 0]) for number, name in enumerate(names)}
    make_model(poses).write(photo_set / "sparse" / "0")
    return work_dir / "house" / "v1"


def read_settings(version: Path, text: str = "", judges: str = RULE) -> ScanSettings:
    work_dir = version.parents[1]
    return load_settings(write_settings(work_dir, judges + text), work_dir, object_labels.STAGES)


def last_message(version: Path) -> str:
    return stage_runs(version).read()[-1].message


def searched(version: Path) -> dict[str, dict]:
    labels = json.loads((version / "searched_labels.json").read_text(encoding="utf-8"))
    return {label["name"]: label for label in labels}


def test_searches_for_what_the_rule_keeps(version: Path) -> None:
    run_stages([LIST], read_settings(version, "[stages.label_list]\nsamples = 3"), None)
    names = [label.name for label in read_known_labels() if label.group != "never"]
    assert [*searched(version)] == names
    assert searched(version)["window"] == {
        "name": "window",
        "ja": "窓",
        "kind": "object",
        "prompt": "window",
        "id": IDS["window"],
    }
    assert last_message(version).startswith(f"{len(names)} 個の名前を探します: ")
    with Image.open(version / "photo_samples.jpg") as sheet:
        shades = [sheet.getpixel((240 + 480 * column, 180))[0] for column in range(4)]
    # 5 枚のうち、始めと、真ん中と、終わり
    assert shades == pytest.approx([0, 100, 200, 0], abs=4)


def test_the_names_are_decided_from_the_known_ones_and_a_few_photos(version: Path) -> None:
    # 見本は 12 枚までで、写真は 5 枚しかない
    run_stages([LIST], read_settings(version), None)
    [decision] = decisions(version).read()
    known = {
        group: [label.name for label in read_known_labels() if label.group == group]
        for group in ("always", "usual", "never")
    }
    material = decision.context
    assert {label["name"] for label in material["labels"]} == {*known["always"], *known["usual"]}
    assert material["fixed"] == known["always"]
    assert [label["name"] for label in material["never"]] == known["never"]
    assert material["photos"] == [f"{number:06}.jpg" for number in range(0, 50, 10)]


def test_a_new_name_gets_a_number_that_no_known_name_has(version: Path) -> None:
    answer = """
[answers.label_list]
reason = "この家には和室がある"
remove = ["piano"]
add = [
  { name = "tatami", ja = "畳", kind = "surface", prompt = "tatami mat" },
  { name = "shrine", ja = "神棚", kind = "object", prompt = "household shrine" },
]
"""
    with pytest.raises(NeedsPerson) as asked:
        run_stages([LIST], read_settings(version, judges=HUMAN), None)
    [mark] = re.findall('material = "[0-9a-f]+"', str(asked.value))
    run_stages([LIST], read_settings(version, answer + mark, HUMAN), None)
    labels = searched(version)
    assert "piano" not in labels
    assert labels["tatami"]["id"] == max(IDS.values()) + 1
    assert labels["shrine"]["id"] == max(IDS.values()) + 2


class FakeSegmenter:
    """写真の左半分を窓、右半分を椅子、下の端を床とする。fails_at 枚目で止まる。"""

    def __init__(self) -> None:
        self.asked: list[list[str]] = []
        self.fails_at: int | None = None

    def __call__(
        self,
        python: str,
        weights: Path,
        photos: Sequence[Path],
        labels: Sequence[Label],
        threshold: float,
    ) -> Iterator[np.ndarray]:
        self.asked.append([photo.name for photo in photos])
        for number, _photo in enumerate(photos):
            if number == self.fails_at:
                raise KeyboardInterrupt
            painted = np.full((PINHOLE.height, PINHOLE.width), IDS["window"], np.uint8)
            painted[:, PINHOLE.width // 2 :] = IDS["chair"]
            painted[PINHOLE.height - 10 :] = IDS["floor"]
            yield painted


@pytest.fixture
def segmenter(monkeypatch: pytest.MonkeyPatch) -> FakeSegmenter:
    segmenter = FakeSegmenter()
    monkeypatch.setattr(object_labels, "segment_photos", segmenter)
    return segmenter


def masks_in_use(version: Path) -> Path:
    return version / "sam3" / (version / "sam3" / "in_use.txt").read_text(encoding="utf-8")


def test_goes_on_from_the_photo_where_it_was_stopped(
    version: Path, segmenter: FakeSegmenter
) -> None:
    settings = read_settings(version)
    segmenter.fails_at = 2
    with pytest.raises(KeyboardInterrupt):
        run_stages([LIST, SEGMENT], settings, TOOLS)
    segmenter.fails_at = None
    run_stages([LIST, SEGMENT], settings, TOOLS)
    assert segmenter.asked == [["000000.jpg", "000020.jpg", "000040.jpg"], ["000040.jpg"]]
    assert last_message(version).endswith("（2 枚は、前に切り抜いてありました）")
    names = sorted(path.name for path in masks_in_use(version).iterdir())
    assert names == ["000000.png", "000020.png", "000040.png"]
    with Image.open(masks_in_use(version) / "000040.png") as mask:
        assert (mask.getpixel((10, 40)), mask.getpixel((90, 40))) == (IDS["window"], IDS["chair"])


@pytest.mark.parametrize("change", ["threshold", "photo", "name", "number"])
def test_masks_of_other_settings_are_kept_and_not_used(
    version: Path, segmenter: FakeSegmenter, change: str
) -> None:
    run_stages([LIST, SEGMENT], read_settings(version), TOOLS)
    assert last_message(version).endswith("切り抜きました")
    before = masks_in_use(version)
    photo = version.parent / "cameras-1" / "photos" / "images" / "000020.jpg"
    text = ""
    if change == "threshold":
        text = "[stages.sam3]\nthreshold = 0.5"
    elif change == "photo":
        Image.new("RGB", (PINHOLE.width, PINHOLE.height), (9, 9, 9)).save(photo)
    elif change == "name":
        photo.rename(photo.with_name("000021.jpg"))
    else:
        path = version / "searched_labels.json"
        number = f'"id": {IDS["window"]}'
        assert number in path.read_text(encoding="utf-8")
        path.write_text(
            path.read_text(encoding="utf-8").replace(number, '"id": 250'), encoding="utf-8"
        )
    run_stages([LIST, SEGMENT], read_settings(version, text), TOOLS, "sam3")
    assert masks_in_use(version) != before
    assert len(segmenter.asked[-1]) == 3
    assert len([*before.iterdir()]) == 3
    # もとに戻すと、前の切り抜きを使う
    if change == "threshold":
        run_stages([LIST, SEGMENT], read_settings(version), TOOLS, "sam3")
        assert masks_in_use(version) == before
        assert segmenter.asked[-1] == []
        assert last_message(version).endswith("（3 枚は、前に切り抜いてありました）")


def test_masks_are_made_again_when_nothing_changed(version: Path, segmenter: FakeSegmenter) -> None:
    """切り抜きが壊れたときや、重みを替えたときに、作り直せる。"""
    settings = read_settings(version)
    run_stages([LIST, SEGMENT], settings, TOOLS)
    segmenter.fails_at = 1
    with pytest.raises(KeyboardInterrupt):
        run_stages([LIST, SEGMENT], settings, TOOLS, "sam3")
    segmenter.fails_at = None
    # 途中で止めたら、作り直した分は残して、続きから切り抜く
    run_stages([LIST, SEGMENT], settings, TOOLS)
    assert [len(asked) for asked in segmenter.asked] == [3, 3, 2]


def test_a_new_list_of_the_same_names_keeps_the_masks(
    version: Path, segmenter: FakeSegmenter
) -> None:
    settings = read_settings(version)
    run_stages([LIST, SEGMENT], settings, TOOLS)
    run_stages([LIST, SEGMENT], settings, TOOLS, "label_list")
    assert [len(asked) for asked in segmenter.asked] == [3, 0]


def write_web_splat(version: Path, points: np.ndarray) -> None:
    """points は、撮影位置と同じ、y が下を向く座標。"""
    (version / "out" / "splat").mkdir(parents=True)
    (version / "out" / "splat" / "splat.sog").write_bytes(b"abc")
    write_splats(version / "web_splats.ply", points * (1, -1, -1))


def test_names_the_splats_and_splits_them_into_objects(
    version: Path, segmenter: FakeSegmenter
) -> None:
    chance = np.random.default_rng(0)
    # カメラは z の向きを見るので、x が負の粒は写真の左半分に、正の粒は右半分に写る
    window = chance.uniform([-0.9, -0.5, 2.00], [-0.7, -0.3, 2.02], (400, 3))
    chair = chance.uniform([0.3, 0.2, 2.00], [0.5, 0.4, 2.02], (500, 3))
    outside = np.array([[0, 0, -3.0]])
    write_web_splat(version, np.concatenate([outside, window, chair]))

    run_stages(object_labels.STAGES, read_settings(version), TOOLS)
    named, split = (read_labels(version / "labels" / name) for name in ("named", "split"))
    assert np.array_equal(named.labels, [0] + [IDS["window"]] * 400 + [IDS["chair"]] * 500)
    assert np.array_equal(split.labels, named.labels)
    assert (named.table.objects, {*named.objects.tolist()}) == ([], {0})
    numbers = {each.label: each.id for each in split.table.objects}
    assert sorted(numbers) == sorted([IDS["window"], IDS["chair"]])
    expected = [0] + [numbers[IDS["window"]]] * 400 + [numbers[IDS["chair"]]] * 500
    assert np.array_equal(split.objects, expected)
    [box] = [each.box for each in split.table.objects if each.label == IDS["chair"]]
    # 物の範囲は、y が上を向くブラウザーの座標
    assert box.min == pytest.approx((0.3, -0.4, -2.02), abs=0.02)
    assert box.max == pytest.approx((0.5, -0.2, -2.00), abs=0.02)

    table = split.table
    assert (table.splat.file, table.splats) == ("splat.sog", 901)
    assert [table.labels[0].name, len(table.labels)] == ["unknown", len(searched(version)) + 1]
    assert table.method == {
        "photos": 3,
        "depth_m": 0.05,
        "min_votes": 2,
        "min_share": 0.25,
        "objects": {"gap_m": 0.04, "min_splats": 300, "box_percentiles": [2, 98]},
    }
    messages = [run.message for run in stage_runs(version).read() if run.status == "done"]
    assert messages[-2:] == [
        "写真 3 枚の切り抜きから、粒の 99.9% に名前が付きました",
        "2 個の物に分かれました（多い順に 窓 1、木の椅子 1）",
    ]


@pytest.mark.parametrize(
    ("changed", "named", "objects"),
    [
        ("", 1203, ["chair", "chair"]),
        ("label_vote]\ndepth_m = 0.2", 1204, ["chair", "chair"]),
        ("label_vote]\nmin_votes = 4", 0, []),
        ("label_vote]\nmin_share = 0.7", 1202, ["chair", "chair"]),
        ("objects]\ngap_m = 0.2", 1203, ["chair"]),
        ("objects]\nmin_splats = 200", 1203, ["window", "chair", "chair"]),
    ],
)
def test_the_settings_change_which_splats_have_names(
    version: Path, segmenter: FakeSegmenter, changed: str, named: int, objects: list[str]
) -> None:
    chance = np.random.default_rng(0)

    def fill(corner: list[float], count: int) -> np.ndarray:
        return chance.uniform(corner, np.add(corner, 0.03), (count, 3))

    groups = [
        # 床は、1 つずつの物に分けない
        fill([0, 0.75, 2], 400),
        fill([0.3, 0, 2], 300),
        # 上の椅子と 10 cm 離れた椅子
        fill([0.43, 0, 2], 301),
        fill([-0.5, 0, 2], 200),
        # 2 枚の写真では椅子、1 枚では窓の画素に写る
        np.array([[0.1 / 90 * 2, 0.5, 2]]),
        # 10 cm 奥に、別の粒がある
        np.array([[0.7, 0.3, 2.1], [0.7 / 2.1 * 2, 0.3 / 2.1 * 2, 2.0]]),
    ]
    write_web_splat(version, np.concatenate(groups))
    text = ""
    if changed:
        text = f"[stages.{changed}"
    run_stages(object_labels.STAGES, read_settings(version, text), TOOLS)
    split = read_labels(version / "labels" / "split")
    names = {number: name for name, number in IDS.items()}
    assert np.count_nonzero(split.labels) == named
    assert sorted(names[each.label] for each in split.table.objects) == sorted(objects)
