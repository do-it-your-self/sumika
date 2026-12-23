"""どのフレームかを画像から読み取れる、小さな動画を作る。"""

import subprocess
from collections.abc import Collection, Sequence
from pathlib import Path

import numpy as np

WIDTH, HEIGHT = 256, 144
BITS = 8
BAND = WIDTH // BITS
NUMBER_HEIGHT = 48
RATE = 30


def write_video(
    ffmpeg: str,
    path: Path,
    frames: int,
    *,
    sharp: Collection[int] = (),
    options: Sequence[str] = (),
) -> None:
    """上に番号の帯、下に模様を描く。sharp の番号だけ、模様をくっきりさせる。

    スマートフォンの動画と同じように、前後のフレームを使って縮め、前のまとまりを使う
    フレームがキーフレームのあとに並ぶ形にする。
    """
    pictures = b"".join(_draw(number, number in sharp).tobytes() for number in range(frames))
    command = [ffmpeg, "-v", "error", "-f", "rawvideo", "-pix_fmt", "gray"]
    command += ["-s", f"{WIDTH}x{HEIGHT}", "-r", str(RATE), "-i", "-"]
    command += ["-c:v", "libx265", "-pix_fmt", "yuv420p", "-tag:v", "hvc1", "-crf", "18"]
    command += ["-x265-params", "log-level=error:keyint=12:min-keyint=12:bframes=3:open-gop=1"]
    command += [*options, str(path)]
    subprocess.run(command, input=pictures, check=True)


def _draw(number: int, sharp: bool) -> np.ndarray:
    picture = np.zeros((HEIGHT, WIDTH), np.uint8)
    for bit in range(BITS):
        if number >> bit & 1:
            picture[:NUMBER_HEIGHT, bit * BAND : (bit + 1) * BAND] = 255
    noise = np.random.default_rng(number).integers(60, 200, (HEIGHT, WIDTH))
    if not sharp:
        noise = np.repeat(noise[:, ::16], 16, axis=1)
    picture[NUMBER_HEIGHT:] = noise[NUMBER_HEIGHT:]
    return picture


def read_number(picture: np.ndarray) -> int:
    """縮めた画像からも、描いた番号を読み取る。"""
    height, width = picture.shape[:2]
    row = picture[int(height * NUMBER_HEIGHT / HEIGHT / 2)]
    number = 0
    for bit in range(BITS):
        brightness = np.mean(row[int(width * (bit + 0.5) / BITS)])
        number += int(brightness > 128) << bit
    return number
