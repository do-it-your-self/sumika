import re
from collections.abc import Iterable
from itertools import product
from pathlib import Path
from shutil import rmtree
from types import SimpleNamespace
from typing import Any

import numpy as np
import pycolmap
import pytest
from PIL import Image, ImageFilter

from scan_pipeline.errors import NeedsPerson
from scan_pipeline.records import decisions, stage_runs
from scan_pipeline.settings import ScanSettings, load_settings
from scan_pipeline.stages import photo_set, position_repair
from scan_pipeline.workflow.runner import run_stages
from scan_processing.cameras.alignment import AlignmentCheck, SectionCheck, Spread
from scan_processing.cameras.matching import Device
from scan_processing.cameras.reference import ReferenceScan
from scan_processing.errors import ProgramFailed
from scan_processing.video.selection import ScoredFrame, write_frame_table
from tests.camera_models import PINHOLE, look_from, make_model
from tests.scan_pipeline.samples import write_settings

REPAIR = position_repair.STAGES
REGISTER, MOVE, TRIM = REPAIR
[GATE] = [stage for stage in photo_set.STAGES if stage.name == "alignment_gate"]
FAKE_TOOLS = SimpleNamespace(colmap="colmap")
pytestmark = pytest.mark.usefixtures("own_gpu_lock")


@pytest.fixture
def cameras(work_dir: Path) -> Path:
    """位置合わせまで済んだ、撮影位置のフォルダー。"""
    (work_dir / "house" / "reference").mkdir(parents=True)
    cameras = work_dir / "house" / "cameras-1"
    (cameras / "aligned" / "model").mkdir(parents=True)
    return cameras


def write_check(cameras: Path, *, lost: int) -> None:
    """目印はどれも重なったのに、最後の lost 枚の区間だけは、正しい場所にあるか分からない。"""
    near = Spread(median=0.01, p90=0.02, max=0.03)
    known = {"in_place": True, "off_m": 0.01, "turn_deg": 0.1}
    unknown = {"in_place": False, "off_m": None, "turn_deg": None}
    check = AlignmentCheck(
        photos=50,
        photos_placed=50,
        unplaced=[],
        sections=[
            SectionCheck(start_s=0, end_s=5, photos=50 - lost, **known),
            SectionCheck(start_s=6, end_s=9, photos=lost, **unknown),
        ],
        photos_checked=50 - lost,
        photos_doubtful=0,
        landmarks_tried=40,
        landmarks=40,
        close=40,
        close_m=0.2,
        position_m_of_close=near,
        rotation_deg_of_close=near,
        position_m=near,
        rotation_deg=near,
        worst=[],
    )
    (cameras / "aligned" / "check.json").write_text(check.model_dump_json(), encoding="utf-8")


def write_walk(work_dir: Path, times: dict[int, float]) -> list[str]:
    """times は、フレームの番号ごとの撮った時刻。返すのは、写真の名前。"""
    frames = [ScoredFrame(number, 0, time_s, 0.1) for number, time_s in times.items()]
    (work_dir / "house" / "frames").mkdir(parents=True)
    write_frame_table(work_dir / "house" / "frames" / "frames.csv", frames)
    return [frame.photo_name for frame in frames]


def write_reference(work_dir: Path, centers: dict[str, list[float]]) -> None:
    model_folder = work_dir / "house" / "reference" / "sparse" / "0"
    model_folder.mkdir(parents=True)
    make_model({name: look_from(center) for name, center in centers.items()}).write(model_folder)


def read_settings(work_dir: Path, text: str = "") -> ScanSettings:
    return load_settings(write_settings(work_dir, text), work_dir, [*REPAIR, GATE])


def last_message(cameras: Path) -> str:
    return stage_runs(cameras).read()[-1].message


def test_nothing_is_done_when_the_photos_are_where_they_should_be(
    work_dir: Path, cameras: Path
) -> None:
    write_check(cameras, lost=1)
    run_stages(REPAIR, read_settings(work_dir), FAKE_TOOLS)
    assert last_message(cameras) == "直すところはありません"
    assert list((cameras / "more_landmarks").iterdir()) == []
    assert list((cameras / "repaired").iterdir()) == []
    assert (cameras / "left_out.txt").read_text(encoding="utf-8") == ""
    assert position_repair.find_positions(cameras) == cameras / "aligned"


@pytest.mark.parametrize("step_s", [0.5, 1.25])
def test_photos_away_from_the_walk_are_left_out(
    work_dir: Path, cameras: Path, step_s: float
) -> None:
    (cameras / "repaired" / "model").mkdir(parents=True)
    numbers = [*range(60), *range(66, 69), *range(75, 140)]
    centers = {number: [0, 0, 0] for number in numbers}
    # 前後の写真が外されて残った 3 枚と、歩いて行って戻った 4 枚
    centers |= {number: [0, 0, 5 + number - 66] for number in range(66, 69)}
    centers |= {number: [3, 0, 0] for number in range(100, 104)}
    # くっきりした写真を選ぶので、間の写真が外れていなくても、間隔の 2 倍近くまで空く
    late = {number: 0.9 * sum(number >= start for start in (67, 100, 104)) for number in numbers}
    names = write_walk(work_dir, {n: step_s * (n + late[n]) for n in numbers})
    write_reference(work_dir, {"0.png": [0, 0, 0], "1.png": [0, 0, 4]})
    video = dict(zip(names, centers.values(), strict=True))
    poses = {
        name: look_from(center) for name, center in {**video, "images/0.png": [0, 9, 0]}.items()
    }
    make_model(poses).write(cameras / "repaired" / "model")

    run_stages([TRIM], read_settings(work_dir), None)
    left_out = (cameras / "left_out.txt").read_text(encoding="utf-8")
    assert left_out == "000066.jpg\n000067.jpg\n000068.jpg\n"
    assert "2 か所のうち 1 か所、3 枚" in last_message(cameras)
    [decision] = decisions(cameras).read()
    assert (decision.point, decision.context["isolated_s"]) == ("stray_photos", 3 * step_s)
    [lost, walked] = decision.context["runs"]
    assert lost == {
        "photos": 3,
        "start_s": 66 * step_s,
        "end_s": pytest.approx(68.9 * step_s),
        "away_m": 6,
        "gap_before_s": 7 * step_s,
        "step_before_m": 5,
        "gap_after_s": 7 * step_s,
        "step_after_m": 7,
        "from_reference_m": 2,
    }
    assert walked == {
        "photos": 4,
        "start_s": pytest.approx(101.8 * step_s),
        "end_s": pytest.approx(104.8 * step_s),
        "away_m": 3,
        "gap_before_s": pytest.approx(1.9 * step_s, abs=0.01),
        "step_before_m": 3,
        "gap_after_s": pytest.approx(1.9 * step_s, abs=0.01),
        "step_after_m": 3,
        "from_reference_m": 3,
    }


def test_every_photo_is_kept_when_none_is_away(work_dir: Path, cameras: Path) -> None:
    (cameras / "repaired" / "model").mkdir(parents=True)
    names = write_walk(work_dir, {number: number / 2 for number in range(20)})
    make_model({name: look_from([0, 0, 0]) for name in names}).write(cameras / "repaired" / "model")
    run_stages([TRIM], read_settings(work_dir), None)
    assert (cameras / "left_out.txt").read_text(encoding="utf-8") == ""
    assert decisions(cameras).read() == []


STILL = pycolmap.Sim3d()
MOVED = pycolmap.Sim3d(1.5, pycolmap.Rotation3d(np.array([0, 0.5, 0])), np.array([4, 0.5, -2]))
AWAY = pycolmap.Sim3d(0.6, pycolmap.Rotation3d(np.array([0, -1.0, 0])), np.array([-9, 0, 5]))
WALK = [
    (STILL, (0, 3, 6, 9)),
    (MOVED, (10, 13, 16, 19)),
    (MOVED, (20, 23)),
    (STILL, (30, 33, 36, 39)),
    (AWAY, ()),
]
"""10 枚ずつの区間ごとの、正しい場所からの動きと、同じ場所を写した基準の写真の番号。"""
TIMES = [0.5 * index + 20 * (index >= 20) for index in range(50)]
"""2 番目と 3 番目の区間の間だけ、20 秒空く。"""


@pytest.fixture
def walk(work_dir: Path) -> dict[str, pycolmap.Rigid3d]:
    """WALK のとおりに区間が動いているモデルを書く。返すのは、正しい撮影位置。"""
    house = work_dir / "house"
    (house / "frames").mkdir(parents=True)
    frames = [ScoredFrame(index, 0, time_s, 0.1) for index, time_s in enumerate(TIMES)]
    write_frame_table(house / "frames" / "frames.csv", frames)
    video = {
        frame.photo_name: look_from([0.2 * index, 0, 0], 5 * index)
        for index, frame in enumerate(frames)
    }
    known = {f"{index:02}.png": look_from([0.3 * index, 1, index % 4]) for index in range(40)}
    (house / "reference" / "sparse" / "0").mkdir(parents=True)
    make_model(known).write(house / "reference" / "sparse" / "0")
    # 番号が偶数の写真のほうが、くっきりしている
    (house / "reference" / "images").mkdir()
    sharp = Image.fromarray(np.random.default_rng(0).integers(0, 256, (80, 100), np.uint8))
    for index, name in enumerate(known):
        photo = sharp.filter(ImageFilter.GaussianBlur(3 * (index % 2)))
        photo.save(house / "reference" / "images" / name)

    placed, together = {}, []
    for number, (moved, seen_in) in enumerate(WALK):
        inside = list(video)[10 * number : 10 * number + 10]
        placed |= {name: moved.transform_camera_world(video[name]) for name in inside}
        for index in seen_in:
            placed[f"images/{index:02}.png"] = moved.transform_camera_world(
                known[f"{index:02}.png"]
            )
            together.append({f"images/{index:02}.png", inside[3]})
    cameras = house / "cameras-1"
    for folder in ("aligned", "more_landmarks"):
        (cameras / folder / "model").mkdir(parents=True)
        make_model(placed, seen_together=together).write(cameras / folder / "model")
    (cameras / "aligned" / "database.db").write_text("aligned")
    (cameras / "matches").mkdir()
    (cameras / "matches" / "device.txt").write_text("cpu")
    with pycolmap.Database.open(cameras / "more_landmarks" / "database.db") as database:
        camera = database.write_camera(PINHOLE)
        for name in [*video, *(f"images/{name}" for name in known)]:
            database.write_image(pycolmap.Image(name=name, camera_id=camera))
    write_check(cameras, lost=30)
    return video


def centers_of(images: Iterable[pycolmap.Image]) -> dict[str, list[float]]:
    return {image.name: image.projection_center().round(6).tolist() for image in images}


def test_compares_the_unchecked_stretches_with_more_of_the_reference(
    work_dir: Path, walk: dict[str, pycolmap.Rigid3d], monkeypatch: pytest.MonkeyPatch
) -> None:
    cameras = work_dir / "house" / "cameras-1"
    (cameras / "more_landmarks" / "model").rename(cameras / "found")
    (cameras / "more_landmarks" / "database.db").unlink()
    (cameras / "more_landmarks").rmdir()
    compared = []

    def register_landmarks(
        colmap: str,
        database: Path,
        model: Path,
        reference: ReferenceScan,
        pairs: list[tuple[str, str]],
        output: Path,
        device: Device,
    ) -> pycolmap.Reconstruction:
        assert device == Device.CPU
        assert (database, model) == (
            cameras / "more_landmarks" / "database.db",
            cameras / "aligned" / "model",
        )
        assert database.read_text() == "aligned"
        assert (reference.folder, output) == (
            work_dir / "house" / "reference",
            cameras / "more_landmarks" / "model",
        )
        compared.extend(pairs)
        found = [*list(walk)[:9], *(f"images/{index:02}.png" for index in range(17))]
        return make_model({name: look_from([0, 0, 0]) for name in found})

    monkeypatch.setattr(position_repair, "register_landmarks", register_landmarks)
    # 位置合わせを受け入れるという人の答えがあっても、間違った場所の区間は直す
    text = """
[judges]
alignment_acceptance = "human"
[answers.alignment_acceptance]
accept = true
reason = "ずれているのは庭だけ"
[stages.repair_register]
reference_every = 2
margin = 3
max_pairs = 400
"""
    run_stages([REGISTER], read_settings(work_dir, text), FAKE_TOOLS)

    [searched] = decisions(cameras).read()
    assert searched.point == "repair_reference_photos"
    assert searched.context == {
        # 3 秒前から 3 秒後までの写真を数える
        "stretches": [
            {"start_s": 5, "end_s": 34.5, "photos": 32, "seen_in": [10, 13, 16, 19, 20, 23]},
            {"start_s": 40, "end_s": 44.5, "photos": 16, "seen_in": []},
        ],
        "reference_photos": 40,
        "reference_every": 2,
        "margin": 3,
        "max_pairs": 400,
    }
    # 組が多すぎるので、動画の写真は 1 枚おきになる
    names = list(walk)
    around = product(range(8, 28, 2), range(4, 36, 2))
    everywhere = product(range(0, 40, 2), range(34, 50, 2))
    expected = {(f"images/{i:02}.png", names[j]) for i, j in {*around, *everywhere}}
    assert compared == sorted(expected)
    assert last_message(cameras) == (
        f"確かめられていない 2 か所を、基準の写真と {len(expected)} 組見比べ、"
        "位置の求まった目印が 14 枚から 17 枚になりました"
    )


@pytest.mark.parametrize(
    ("device", "lost", "expected"),
    [(Device.GPU, 2, True), (Device.CPU, 2, False), (Device.GPU, 1, False)],
    ids=["見比べる", "CPU で見比べる", "直す所が無い"],
)
def test_waits_for_the_gpu_only_to_compare_photos(
    cameras: Path, device: Device, lost: int, expected: bool
) -> None:
    write_check(cameras, lost=lost)
    (cameras / "matches").mkdir()
    (cameras / "matches" / "device.txt").write_text(device, encoding="utf-8")
    work = SimpleNamespace(folders=SimpleNamespace(cameras=cameras))
    assert REGISTER.uses_gpu(work) == expected


def test_tells_to_check_the_gpu_when_the_reference_photos_cannot_be_compared(
    work_dir: Path, walk: dict[str, pycolmap.Rigid3d], monkeypatch: pytest.MonkeyPatch
) -> None:
    def fail(*_: Any) -> None:
        raise ProgramFailed("COLMAP が失敗しました")

    rmtree(work_dir / "house" / "cameras-1" / "more_landmarks")
    monkeypatch.setattr(position_repair, "register_landmarks", fail)
    with pytest.raises(ProgramFailed, match="COLMAP が失敗しました\n.*GPU"):
        run_stages([REGISTER], read_settings(work_dir), FAKE_TOOLS)


KEEP = """
[judges]
repair_sections = "human"
[answers.repair_sections]
placements = [
    { section = 2, action = "move", fit_of = [1] },
    { section = 4, action = "keep", fit_of = [] },
]
reason = "3 番目は 2 番目と同じだけずれていて、5 番目は残しておきたい"
"""


@pytest.mark.parametrize(
    ("text", "kept", "in_place", "message"),
    [
        (
            "",
            range(40),
            range(40),
            "5 個の区間のうち 4 個を目印に合わせて動かしました。"
            "捨てたのは、動画の 40.0〜44.5 秒の 10 枚です。",
        ),
        (
            KEEP,
            range(50),
            range(40),
            "5 個の区間のうち 4 個を目印に合わせて動かしました。"
            "確かめられないまま残したのは、動画の 40.0〜44.5 秒の 10 枚です。",
        ),
    ],
    ids=["rule", "human"],
)
def test_puts_the_sections_back_where_they_should_be(
    work_dir: Path,
    walk: dict[str, pycolmap.Rigid3d],
    monkeypatch: pytest.MonkeyPatch,
    text: str,
    kept: list[int],
    in_place: list[int],
    message: str,
) -> None:
    cameras = work_dir / "house" / "cameras-1"
    truth = {name: pose.tgt_origin_in_src().tolist() for name, pose in walk.items()}
    names = list(walk)

    def solve_again(
        colmap: str,
        database: Path,
        photos: Path,
        model: pycolmap.Reconstruction,
        times: dict[str, float],
        output: Path,
        **limits: Any,
    ) -> pycolmap.Reconstruction:
        assert database == cameras / "more_landmarks" / "database.db"
        assert (photos, output) == (
            work_dir / "house" / "frames" / "photos",
            cameras / "repaired" / "model",
        )
        assert times == dict(zip(names, TIMES, strict=True))
        assert limits == {"min_points": 40, "max_jump": 9}
        moved = centers_of(map(model.image, model.reg_image_ids()))
        assert sorted(moved) == [names[index] for index in kept]
        for index in in_place:
            assert moved[names[index]] == pytest.approx(truth[names[index]], abs=1e-6)
        for index in {*kept} - {*in_place}:
            assert moved[names[index]] == pytest.approx(AWAY * np.array(truth[names[index]]))
        # 合わせ直すと、全体がまとめて動き、最初の写真が外れる。目印が 1 枚、間違った場所に足される
        output.mkdir()
        known = pycolmap.Reconstruction(work_dir / "house" / "reference" / "sparse" / "0")
        poses = {f"images/{i.name}": i.cam_from_world() for i in known.images.values()}
        poses |= {names[index]: walk[names[index]] for index in kept if index > 0}
        poses = {name: MOVED.transform_camera_world(pose) for name, pose in poses.items()}
        poses["images/07.png"] = look_from([50, 0, 0])
        return make_model(poses)

    monkeypatch.setattr(position_repair, "solve_again", solve_again)
    text = f"[stages.repair_move]\nmin_points = 40\nmax_jump = 9\n{text}"
    if "human" in text:
        with pytest.raises(NeedsPerson) as error:
            run_stages([MOVE], read_settings(work_dir, text), FAKE_TOOLS)
        [mark] = re.findall(r'material = "(\w+)"', str(error.value))
        text += f'material = "{mark}"'
    run_stages([MOVE], read_settings(work_dir, text), FAKE_TOOLS)

    assert last_message(cameras) == (
        f"{message}計算し直しても当てにならない 1 枚を外し、"
        f"動画の写真 {len(kept) - 1} 枚の位置が求まりました。"
        "目印 40 枚のうち 39 枚が 0.2 m 以内に重なりました"
    )
    assert position_repair.find_positions(cameras) == cameras / "repaired"
    check = position_repair.read_check(cameras / "repaired")
    assert (check.photos, check.photos_placed) == (50, len(kept) - 1)
    assert (check.landmarks_tried, check.landmarks) == (40, 40)
    assert (check.close, check.close_m) == (39, 0.2)
    repaired = centers_of(pycolmap.Reconstruction(cameras / "repaired" / "model").images.values())
    for index in kept[1:]:
        assert repaired[names[index]] == pytest.approx(truth[names[index]], abs=1e-5)
    [decision] = decisions(cameras).read()
    [short, lonely] = decision.context["sections"]
    assert (short["section"], short["start_s"], short["end_s"], short["photos"]) == (
        2,
        30,
        34.5,
        10,
    )
    assert [choice["fit_of"] for choice in short["choices"]] == [[], [0], [1], [3]]
    assert short["choices"][2] == {
        "fit_of": [1],
        "landmarks": 4,
        "close": 4,
        "turn_deg": 28.6,
        "scale": 0.667,
        "misses_m": [0, 0],
    }
    assert (short["choices"][0]["landmarks"], short["choices"][0]["close"]) == (14, 8)
    for wrong in (0, 1, 3):
        assert min(short["choices"][wrong]["misses_m"]) > 4
    assert (lonely["section"], lonely["choices"][0]["misses_m"]) == (4, [])
    assert (decision.context["close_m"], decision.context["drop_below"]) == (0.2, 100)
