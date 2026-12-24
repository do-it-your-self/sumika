"""区間を正しい場所に動かしたあとの撮影位置を、計算し直す。"""

import logging
from collections.abc import Mapping
from pathlib import Path

import pycolmap

from scan_processing.cameras.colmap import leave_out, register_photos, run_colmap
from scan_processing.cameras.reconstruction import find_misplaced

logger = logging.getLogger(__name__)


def move_photos(model: pycolmap.Reconstruction, moves: Mapping[str, pycolmap.Sim3d]) -> None:
    """写真の名前ごとの動かし方で、撮影位置を動かす。点は動かさない。"""
    for name, transform in moves.items():
        image = model.find_image_with_name(name)
        moved = transform.transform_camera_world(image.cam_from_world())
        model.frame(image.frame_id).set_cam_from_world(image.camera_id, moved)


def solve_again(
    colmap: str,
    database: Path,
    photos: Path,
    model: pycolmap.Reconstruction,
    times: Mapping[str, float],
    output: Path,
    *,
    min_points: int,
    max_jump: float,
) -> pycolmap.Reconstruction:
    """model の撮影位置から点を作り直し、位置を細かく合わせ直して、output に書く。

    model には動画の写真だけを入れる。times は、写真の名前ごとの撮った時刻（秒）。
    合わせ直しても当てにならない写真は外し、最後に、database にある目印を足す。
    """
    output.mkdir()
    model.delete_all_points2D_and_points3D()
    model.write(output)
    # 1 GB を超えることがあるので、途中の結果は同じ場所に上書きする
    in_place = {"input_path": output, "output_path": output}
    run_colmap(
        colmap,
        "point_triangulator",
        {"database_path": database, "image_path": photos, **in_place},
    )
    run_colmap(colmap, "bundle_adjuster", in_place)
    solved = pycolmap.Reconstruction(output)
    misplaced = find_misplaced(solved, times, min_points=min_points, max_jump=max_jump)
    logger.info("%d 枚を合わせ直し、%d 枚を外しました", solved.num_reg_images(), len(misplaced))
    leave_out(solved, misplaced)
    solved.write(output)
    trusted = {solved.image(image_id).name for image_id in solved.reg_image_ids()}

    placed = register_photos(colmap, database, output, output)
    # 目印と一緒に、外した動画の写真も足される。位置を合わせ直していないので使わない
    returned = [
        image.image_id
        for image in map(placed.image, placed.reg_image_ids())
        if image.name in times and image.name not in trusted
    ]
    leave_out(placed, returned)
    return placed
