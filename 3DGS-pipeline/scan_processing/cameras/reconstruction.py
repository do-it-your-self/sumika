"""写真どうしの対応から、写真を撮った位置と向きを求める。

求まる位置は写真どうしの関係だけで決まるので、大きさと向きは決まっていない。
"""

import logging
import shutil
from collections.abc import Mapping
from pathlib import Path

import numpy as np
import pycolmap

from scan_processing.cameras.colmap import leave_out, run_colmap
from scan_processing.errors import ProcessingError

logger = logging.getLogger(__name__)
# 前後の何秒までの写真と、位置を見比べるか
NEIGHBOR_SPAN_S = 3.0


def solve_positions(
    colmap: str,
    database: Path,
    photos: Path,
    times: Mapping[str, float],
    output: Path,
    *,
    min_points: int,
    max_jump: float,
) -> pycolmap.Reconstruction:
    """撮影位置のモデルを output に書く。times は、写真の名前ごとの撮った時刻（秒）。

    全部の位置をまとめて求めてから、当てにならない写真を外し、外した写真と、まだ位置の決まって
    いない写真を 1 枚ずつ足し直す。始めから 1 枚ずつ足すと、長い道筋では、ずれがたまっていく。

    まとめて求めた結果は、済むまで output に残しておく。足し直す途中で止まっても、そこから続く。
    """
    source = {"database_path": database, "image_path": photos}
    unfinished, finished = output / "unfinished", output / "finished"
    trusted, solved = unfinished / "trusted", unfinished / "solved"
    if not solved.exists() and not finished.exists():
        if unfinished.exists():
            shutil.rmtree(unfinished)
        trusted.mkdir(parents=True)
        model = _solve_together(colmap, source, unfinished / "together")
        misplaced = find_misplaced(model, times, min_points=min_points, max_jump=max_jump)
        logger.info(
            "%d 枚の位置をまとめて求め、%d 枚を外しました", model.num_reg_images(), len(misplaced)
        )
        leave_out(model, misplaced)
        model.write(trusted)
        solved.touch()
    if not finished.exists():
        run_colmap(colmap, "mapper", {**source, "input_path": trusted, "output_path": output})
        # 消している途中で止まっても、足し直しまで済んだことが分かるようにする
        unfinished.rename(finished)
    shutil.rmtree(finished)
    return pycolmap.Reconstruction(output)


def _solve_together(
    colmap: str, source: Mapping[str, object], output: Path
) -> pycolmap.Reconstruction:
    output.mkdir()
    run_colmap(colmap, "global_mapper", {**source, "output_path": output})
    # つながらない写真があると、モデルが分かれる。1 つずつ読み、一番大きいものだけを残す
    model = max(
        (pycolmap.Reconstruction(path) for path in output.iterdir() if path.is_dir()),
        key=lambda model: model.num_reg_images(),
        default=None,
    )
    if model is None:
        raise ProcessingError("写真どうしの対応が足りず、撮影位置を求められませんでした")
    return model


def find_misplaced(
    model: pycolmap.Reconstruction,
    times: Mapping[str, float],
    *,
    min_points: int,
    max_jump: float,
) -> list[int]:
    """位置が当てにならない写真の番号を返す。

    まとめて求めると、手がかりがほとんど無い写真にも位置が付き、ときどき遠くに飛ぶ。
    見えている 3D の点が min_points 個に満たないか、前後に撮った写真の真ん中の位置からの距離が、
    ふつうの写真の max_jump 倍を超えるものを選ぶ。外した写真は足し直すので、迷うものも選ぶ。
    """
    images = [model.image(image_id) for image_id in model.reg_image_ids()]
    taken = np.array([times[image.name] for image in images])
    centers = np.array([image.projection_center() for image in images])
    points = np.array([image.num_points3D for image in images])

    jumps = np.full(len(images), np.nan)
    for index in range(len(images)):
        near = np.abs(taken - taken[index]) <= NEIGHBOR_SPAN_S
        near[index] = False
        # 1 枚だけでは、どちらの写真が飛んでいるのか分からない
        if near.sum() >= 2:
            jumps[index] = np.linalg.norm(centers[index] - np.median(centers[near], axis=0))
    misplaced = (points < min_points) | (jumps > max_jump * np.nanmedian(jumps))
    return [images[index].image_id for index in np.flatnonzero(misplaced)]
