import sys
from collections.abc import Callable
from pathlib import Path

import numpy as np
import pytest

from scan_pipeline.installed_tools import InstalledTools
from scan_processing.errors import ProcessingError
from scan_processing.programs import open_output, read_output
from scan_processing.video import decoding
from scan_processing.video.decoding import decode_all_gray, decode_chosen
from scan_processing.video.frames import list_frames
from tests.numbered_video import HEIGHT, WIDTH, read_number


def test_reads_every_frame_with_its_own_time(
    tools: InstalledTools, make_video: Callable[..., Path]
) -> None:
    video = make_video("walk.mov", 40)
    pictures = list(decode_all_gray(tools.ffmpeg, video, 128))
    frames = list_frames(tools.ffprobe, video)
    assert [pts for pts, _ in pictures] == [frame.pts for frame in frames]
    assert [read_number(picture) for _, picture in pictures] == list(range(40))
    assert {picture.shape for _, picture in pictures} == {(72, 128)}


@pytest.mark.parametrize(
    ("name", "options"), [("walk.mov", ()), ("late.mkv", ("-output_ts_offset", "5"))]
)
def test_reads_only_the_chosen_frames(
    tools: InstalledTools, make_video: Callable[..., Path], name: str, options: tuple[str, ...]
) -> None:
    # 1 回の ffmpeg で取り出せる数を超えるように選ぶ
    video = make_video(name, 230, options=options)
    chosen = list_frames(tools.ffprobe, video)[1::2]
    wanted = [(frame.pts, frame.time_s) for frame in chosen]
    pictures = list(decode_chosen(tools.ffmpeg, video, wanted, 128))
    assert [pts for pts, _ in pictures] == [frame.pts for frame in chosen]
    assert [read_number(picture) for _, picture in pictures] == [frame.number for frame in chosen]
    assert {picture.shape for _, picture in pictures} == {(72, 128, 3)}


def test_reads_a_frame_that_is_stored_after_the_next_key_frame(
    tools: InstalledTools, make_video: Callable[..., Path]
) -> None:
    # 11 のデータはキーフレームの 12 のあとにあるが、復号には、その前のまとまりも要る
    video = make_video("walk.mov", 40)
    frame = list_frames(tools.ffprobe, video)[11]
    [(_, picture)] = decode_chosen(tools.ffmpeg, video, [(frame.pts, frame.time_s)], 128)
    assert read_number(picture) == 11


def test_keeps_the_colors(tools: InstalledTools, work_dir: Path) -> None:
    video = work_dir / "red.mov"
    source = "color=c=red:s=128x72:r=30:d=0.2"
    read_output([tools.ffmpeg, "-v", "error", "-f", "lavfi", "-i", source, video])
    first = list_frames(tools.ffprobe, video)[0]
    [(_, picture)] = decode_chosen(tools.ffmpeg, video, [(first.pts, first.time_s)], 128)
    red, green, blue = picture.reshape(-1, 3).mean(axis=0)
    assert red > 240
    assert green < 15
    assert blue < 15


def test_a_small_video_is_not_enlarged(
    tools: InstalledTools, make_video: Callable[..., Path]
) -> None:
    video = make_video("walk.mov", 2)
    [(_, picture), _] = decode_all_gray(tools.ffmpeg, video, 1920)
    assert picture.shape == (HEIGHT, WIDTH)


def test_turns_the_picture_the_way_it_was_shot(
    tools: InstalledTools, make_video: Callable[..., Path], work_dir: Path
) -> None:
    turned = work_dir / "turned.mov"
    command = [tools.ffmpeg, "-v", "error", "-display_rotation", "90"]
    read_output([*command, "-i", make_video("walk.mov", 6), "-c", "copy", turned])
    pictures = [picture for _, picture in decode_all_gray(tools.ffmpeg, turned, 256)]
    assert {picture.shape for picture in pictures} == {(WIDTH, HEIGHT)}
    # 左回りに 90 度回して表示する指定なので、右回りに戻すと番号を読める
    assert [read_number(np.rot90(picture, -1)) for picture in pictures] == list(range(6))


@pytest.mark.parametrize("written", [b"P5\n4 4\n255\nabc", b"P5\n4 4\n25", b"P5\n4", b"P"])
def test_tells_why_the_program_ended_in_the_middle_of_a_picture(
    work_dir: Path, monkeypatch: pytest.MonkeyPatch, written: bytes
) -> None:
    code = f"import sys\nsys.stdout.buffer.write({written!r})\nsys.exit('メモリーが足りません')"
    command = [sys.executable, "-X", "utf8", "-c", code]
    monkeypatch.setattr(decoding, "open_output", lambda _: open_output(command))
    with pytest.raises(ProcessingError, match="メモリーが足りません"):
        list(decode_all_gray("ffmpeg", work_dir / "walk.mov", 128))


def test_fails_when_a_chosen_frame_is_not_in_the_video(
    tools: InstalledTools, make_video: Callable[..., Path]
) -> None:
    video = make_video("walk.mov", 6)
    with pytest.raises(ProcessingError, match="選んだフレームを取り出せませんでした"):
        list(decode_chosen(tools.ffmpeg, video, [(1, 0.0)], 128))
