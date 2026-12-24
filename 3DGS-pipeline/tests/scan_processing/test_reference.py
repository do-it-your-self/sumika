from collections.abc import Callable
from pathlib import Path

import numpy as np
import pycolmap
import pytest
from PIL import Image, ImageFilter

from scan_processing.cameras.reference import check_photos, choose_landmarks, load_reference
from scan_processing.errors import ProcessingError
from tests.camera_models import PINHOLE, look_from, make_model


def write_reference(folder: Path, model: pycolmap.Reconstruction) -> Path:
    (folder / "sparse" / "0").mkdir(parents=True)
    model.write(folder / "sparse" / "0")
    return folder


def write_photos(folder: Path, blurs: dict[str, float]) -> None:
    """blurs は、写真の名前ごとの、ぼかす半径。"""
    pattern = np.random.default_rng(0).integers(0, 256, (PINHOLE.height, PINHOLE.width), np.uint8)
    (folder / "images").mkdir()
    for name, radius in blurs.items():
        photo = Image.fromarray(pattern).filter(ImageFilter.GaussianBlur(radius))
        photo.save(folder / "images" / name)


def tilt(degrees: float) -> pycolmap.Rotation3d:
    """横の軸のまわりの回転。"""
    return pycolmap.Rotation3d(np.array([np.radians(degrees), 0, 0]))


def cut(path: Path) -> None:
    content = path.read_bytes()
    path.write_bytes(content[: len(content) // 2])


def test_reads_the_poses_in_the_order_of_the_names(work_dir: Path) -> None:
    model = make_model({"b.png": look_from([1, 2, 3], 40), "a.png": look_from([4, 5, 6])})
    reference = load_reference(write_reference(work_dir, model))
    assert list(reference.poses) == ["images/a.png", "images/b.png"]
    pose = reference.poses["images/b.png"]
    assert pose.tgt_origin_in_src().tolist() == pytest.approx([1, 2, 3])
    assert np.degrees(pose.rotation.angle()) == pytest.approx(40)
    assert reference.camera.params.tolist() == PINHOLE.params.tolist()


def test_refuses_a_folder_without_poses(work_dir: Path) -> None:
    with pytest.raises(ProcessingError, match="基準のスキャンの撮影位置が .* にありません"):
        load_reference(work_dir)


@pytest.mark.parametrize(
    "damage",
    [
        lambda model: [path.unlink() for path in model.iterdir()],
        lambda model: (model / "images.bin").unlink(),
        lambda model: (model / "images.bin").write_bytes(b""),
        lambda model: cut(model / "images.bin"),
        lambda model: cut(model / "points3D.bin"),
    ],
    ids=["nothing", "no images", "empty images", "cut images", "cut points"],
)
def test_refuses_poses_that_cannot_be_read(work_dir: Path, damage: Callable) -> None:
    model = make_model({f"{number}.png": look_from([number, 0, 0]) for number in range(20)})
    damage(write_reference(work_dir, model) / "sparse" / "0")
    with pytest.raises(ProcessingError, match="から読めません.*途中で切れていないか"):
        load_reference(work_dir)


def test_refuses_a_model_without_any_photo(work_dir: Path) -> None:
    with pytest.raises(ProcessingError, match="撮影位置が 1 枚分もありません"):
        load_reference(write_reference(work_dir, make_model({})))


def test_refuses_photos_of_more_than_one_camera(work_dir: Path) -> None:
    model = make_model({"a.png": look_from([1, 2, 3])})
    model.add_camera_with_trivial_rig(
        pycolmap.Camera(camera_id=2, model="PINHOLE", width=9, height=9, params=[9, 9, 4, 4])
    )
    with pytest.raises(ProcessingError, match="1 台のカメラで撮った.*2 台分あります"):
        load_reference(write_reference(work_dir, model))


@pytest.mark.parametrize("name", ["b 1.png", "居間.png", "b\u30001.png"])
def test_refuses_a_photo_name_that_colmap_cannot_read(work_dir: Path, name: str) -> None:
    model = make_model({"a.png": look_from([1, 2, 3]), name: look_from([4, 5, 6])})
    with pytest.raises(ProcessingError, match=f"半角の英数字と記号だけを使ってください（{name}）"):
        load_reference(write_reference(work_dir, model))


@pytest.mark.parametrize("degrees", [180, 90, -90, 50])
def test_refuses_coordinates_whose_y_axis_does_not_point_down(
    work_dir: Path, degrees: float
) -> None:
    model = make_model({f"{turn}.png": look_from([0, 0, 0], turn) for turn in range(0, 360, 30)})
    model.transform(pycolmap.Sim3d(1, tilt(degrees), [0, 0, 0]))
    with pytest.raises(ProcessingError, match="y 軸が下を向く座標にしてください"):
        load_reference(write_reference(work_dir, model))


def roll(degrees: float) -> pycolmap.Rigid3d:
    """奥行きの軸のまわりの回転。"""
    return pycolmap.Rigid3d(pycolmap.Rotation3d(np.array([0, 0, np.radians(degrees)])), [0, 0, 0])


@pytest.mark.parametrize("degrees", [90, -90])
def test_accepts_photos_that_were_saved_sideways(work_dir: Path, degrees: float) -> None:
    # 向きは少しかたよっていて、縦の軸のほかも、打ち消し合いきらない
    poses = {f"{turn}.png": look_from([0, 0, 0], turn) for turn in range(0, 300, 30)}
    sideways = {name: roll(degrees) * pose for name, pose in poses.items()}
    reference = load_reference(write_reference(work_dir, make_model(sideways)))
    assert len(reference.poses) == 10


@pytest.mark.parametrize("degrees", [90, -90, 50])
def test_refuses_sideways_photos_whose_y_axis_does_not_point_down(
    work_dir: Path, degrees: float
) -> None:
    poses = {f"{turn}.png": look_from([0, 0, 0], turn) for turn in range(0, 360, 30)}
    model = make_model({name: roll(90) * pose for name, pose in poses.items()})
    model.transform(pycolmap.Sim3d(1, tilt(degrees), [0, 0, 0]))
    with pytest.raises(ProcessingError, match="y 軸が下を向く座標にしてください"):
        load_reference(write_reference(work_dir, model))


def test_refuses_a_sideways_axis_when_the_photos_look_one_way(work_dir: Path) -> None:
    """z 軸が上を向く座標で、どの写真も同じほうを向くと、横の軸が y 軸に重なる。"""
    upright = pycolmap.Rotation3d(np.array([[0, -1, 0], [0, 0, -1], [1, 0, 0]], float))
    poses = {
        f"{degrees}.png": pycolmap.Rigid3d(tilt(degrees) * upright, [0, 0, 0])
        for degrees in (-30, 0, 30)
    }
    with pytest.raises(ProcessingError, match="y 軸が下を向く座標にしてください"):
        load_reference(write_reference(work_dir, make_model(poses)))


def test_accepts_photos_that_look_up_and_down(work_dir: Path) -> None:
    poses = {
        f"{number}.png": pycolmap.Rigid3d(tilt(degrees), [0, 0, 0])
        for number, degrees in enumerate([0, 0, 60, 60, -40, 120])
    }
    assert len(load_reference(write_reference(work_dir, make_model(poses))).poses) == 6


def replace_with_a_small_one(path: Path) -> None:
    Image.new("L", (PINHOLE.width // 2, PINHOLE.height // 2)).save(path)


@pytest.mark.parametrize(
    ("damage", "message"),
    [
        (Path.unlink, "がありません"),
        (cut, "を読めません。途中で切れていないか"),
        (lambda path: path.write_text("写真ではない", encoding="utf-8"), "を読めません"),
        (replace_with_a_small_one, "の大きさは 50×40 ですが、撮影位置は 100×80 の写真のもの"),
    ],
    ids=["missing", "cut", "not a photo", "small"],
)
@pytest.mark.parametrize("name", ["b.png", "b.jpg"])
def test_points_out_a_photo_that_cannot_be_used(
    work_dir: Path, name: str, damage: Callable[[Path], object], message: str
) -> None:
    names = ["a.png", name, "c.png"]
    write_reference(work_dir, make_model({name: look_from([0, 0, 0]) for name in names}))
    write_photos(work_dir, dict.fromkeys(names, 0))
    check_photos(load_reference(work_dir))
    damage(work_dir / "images" / name)
    with pytest.raises(ProcessingError, match=message) as error:
        check_photos(load_reference(work_dir))
    assert str(work_dir / "images" / name) in str(error.value)


def test_the_sharpest_photo_of_every_few_becomes_a_landmark(work_dir: Path) -> None:
    blurs = {"1.png": 3, "2.png": 1, "3.png": 2, "4.png": 2, "5.png": 3, "6.png": 0, "7.png": 3}
    model = make_model({name: look_from([0, 0, 0]) for name in blurs})
    write_photos(write_reference(work_dir, model), blurs)
    reference = load_reference(work_dir)
    names = list(reference.poses)
    assert choose_landmarks(reference, names, 3) == ["images/2.png", "images/6.png", "images/7.png"]
    assert choose_landmarks(reference, names[2:5], 3) == ["images/3.png"]
