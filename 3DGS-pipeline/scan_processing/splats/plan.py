"""Splat を真上から見た図。"""

from dataclasses import dataclass

import numpy as np
from PIL import Image

SIZE_PX = 1400
"""図の 1 辺。"""
HEIGHTS_M = (-0.3, 2.5)
"""図に描く粒の、地面からの高さ。屋根を描くと、壁や塀の位置が隠れる。"""
MIN_OPACITY = 0.5
MAX_SPLAT_M = 0.15
"""これより広がった粒は、ぼやけた空や遠くの景色なので描かない。"""
EDGE_PERCENTILES = (0.5, 99.5)
"""離れた所に浮いた数粒のために、図が小さくならないようにする。"""
MARGIN = 0.04
# 球面調和関数の 0 次の値。粒の色は、この係数を掛けて書いてある
SH_ZERO = 0.28209479


@dataclass(frozen=True)
class Plan:
    picture: Image.Image
    left_m: float
    """図の左の端の x。"""
    top_m: float
    """図の上の端の z。z は、図の下に向かって大きくなる。"""
    metres_per_pixel: float


def draw_plan(splats: np.ndarray, ground_m: float) -> Plan:
    """splats は、ブラウザーの座標の粒。ground_m は、一番低い地面の高さ（y）。

    写真は真上から撮っていないので、ふつうに描くと、ぼやけて何も分からない。粒の中心を、点で描く。
    """
    bottom, top = (ground_m + height for height in HEIGHTS_M)
    spread = np.exp(np.max([splats[f"scale_{axis}"] for axis in range(3)], axis=0))
    is_opaque = splats["opacity"] > np.log(MIN_OPACITY / (1 - MIN_OPACITY))
    in_height = (splats["y"] > bottom) & (splats["y"] < top)
    shown = splats[is_opaque & (spread < MAX_SPLAT_M) & in_height]
    # 上にある粒を、あとから描く
    shown = shown[np.argsort(shown["y"])]
    places = np.stack([shown["x"], shown["z"]], axis=1).astype(float)

    low, high = np.percentile(places, EDGE_PERCENTILES, axis=0)
    width_m = float((high - low).max()) * (1 + 2 * MARGIN)
    left_m, top_m = ((low + high) / 2 - width_m / 2).tolist()
    metres_per_pixel = width_m / SIZE_PX
    columns, rows = np.floor((places - (left_m, top_m)) / metres_per_pixel).astype(int).T
    inside = (columns >= 0) & (columns < SIZE_PX) & (rows >= 0) & (rows < SIZE_PX)
    colors = 0.5 + SH_ZERO * np.stack([shown[f"f_dc_{color}"] for color in range(3)], axis=1)
    pixels = np.full((SIZE_PX, SIZE_PX, 3), 255, np.uint8)
    pixels[rows[inside], columns[inside]] = (colors[inside].clip(0, 1) * 255).round()
    return Plan(Image.fromarray(pixels), left_m, top_m, metres_per_pixel)
