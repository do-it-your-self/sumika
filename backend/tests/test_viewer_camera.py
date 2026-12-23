"""COLMAP と three.js の、それぞれの写し方で同じ点を写し、同じ画素になることを確かめる。"""

import math

import pytest

from app.photos.models import Camera, Photo
from app.photos.viewer_camera import viewer_camera_of
from app.scans.models import Scan

Vector = list[float]
Matrix = list[list[float]]

CAMERA = Camera(width=400, height=200, fx=150.0, fy=150.0, cx=200.0, cy=100.0)

# w、x、y、z の順。どの成分が一番大きいときも試す
ROTATIONS = [
    (1.0, 0.0, 0.0, 0.0),
    (0.0, 1.0, 0.0, 0.0),
    (0.0, 0.0, 1.0, 0.0),
    (0.0, 0.0, 0.0, 1.0),
    (0.1, 0.7, 0.5, 0.5),
]


def rotation_matrix(w: float, x: float, y: float, z: float) -> Matrix:
    return [
        [1 - 2 * (y * y + z * z), 2 * (x * y - w * z), 2 * (x * z + w * y)],
        [2 * (x * y + w * z), 1 - 2 * (x * x + z * z), 2 * (y * z - w * x)],
        [2 * (x * z - w * y), 2 * (y * z + w * x), 1 - 2 * (x * x + y * y)],
    ]


def multiply(matrix: Matrix, vector: Vector) -> Vector:
    return [sum(a * b for a, b in zip(row, vector, strict=True)) for row in matrix]


def inverse_rotate(matrix: Matrix, vector: Vector) -> Vector:
    return multiply([list(column) for column in zip(*matrix, strict=True)], vector)


def subtract(a: Vector, b: Vector) -> Vector:
    return [p - q for p, q in zip(a, b, strict=True)]


@pytest.mark.parametrize("pose", ROTATIONS)
@pytest.mark.parametrize("colmap_to_viewer_rotation", ROTATIONS)
def test_viewer_camera_sees_a_point_at_the_same_pixel_as_the_photo(
    pose: tuple[float, float, float, float],
    colmap_to_viewer_rotation: tuple[float, float, float, float],
):
    # カメラの前の点と、COLMAP が写す画素
    from_camera = [0.3, -0.2, 2.0]
    colmap_pixel = (
        CAMERA.fx * from_camera[0] / from_camera[2] + CAMERA.cx,
        CAMERA.fy * from_camera[1] / from_camera[2] + CAMERA.cy,
    )

    # 同じ点の、COLMAP の座標とビューアーの座標
    translation = [0.5, -1.0, 2.0]
    in_colmap = inverse_rotate(rotation_matrix(*pose), subtract(from_camera, translation))
    colmap_to_viewer = [
        [*(2 * value for value in row), offset]
        for row, offset in zip(
            rotation_matrix(*colmap_to_viewer_rotation), [1.0, 2.0, 3.0], strict=True
        )
    ]
    in_viewer = multiply(colmap_to_viewer, [*in_colmap, 1.0])

    qw, qx, qy, qz = pose
    tx, ty, tz = translation
    camera = viewer_camera_of(
        Photo(
            qw=qw,
            qx=qx,
            qy=qy,
            qz=qz,
            tx=tx,
            ty=ty,
            tz=tz,
            camera=CAMERA,
            scan=Scan(colmap_to_viewer=[*colmap_to_viewer, [0, 0, 0, 1]]),
        )
    )

    # three.js のカメラは -z を向き、縦の画角と縦横の比で写す
    x, y, z, w = camera.quaternion
    seen = inverse_rotate(rotation_matrix(w, x, y, z), subtract(in_viewer, list(camera.position)))
    half_height = -seen[2] * math.tan(math.radians(camera.fov_y_deg) / 2)
    viewer_pixel = (
        (1 + seen[0] / (half_height * camera.aspect)) / 2 * CAMERA.width,
        (1 - seen[1] / half_height) / 2 * CAMERA.height,
    )
    assert viewer_pixel == pytest.approx(colmap_pixel)
    assert seen[2] < 0
