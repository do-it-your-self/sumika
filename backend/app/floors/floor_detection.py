"""家の 3DGS から、階ごとの床の高さを判定する。

床のラベルが付いた粒が、どの高さに集まっているかを見る。地面や階段は別のラベルなので、混ざらない。
"""

import json
import math
from collections import Counter
from collections.abc import Iterator, Sequence
from io import BytesIO
from itertools import compress
from statistics import median_low
from zipfile import ZipFile

from PIL import Image

# 同じ床の粒とみなす、高さの幅（メートル）
FLOOR_THICKNESS = 0.2
# 床と床がこれ（メートル）より近ければ、1 つの階の中の段とみなす
STOREY_HEIGHT = 1.5
# 床の粒のうち、集まっている粒がこの割合より少ない高さは、階とみなさない
FLOOR_SHARE = 0.1


def detect_floors(splat: bytes, labels: bytes, floor_label: int) -> list[float]:
    """低い順に返す。labels は、粒ごとに 1 バイトのラベルの番号。"""
    return find_floor_levels(list(_read_heights(splat, labels, floor_label)))


def find_floor_levels(heights: Sequence[float]) -> list[float]:
    """床の粒の高さから、粒が多く集まっている高さを選び、低い順に返す。"""
    bands = Counter(math.floor(height / FLOOR_THICKNESS) for height in heights)
    floors: list[float] = []
    for band, _ in bands.most_common():
        middle = (band + 0.5) * FLOOR_THICKNESS
        near = [height for height in heights if abs(height - middle) <= FLOOR_THICKNESS]
        if len(near) < len(heights) * FLOOR_SHARE:
            continue
        level = round(median_low(near), 2)
        if all(abs(level - floor) >= STOREY_HEIGHT for floor in floors):
            floors.append(level)
    return sorted(floors)


def _read_heights(splat: bytes, labels: bytes, floor_label: int) -> Iterator[float]:
    """床の粒の y。SOG は、座標の対数を 16 ビットにし、下位と上位を 2 枚の画像に分けて持つ。"""
    with ZipFile(BytesIO(splat)) as sog:
        means = json.loads(sog.read("meta.json"))["means"]
        low, high = (_read_green(sog.read(name)) for name in means["files"])
    smallest, largest = means["mins"][1], means["maxs"][1]
    is_floor = (label == floor_label for label in labels)
    counts = Counter(compress(zip(low, high, strict=True), is_floor))
    for (low_byte, high_byte), count in counts.items():
        share = (high_byte << 8 | low_byte) / 65535
        logarithm = smallest + (largest - smallest) * share
        height = math.copysign(math.expm1(abs(logarithm)), logarithm)
        for _ in range(count):
            yield height


def _read_green(image: bytes) -> bytes:
    """赤、緑、青に、x、y、z が入っている。"""
    with Image.open(BytesIO(image)) as opened:
        return opened.convert("RGB").getchannel("G").tobytes()
