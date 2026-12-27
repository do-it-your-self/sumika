"""写真を撮った姿勢を、ビューアーに置くカメラに直す。

COLMAP の姿勢は、COLMAP の座標をカメラの座標に移す向き q と移動 t で、カメラは +z を向き、
+y が下になる。three.js のカメラは -z を向き、+y が上になる。COLMAP の座標からビューアーの
座標へは、スキャンごとの colmap_to_viewer（回転・拡大・移動をまとめた 4×4 の行列）で移す。
"""

import math

from app.photos.models import Photo
from app.photos.schemas import ViewerCamera

Vector = tuple[float, float, float]
Quaternion = tuple[float, float, float, float]  # w、x、y、z の順
Matrix = list[list[float]]

# カメラの x 軸のまわりの半回転。COLMAP のカメラの y と z を逆にして、three.js の向きにする
HALF_TURN: Quaternion = (0.0, 1.0, 0.0, 0.0)


def viewer_camera_of(photo: Photo) -> ViewerCamera:
    colmap_to_viewer = photo.scan.colmap_to_viewer
    camera_to_colmap = (photo.qw, -photo.qx, -photo.qy, -photo.qz)
    center = _rotate(camera_to_colmap, (-photo.tx, -photo.ty, -photo.tz))
    direction = _multiply(camera_to_colmap, HALF_TURN)
    w, x, y, z = _multiply(_rotation_of(colmap_to_viewer), direction)
    return ViewerCamera(
        position=_transform(colmap_to_viewer, center),
        quaternion=(x, y, z, w),
        fov_y_deg=math.degrees(2 * math.atan(photo.camera.height / 2 / photo.camera.fy)),
        aspect=photo.camera.width / photo.camera.height,
    )


def floor_direction_of(camera: ViewerCamera) -> tuple[float, float]:
    """カメラの向きの、x と z の分。水平に近いほど長く、真上や真下では 0 になる。"""
    x, y, z, w = camera.quaternion
    return -2 * (x * z + w * y), 2 * (x * x + y * y) - 1


def _multiply(a: Quaternion, b: Quaternion) -> Quaternion:
    aw, ax, ay, az = a
    bw, bx, by, bz = b
    return (
        aw * bw - ax * bx - ay * by - az * bz,
        aw * bx + ax * bw + ay * bz - az * by,
        aw * by - ax * bz + ay * bw + az * bx,
        aw * bz + ax * by - ay * bx + az * bw,
    )


def _rotate(q: Quaternion, v: Vector) -> Vector:
    w, x, y, z = q
    _, rx, ry, rz = _multiply(_multiply(q, (0.0, *v)), (w, -x, -y, -z))
    return (rx, ry, rz)


def _transform(matrix: Matrix, v: Vector) -> Vector:
    x, y, z = (row[0] * v[0] + row[1] * v[1] + row[2] * v[2] + row[3] for row in matrix[:3])
    return (x, y, z)


def _rotation_of(matrix: Matrix) -> Quaternion:
    """回転と拡大の混ざった行列から、回転だけを四元数で取り出す。"""
    scale = math.hypot(matrix[0][0], matrix[1][0], matrix[2][0])
    (xx, xy, xz), (yx, yy, yz), (zx, zy, zz) = (
        [value / scale for value in row[:3]] for row in matrix[:3]
    )
    # どの行も同じ四元数の定数倍。桁落ちしないよう、いちばん長い行を使う
    candidates = [
        (1 + xx + yy + zz, zy - yz, xz - zx, yx - xy),
        (zy - yz, 1 + xx - yy - zz, xy + yx, xz + zx),
        (xz - zx, xy + yx, 1 - xx + yy - zz, yz + zy),
        (yx - xy, xz + zx, yz + zy, 1 - xx - yy + zz),
    ]
    w, x, y, z = max(candidates, key=lambda candidate: math.hypot(*candidate))
    length = math.hypot(w, x, y, z)
    return (w / length, x / length, y / length, z / length)
