"""フレームに点数を付け、くっきりしたフレームを選ぶ。"""

import csv
from collections.abc import Iterable, Sequence
from dataclasses import astuple, dataclass, fields
from pathlib import Path

import numpy as np

from scan_processing.images.blur import measure_blur
from scan_processing.parallel import map_in_threads
from scan_processing.video.frames import Frame


@dataclass(frozen=True)
class ScoredFrame:
    frame: int
    pts: int
    time_s: float
    blur: float

    @property
    def photo_name(self) -> str:
        """このフレームを取り出した写真の、ファイルの名前。"""
        return f"{self.frame:06}.jpg"


def score_frames(
    frames: Sequence[Frame], pictures: Iterable[tuple[int, np.ndarray]]
) -> list[ScoredFrame]:
    """使えるフレームのすべてに、ぼやけの点数を付ける。pictures は、復号した pts と画像。"""
    blur_at = dict(map_in_threads(_measure, pictures))
    return [
        ScoredFrame(frame.number, frame.pts, round(frame.time_s, 3), round(blur_at[frame.pts], 4))
        for frame in frames
        if frame.usable and frame.pts in blur_at
    ]


def _measure(picture: tuple[int, np.ndarray]) -> tuple[int, float]:
    pts, gray = picture
    return pts, measure_blur(gray)


def choose_sharpest(scored: Sequence[ScoredFrame], every: int) -> list[ScoredFrame]:
    """every フレームごとに、一番くっきりした 1 枚を選ぶ。

    点数の基準で切ると、暗い部屋や速く歩いた所の写真が 1 枚も残らず、道筋が途切れる。
    """
    sharpest: dict[int, ScoredFrame] = {}
    for candidate in scored:
        section = candidate.frame // every
        if section not in sharpest or candidate.blur < sharpest[section].blur:
            sharpest[section] = candidate
    return list(sharpest.values())


def write_frame_table(path: Path, frames: Sequence[ScoredFrame]) -> None:
    with path.open("w", encoding="utf-8", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(field.name for field in fields(ScoredFrame))
        writer.writerows(astuple(frame) for frame in frames)


def read_frame_table(path: Path) -> list[ScoredFrame]:
    with path.open(encoding="utf-8", newline="") as file:
        rows = csv.reader(file)
        next(rows)
        return [
            ScoredFrame(int(frame), int(pts), float(time_s), float(blur))
            for frame, pts, time_s, blur in rows
        ]
