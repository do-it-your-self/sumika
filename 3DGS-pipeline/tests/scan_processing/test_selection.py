from pathlib import Path

import numpy as np

from scan_processing.images.blur import measure_blur
from scan_processing.video.frames import Frame
from scan_processing.video.selection import (
    ScoredFrame,
    choose_sharpest,
    read_frame_table,
    score_frames,
    write_frame_table,
)


def scored(frame: int, blur: float) -> ScoredFrame:
    return ScoredFrame(frame, pts=frame * 100, time_s=frame / 10, blur=blur)


def test_chooses_the_sharpest_frame_of_every_section() -> None:
    frames = [scored(0, 0.5), scored(1, 0.3), scored(2, 0.4), scored(3, 0.9), scored(4, 0.8)]
    assert [frame.frame for frame in choose_sharpest(frames, every=3)] == [1, 4]


def test_a_blurry_section_still_gets_a_photo() -> None:
    assert len(choose_sharpest([scored(0, 0.1), scored(3, 0.99)], every=3)) == 2


def test_a_section_without_usable_frames_is_skipped() -> None:
    frames = [scored(0, 0.5), scored(7, 0.5)]
    assert [frame.frame for frame in choose_sharpest(frames, every=3)] == [0, 7]


def test_the_earlier_of_two_equal_frames_is_chosen() -> None:
    assert choose_sharpest([scored(1, 0.5), scored(2, 0.5)], every=3)[0].frame == 1


def test_scores_only_usable_frames_and_matches_them_by_time() -> None:
    noise = np.random.default_rng(0).integers(0, 255, (40, 60)).astype(np.uint8)
    pictures = {300: noise, 100: noise // 2 + np.arange(60, dtype=np.uint8), 200: noise}
    frames = [
        Frame(0, 100, 0.10004, usable=True),
        Frame(1, 200, 0.2, usable=False),
        Frame(2, 300, 0.3, usable=True),
        Frame(3, 400, 0.4, usable=True),  # 復号しても出てこなかったフレーム
    ]
    assert score_frames(frames, pictures.items()) == [
        ScoredFrame(0, 100, 0.1, round(measure_blur(pictures[100]), 4)),
        ScoredFrame(2, 300, 0.3, round(measure_blur(noise), 4)),
    ]


def test_the_frame_table_keeps_the_values(work_dir: Path) -> None:
    path = work_dir / "frames.csv"
    frames = [ScoredFrame(36, 36036, 0.601, 0.2287), ScoredFrame(60, 60060, 1.001, 0.23)]
    write_frame_table(path, frames)
    assert path.read_text(encoding="utf-8").splitlines()[:2] == [
        "frame,pts,time_s,blur",
        "36,36036,0.601,0.2287",
    ]
    assert read_frame_table(path) == frames
