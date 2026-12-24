"""頭の高さのカメラで歩いた人の、足元の高さを求める。"""

import numpy as np

# 立って歩く人の頭から足元までは、このくらい離れている
FEET_DEPTHS_M = np.linspace(1.2, 1.9, 15)
FEET_RADIUS_M = 0.6
MIN_FEET_POINTS = 20
# 足元に点が足りないときは、広く見る
AROUND_DEPTHS_M = (0.8, 2.4)
AROUND_RADIUS_M = 1.2
MIN_AROUND_POINTS = 30
AROUND_QUANTILE = 0.85


def find_ground(points: np.ndarray, head: np.ndarray) -> float | None:
    """head の足元の高さを、y の値で返す。まわりに点が足りなければ None。

    points は家の中の点。head と同じ、y が下を向く座標で渡す。
    足元のすぐ近くで、点の一番多い高さを選ぶ。離れた所を見ないので、段差のある所でも、となりの
    段と取り違えない。
    """
    apart = np.hypot(points[:, 0] - head[0], points[:, 2] - head[2])
    depth = points[:, 1] - head[1]

    feet = depth[apart < FEET_RADIUS_M]
    counts, edges = np.histogram(feet, FEET_DEPTHS_M)
    if counts.sum() >= MIN_FEET_POINTS:
        most = counts.argmax()
        return head[1] + (edges[most] + edges[most + 1]) / 2
    shallow, deep = AROUND_DEPTHS_M
    around = depth[(apart < AROUND_RADIUS_M) & (depth > shallow) & (depth < deep)]
    if len(around) >= MIN_AROUND_POINTS:
        # 床より下にも、少しだけ間違った点がある
        return head[1] + np.quantile(around, AROUND_QUANTILE)
    return None
