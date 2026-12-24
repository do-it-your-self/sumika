"""テストで使う、小さな Splat のファイル。"""

from pathlib import Path

import numpy as np

# 学習のソフトが書く順
NAMES = (
    *(f"f_dc_{number}" for number in range(3)),
    *(f"f_rest_{number}" for number in range(9)),
    "opacity",
    *(f"rot_{number}" for number in range(4)),
    *(f"scale_{number}" for number in range(3)),
    *"xyz",
)


def write_splats(path: Path, centers: np.ndarray, **values: np.ndarray | float) -> None:
    """centers に、不透明な灰色の、半径 1 cm の粒を置く。変えたい値は、名前を付けて渡す。"""
    splats = np.zeros(len(centers), [(name, "<f4") for name in NAMES])
    splats["x"], splats["y"], splats["z"] = np.asarray(centers).T
    splats["rot_0"] = 1
    splats["opacity"] = 10
    for name in ("scale_0", "scale_1", "scale_2"):
        splats[name] = np.log(0.01)
    for name, value in values.items():
        splats[name] = value
    header = ["ply", "format binary_little_endian 1.0", f"element vertex {len(splats)}"]
    header += [*(f"property float {name}" for name in NAMES), "end_header", ""]
    path.write_bytes("\n".join(header).encode() + splats.tobytes())
