"""道筋から外れた場所に置かれた写真を探す。"""

from collections.abc import Mapping
from dataclasses import dataclass

import numpy as np

# 前後この秒数の写真の真ん中の位置から、これより離れているものを、外れた写真とする
SPAN_S = 20.0
AWAY_M = 2.0
MIN_NEIGHBORS = 5


@dataclass(frozen=True)
class Stray:
    """外れた場所に置かれた、ひと続きの写真。"""

    photos: tuple[str, ...]
    """撮った順に並ぶ。"""
    away_m: float
    """前後の写真の真ん中の位置からの距離の、中央値。"""
    before: str
    """1 つ前の写真。"""
    after: str


def find_strays(
    centers: Mapping[str, np.ndarray], times: Mapping[str, float], gap_s: float
) -> list[Stray]:
    """centers は、写真の名前ごとの撮影位置（m）。times は、撮った時刻（秒）。

    外れた写真どうしの間が gap_s より空いたら、別のひと続きとする。
    """
    names = sorted(centers, key=times.get)
    taken = np.array([times[name] for name in names])
    places = np.array([centers[name] for name in names])
    away = np.zeros(len(names))
    for index, time_s in enumerate(taken):
        # 動画の端では、前と後ろを同じ長さにそろえる。片側だけだと、歩いた分だけ離れて見える
        span = min(SPAN_S, time_s - taken[0], taken[-1] - time_s)
        near = np.abs(taken - time_s) <= span
        near[index] = False
        if near.sum() >= MIN_NEIGHBORS:
            away[index] = np.linalg.norm(places[index] - np.median(places[near], axis=0))
    runs = []
    for index in np.flatnonzero(away > AWAY_M).tolist():
        if runs and index == runs[-1].stop and taken[index] - taken[index - 1] <= gap_s:
            runs[-1] = range(runs[-1].start, index + 1)
        else:
            runs.append(range(index, index + 1))
    return [
        Stray(
            photos=tuple(names[run.start : run.stop]),
            away_m=float(np.median(away[run.start : run.stop])),
            # 一番端の写真は、前か後ろに見比べる写真が無いので、外れた写真にならない
            before=names[run.start - 1],
            after=names[run.stop],
        )
        for run in runs
    ]
