"""写真を JPEG で書く。"""

from pathlib import Path

import numpy as np
from PIL import Image


def write_jpeg(path: Path, picture: np.ndarray, quality: int) -> None:
    # 色を間引くと、物の縁の色がにじむ
    Image.fromarray(picture).save(path, quality=quality, subsampling=0)
