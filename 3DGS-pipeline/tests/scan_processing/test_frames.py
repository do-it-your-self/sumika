import re
import struct
from collections.abc import Callable, Sequence
from pathlib import Path

import numpy as np
import pytest

from scan_pipeline.installed_tools import InstalledTools
from scan_processing.errors import ProcessingError
from scan_processing.programs import read_output
from scan_processing.video import frames
from scan_processing.video.decoding import decode_all_gray
from scan_processing.video.frames import Packet, find_filled_ranges, find_usable, list_frames
from tests.numbered_video import RATE, read_number

# 復号の順に並べた pts。まとまりは 2 つで、2 つ目の先頭の K12 のあとに、K12 より先に
# 表示する 10 と 11 が続く
ORDER = [0, 4, 2, 8, 6, 12, 10, 11, 16, 14]
KEYS = {0, 12}


def make_packets() -> list[Packet]:
    """どのパケットも 100 バイトで、すきま無く並ぶ。"""
    return [
        Packet(pts, pts / 30, start=index * 100, size=100, is_key=pts in KEYS, is_shown=True)
        for index, pts in enumerate(ORDER)
    ]


@pytest.mark.parametrize(
    ("filled", "unusable"),
    [
        ([], set()),
        # 4 が壊れると、次のキーフレームまで崩れ、その前のまとまりを使う 10 と 11 も崩れる
        ([range(100, 200)], {4, 2, 8, 6, 10, 11}),
        # 前のまとまりの最後だけでも同じ
        ([range(400, 500)], {6, 10, 11}),
        # キーフレームが壊れると、そのまとまりは全部使えない
        ([range(500, 600)], {12, 10, 11, 16, 14}),
        ([range(800, 900)], {16, 14}),
        # 1 バイトでも重なれば壊れている。となりのパケットには広げない
        ([range(299, 300)], {2, 8, 6, 10, 11}),
        ([range(300, 301)], {8, 6, 10, 11}),
        # パケットの途中だけ、パケットより長い範囲、2 か所
        ([range(120, 130)], {4, 2, 8, 6, 10, 11}),
        ([range(50, 5000)], set(ORDER)),
        ([range(400, 410), range(900, 910)], {6, 10, 11, 14}),
    ],
)
def test_frames_that_need_broken_data_are_not_usable(
    filled: list[range], unusable: set[int]
) -> None:
    assert find_usable(make_packets(), filled) == set(ORDER) - unusable


def test_frames_shown_before_the_first_key_frame_are_not_usable() -> None:
    first = Packet(5, 0.1, start=0, size=100, is_key=True, is_shown=True)
    leading = Packet(3, 0.05, start=100, size=100, is_key=False, is_shown=True)
    assert find_usable([first, leading], []) == {5}


def test_finds_long_runs_of_filled_bytes(work_dir: Path) -> None:
    path = work_dir / "video"
    path.write_bytes(
        b"\x00" * 10 + b"\xff" * 9000 + b"\x00" + b"\xff" * 4095 + b"\x00" + b"\xff" * 4096
    )
    assert find_filled_ranges(path) == [range(10, 9010), range(13107, 17203)]


def test_lists_the_frames_in_the_order_they_are_shown(
    tools: InstalledTools, make_video: Callable[..., Path]
) -> None:
    frames = list_frames(tools.ffprobe, make_video("walk.mov", 40))
    assert [frame.number for frame in frames] == list(range(40))
    assert [frame.time_s for frame in frames] == pytest.approx(
        [number / RATE for number in range(40)], abs=1e-5
    )
    assert all(frame.usable for frame in frames)


@pytest.mark.parametrize(
    ("start", "undecodable"),
    [
        # 始めの 5 フレームは、データを残したまま表示しない
        (5, 0),
        # フレーム 12 のデータから始まり、それより前に表示する 9〜11 は復号できない
        (9, 3),
    ],
)
def test_only_frames_that_a_trimmed_video_can_show_are_usable(
    tools: InstalledTools,
    make_video: Callable[..., Path],
    work_dir: Path,
    start: int,
    undecodable: int,
) -> None:
    trimmed = work_dir / "trimmed.mov"
    command = [tools.ffmpeg, "-v", "error", "-ss", str(start / RATE)]
    read_output([*command, "-i", make_video("walk.mov", 40), "-c", "copy", trimmed])
    frames = list_frames(tools.ffprobe, trimmed)
    pictures = list(decode_all_gray(tools.ffmpeg, trimmed, 256))
    assert len(frames) == 40 - start
    assert [frame.pts for frame in frames if frame.usable] == [pts for pts, _ in pictures]
    shown = [read_number(picture) for _, picture in pictures]
    assert shown == list(range(start + undecodable, 40))


def test_usable_frames_of_a_broken_video_look_like_the_original(
    tools: InstalledTools, make_video: Callable[..., Path], work_dir: Path
) -> None:
    video = make_video("walk.mov", 60)
    data = bytearray(video.read_bytes())
    middle = len(data) // 2
    data[middle : middle + 5000] = b"\xff" * 5000
    broken = work_dir / "broken.mov"
    broken.write_bytes(data)

    frames = list_frames(tools.ffprobe, broken)
    original = dict(decode_all_gray(tools.ffmpeg, video, 256))
    decoded = dict(decode_all_gray(tools.ffmpeg, broken, 256))
    usable = [frame.pts for frame in frames if frame.usable]
    unusable = [frame.pts for frame in frames if not frame.usable]

    assert all(np.array_equal(decoded[pts], original[pts]) for pts in usable)
    # 使えないとしたものは、実際に崩れているか、出てこない。無事なものまで外していない
    assert any(not np.array_equal(decoded.get(pts), original[pts]) for pts in unusable)
    assert len(usable) >= 30


@pytest.mark.parametrize("transfer", ["arib-std-b67", "smpte2084"])
def test_an_hdr_video_is_refused(
    tools: InstalledTools, make_video: Callable[..., Path], transfer: str
) -> None:
    video = make_video("walk.mov", 3, options=("-vf", f"setparams=color_trc={transfer}"))
    with pytest.raises(ProcessingError, match="walk.mov は HDR の動画なので"):
        list_frames(tools.ffprobe, video)


def test_a_video_marked_as_not_hdr_is_accepted(
    tools: InstalledTools, make_video: Callable[..., Path]
) -> None:
    video = make_video("walk.mov", 3, options=("-vf", "setparams=color_trc=bt709"))
    assert len(list_frames(tools.ffprobe, video)) == 3


def test_a_video_that_was_cut_off_is_refused(
    tools: InstalledTools, make_video: Callable[..., Path], work_dir: Path
) -> None:
    video = make_video("walk.mp4", 120, options=("-movflags", "+faststart"))
    data = video.read_bytes()
    cut = work_dir / "cut.mp4"
    cut.write_bytes(data[: len(data) // 2])
    with pytest.raises(ProcessingError, match="cut.mp4 は 4 秒の動画ですが、[12] 秒分しか"):
        list_frames(tools.ffprobe, cut)


def test_a_video_that_does_not_start_at_zero_is_measured_from_its_start(
    tools: InstalledTools, make_video: Callable[..., Path], work_dir: Path
) -> None:
    options = ("-movflags", "+faststart", "-output_ts_offset", "7")
    video = make_video("late.mp4", 120, options=options)
    assert list_frames(tools.ffprobe, video)[0].time_s >= 7
    data = video.read_bytes()
    cut = work_dir / "cut.mp4"
    cut.write_bytes(data[: len(data) // 2])
    with pytest.raises(ProcessingError, match="cut.mp4 は [0-9]+ 秒の動画ですが、[12] 秒分しか"):
        list_frames(tools.ffprobe, cut)


def test_a_video_whose_frames_are_shown_for_seconds_is_accepted(
    tools: InstalledTools, make_video: Callable[..., Path]
) -> None:
    video = make_video("slow.mp4", 10, options=("-vf", "setpts=60*PTS", "-r", "0.5"))
    assert [round(frame.time_s) for frame in list_frames(tools.ffprobe, video)] == [
        *range(0, 20, 2)
    ]


def test_a_video_that_does_not_say_how_long_a_frame_is_shown_is_accepted(
    tools: InstalledTools, make_video: Callable[..., Path], monkeypatch: pytest.MonkeyPatch
) -> None:
    """ffprobe は、分からない値を書かない。"""

    def leave_out_durations(command: Sequence[str | Path]) -> str:
        return re.sub('"duration_time": "[0-9.]+", ', "", read_output(command))

    monkeypatch.setattr(frames, "read_output", leave_out_durations)
    assert len(list_frames(tools.ffprobe, make_video("walk.mov", 3))) == 3


def test_a_video_whose_end_was_hidden_by_an_editor_is_accepted(
    tools: InstalledTools, make_video: Callable[..., Path]
) -> None:
    video = make_video("walk.mp4", 120)
    data = bytearray(video.read_bytes())
    # 見せる長さだけを縮め、映像のデータは残す
    length_at = data.index(b"elst") + 12
    [length] = struct.unpack_from(">I", data, length_at)
    struct.pack_into(">I", data, length_at, length // 2)
    video.write_bytes(data)
    assert len(list_frames(tools.ffprobe, video)) == 60


def test_a_video_without_the_times_of_its_frames_is_refused(
    tools: InstalledTools, make_video: Callable[..., Path]
) -> None:
    with pytest.raises(ProcessingError, match="walk.hevc には、フレームを表示する時刻が入って"):
        list_frames(tools.ffprobe, make_video("walk.hevc", 3))


def test_a_file_without_a_picture_is_refused(tools: InstalledTools, work_dir: Path) -> None:
    sound = work_dir / "sound.mov"
    source = "anullsrc=duration=0.2"
    read_output([tools.ffmpeg, "-v", "error", "-f", "lavfi", "-i", source, sound])
    with pytest.raises(ProcessingError, match="sound.mov に映像が入っていません"):
        list_frames(tools.ffprobe, sound)
