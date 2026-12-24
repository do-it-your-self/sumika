import csv
import os
from collections.abc import Callable
from itertools import islice
from pathlib import Path

import numpy as np
import pytest
from PIL import Image, JpegImagePlugin
from scipy import ndimage

from scan_pipeline.errors import NeedsPerson, PipelineError
from scan_pipeline.installed_tools import InstalledTools
from scan_pipeline.records import read_runs
from scan_pipeline.settings import load_settings
from scan_pipeline.stages import photo_selection
from scan_pipeline.stages.photo_selection import STAGES
from scan_pipeline.workflow.runner import run_stages
from scan_processing.video.decoding import decode_all_gray
from tests.numbered_video import read_number, write_pictures
from tests.scan_pipeline.samples import write_settings

VIDEO = "house/input/walk.mov"
PLACE = "+35.0000+139.0000/"


def select_photos(
    tools: InstalledTools, work_dir: Path, text: str = "", rerun_from: str | None = None
) -> list[Path]:
    settings = load_settings(write_settings(work_dir, text), work_dir, STAGES)
    run_stages(STAGES, settings, tools, rerun_from)
    return sorted((work_dir / "house" / "frames" / "photos").iterdir())


def test_the_sharpest_frame_of_every_section_becomes_a_photo(
    tools: InstalledTools, make_video: Callable[..., Path], work_dir: Path
) -> None:
    make_video(VIDEO, 40, sharp={7, 33})
    photos = select_photos(tools, work_dir, "[stages.frames_extract]\nevery = 20")
    assert [photo.name for photo in photos] == ["000007.jpg", "000033.jpg"]
    assert [read_number(np.asarray(Image.open(photo))) for photo in photos] == [7, 33]
    with (work_dir / "house" / "frames" / "frames.csv").open(encoding="utf-8") as file:
        rows = list(csv.DictReader(file))
    assert [(row["frame"], row["time_s"]) for row in rows] == [("7", "0.233"), ("33", "1.1")]
    assert all(0 < float(row["blur"]) < 0.2 for row in rows)


def test_the_noise_of_a_dark_room_is_not_mistaken_for_sharpness(
    tools: InstalledTools, work_dir: Path
) -> None:
    rng = np.random.default_rng(1)
    still = np.kron(rng.integers(10, 55, (27, 48)), np.ones((20, 20)))
    shaken = ndimage.uniform_filter1d(still, 24, axis=1)
    pictures = [
        (picture + rng.normal(0, 7, picture.shape)).clip(0, 255).astype(np.uint8)
        for picture in (shaken, shaken, still, shaken)
    ]
    (work_dir / VIDEO).parent.mkdir(parents=True)
    write_pictures(tools.ffmpeg, work_dir / VIDEO, pictures, ("-crf", "0"))
    assert [photo.name for photo in select_photos(tools, work_dir)] == ["000002.jpg"]


def test_the_photos_have_the_size_and_quality_of_the_settings(
    tools: InstalledTools, make_video: Callable[..., Path], work_dir: Path
) -> None:
    make_video(VIDEO, 4)
    text = "[stages.frames_extract]\nlong_side = 128\nquality = 60"
    [photo] = select_photos(tools, work_dir, text)
    image = Image.open(photo)
    same_quality = work_dir / "same.jpg"
    image.save(same_quality, quality=60, subsampling=0)
    assert image.size == (128, 72)
    assert image.quantization == Image.open(same_quality).quantization
    assert JpegImagePlugin.get_sampling(image) == 0  # 色を間引かない


def test_the_place_where_the_video_was_shot_does_not_leave_the_video(
    tools: InstalledTools, make_video: Callable[..., Path], work_dir: Path
) -> None:
    options = ("-movflags", "use_metadata_tags", "-metadata", f"location={PLACE}")
    video = make_video(VIDEO, 4, options=options)
    assert PLACE.encode() in video.read_bytes()
    select_photos(tools, work_dir)
    results = [path for path in (work_dir / "house").rglob("*") if path.is_file() and path != video]
    assert {path.suffix for path in results} >= {".jpg", ".csv", ".jsonl", ".log"}
    assert not any(PLACE.encode() in path.read_bytes() for path in results)


def test_photos_of_an_earlier_choice_do_not_stay(
    tools: InstalledTools, make_video: Callable[..., Path], work_dir: Path
) -> None:
    make_video(VIDEO, 20)
    assert len(select_photos(tools, work_dir, "[stages.frames_extract]\nevery = 5")) == 4
    text = "[stages.frames_extract]\nevery = 10"
    assert len(select_photos(tools, work_dir, text, rerun_from="frames_extract")) == 2


def test_missing_photos_are_chosen_again_from_the_same_scores(
    tools: InstalledTools, make_video: Callable[..., Path], work_dir: Path
) -> None:
    make_video(VIDEO, 4)
    [photo] = select_photos(tools, work_dir)
    scores = work_dir / "house" / "frames" / "scores.csv"
    scored_at = scores.stat().st_mtime_ns
    photo.unlink()
    photo.parent.rmdir()
    assert select_photos(tools, work_dir) == [photo]
    assert scores.stat().st_mtime_ns == scored_at


@pytest.mark.skipif(os.name != "nt", reason="ほかの OS では、開いているファイルも消せる")
def test_photos_that_a_failed_rerun_removed_are_chosen_again(
    tools: InstalledTools, make_video: Callable[..., Path], work_dir: Path
) -> None:
    make_video(VIDEO, 20)
    text = "[stages.frames_extract]\nevery = 5"
    photos = select_photos(tools, work_dir, text)
    with (
        photos[2].open("rb"),
        pytest.raises(PipelineError, match=f"{photos[2].name} を消せません"),
    ):
        select_photos(tools, work_dir, text, rerun_from="frames_extract")
    assert not photos[0].exists()
    assert select_photos(tools, work_dir, text) == photos


def test_photos_of_another_video_are_not_taken_for_finished(
    tools: InstalledTools, make_video: Callable[..., Path], work_dir: Path
) -> None:
    make_video(VIDEO, 4)
    select_photos(tools, work_dir)
    settings_file = work_dir / "scan.toml"
    text = settings_file.read_text(encoding="utf-8").replace("walk.mov", "other.mov")
    settings_file.write_text(text, encoding="utf-8")
    with pytest.raises(NeedsPerson) as error:
        run_stages(STAGES, load_settings(settings_file, work_dir, STAGES), tools)
    assert "--rerun-from frames_score" in str(error.value)
    assert "inputs.video: house/input/walk.mov → house/input/other.mov" in str(error.value)


def test_tells_broken_frames_from_those_that_were_not_decoded(
    tools: InstalledTools,
    make_video: Callable[..., Path],
    work_dir: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    video = make_video(VIDEO, 40)
    data = bytearray(video.read_bytes())
    # 最後のまとまりだけを壊し、復号は 30 枚でやめさせる
    end = data.index(b"moov")
    data[end - 6000 : end - 1000] = b"\xff" * 5000
    video.write_bytes(data)
    monkeypatch.setattr(
        photo_selection, "decode_all_gray", lambda *given: islice(decode_all_gray(*given), 30)
    )
    select_photos(tools, work_dir)
    [*_, scored] = read_runs(work_dir / "house" / "frames", "frames_score")
    assert scored.message == (
        "40 フレームのうち、30 フレームが使えます"
        "（データが壊れているもの 4、復号できなかったもの 6）"
    )


def test_a_video_whose_frames_are_all_broken_is_refused(
    tools: InstalledTools, make_video: Callable[..., Path], work_dir: Path
) -> None:
    video = make_video(VIDEO, 10)
    data = bytearray(video.read_bytes())
    # 映像のデータの始まりを埋めると、1 つしかないまとまりが全部使えなくなる
    start = data.index(b"mdat") + 4
    data[start : start + 5000] = b"\xff" * 5000
    video.write_bytes(data)
    with pytest.raises(PipelineError, match="walk.mov に、使えるフレームがありません"):
        select_photos(tools, work_dir)
