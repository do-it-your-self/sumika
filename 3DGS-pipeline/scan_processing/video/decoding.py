"""動画を復号して、画像を取り出す。

画像は、撮影したときの向きに合わせて回転し、長い辺を long_side に縮めて返す。
"""

import tempfile
from collections.abc import Iterator, Sequence
from itertools import batched
from pathlib import Path
from typing import IO

import numpy as np

from scan_processing.errors import ProcessingError
from scan_processing.programs import open_output

CHANNELS = {b"P5": 1, b"P6": 3}
# ffmpeg の式に書ける項の数には、100 くらいの上限がある
PICTURES_PER_RUN = 90
# 目当てのフレームより前のキーフレームから復号を始めるための余裕
SEEK_MARGIN_S = 1.0


def decode_all_gray(ffmpeg: str, video: Path, long_side: int) -> Iterator[tuple[int, np.ndarray]]:
    """全フレームの pts と白黒の画像を、表示の順に返す。"""
    filters = f"scale={_fit(long_side)}:flags=area,format=gray"
    yield from _decode(ffmpeg, video, [], ["-vf", filters, "-c:v", "pgm"])


def decode_chosen(
    ffmpeg: str, video: Path, chosen: Sequence[tuple[int, float]], long_side: int
) -> Iterator[tuple[int, np.ndarray]]:
    """選んだフレームの pts とカラーの画像を返す。chosen は、表示の順の（pts、秒の時刻）。"""
    for group in batched(chosen, PICTURES_PER_RUN):
        wanted = [pts for pts, _ in group]
        select = "+".join(f"eq(pts,{pts})" for pts in wanted)
        filters = f"select='{select}',scale={_fit(long_side)}:flags=lanczos,format=rgb24"
        start_s = group[0][1] - SEEK_MARGIN_S
        seek = ["-seek_timestamp", "1", "-noaccurate_seek", "-ss", str(start_s)]
        # 枚数を渡すと、そろったところで復号をやめる
        output = ["-vf", filters, "-frames:v", str(len(wanted)), "-c:v", "ppm"]
        found = []
        for pts, picture in _decode(ffmpeg, video, seek, output):
            found.append(pts)
            yield pts, picture
        if found != wanted:
            raise ProcessingError(f"{video.name} から、選んだフレームを取り出せませんでした")


def _fit(long_side: int) -> str:
    # もとの動画が小さければ、引き伸ばさずにそのままの大きさで使う
    box = f"'min({long_side},iw)':'min({long_side},ih)'"
    return f"{box}:force_original_aspect_ratio=decrease"


def _decode(
    ffmpeg: str, video: Path, input_options: list[str], output_options: list[str]
) -> Iterator[tuple[int, np.ndarray]]:
    with tempfile.TemporaryDirectory() as directory:
        pts_file = Path(directory) / "pts.txt"
        pts_file.touch()
        command = [ffmpeg, "-hide_banner", "-nostats", "-loglevel", "warning"]
        # 壊れたフレームが多くても、残りを最後まで取り出す
        command += ["-max_error_rate", "1"]
        # copyts が無いと時刻をずらすので、フレームを pts で指せない
        command += ["-hwaccel", "auto", "-copyts", *input_options, "-i", video]
        command += ["-map", "0:v:0", "-fps_mode", "passthrough", *output_options]
        # 画像を 1 枚出すより先に、その pts を 1 行書く
        command += ["-stats_enc_pre:v", pts_file, "-stats_enc_pre_fmt", "{ptsi}"]
        command += ["-f", "image2pipe", "-"]
        with open_output(command) as stream, pts_file.open(encoding="ascii") as pts_lines:
            for picture in _read_pictures(stream):
                yield int(pts_lines.readline()), picture


def _read_pictures(stream: IO[bytes]) -> Iterator[np.ndarray]:
    """続けて並んでいる PGM（白黒）か PPM（カラー）の画像を、1 枚ずつ返す。"""
    while True:
        # 種類、幅と高さ、明るさの最大値（いつも 255）の順に、1 行ずつ並ぶ
        kind, sides, maximum = (stream.readline() for _ in range(3))
        if not maximum:
            return  # 終わったか、ソフトが途中で終わった。失敗していれば、open_output が理由を出す
        width, height = map(int, sides.split())
        size = width * height * CHANNELS[kind.strip()]
        data = stream.read(size)
        if len(data) < size:
            return
        yield np.frombuffer(data, np.uint8).reshape(height, width, -1).squeeze()
