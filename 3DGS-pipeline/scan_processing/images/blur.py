import numpy as np
from scipy import ndimage

SMOOTHING_PIXELS = 11


def measure_blur(gray: np.ndarray) -> float:
    """ぼやけを、0（くっきり）から 1（ぼやけている）で返す。

    さらにぼかしたときに、となりの画素との差がどれだけ残るかを測る。
    もとからぼやけている写真は、ぼかしても差があまり減らない。
    Crete ほか「The Blur Effect」（2007）の方法。
    """
    image = gray.astype(np.float32)
    return max(_blur_along(image, axis) for axis in (0, 1))


def _blur_along(image: np.ndarray, axis: int) -> float:
    differences = np.abs(ndimage.sobel(image, axis=axis))
    smoothed = ndimage.uniform_filter1d(image, SMOOTHING_PIXELS, axis=axis)
    lost = np.maximum(differences - np.abs(ndimage.sobel(smoothed, axis=axis)), 0)
    # 縁の画素は、写真の外を折り返して計算しているので使わない
    inside = (slice(2, -1), slice(2, -1))
    total = float(differences[inside].sum(dtype=np.float64))
    if total == 0:
        return 1.0
    return 1 - float(lost[inside].sum(dtype=np.float64)) / total
