import numpy as np
import pytest

from scan_processing.cameras.ground import find_ground

# y は下を向く。床の高さを 0 とする
HEAD = np.array([1.0, -1.6, 2.0])


def scatter(count: int, y: float, near_m: float = 0, far_m: float = 0.5) -> np.ndarray:
    """HEAD から横に near_m から far_m 離れた所に、点を散らす。"""
    random = np.random.default_rng(0)
    angle, apart = random.uniform(0, 2 * np.pi, count), random.uniform(near_m, far_m, count)
    points = np.stack([apart * np.cos(angle), random.normal(y, 0.005, count)], axis=1)
    return np.column_stack([HEAD[0] + points[:, 0], points[:, 1], HEAD[2] + apart * np.sin(angle)])


def test_the_ground_is_where_most_points_under_the_feet_are() -> None:
    points = np.concatenate([scatter(100, 0), scatter(60, -0.3), scatter(500, -0.45)])
    assert find_ground(points, HEAD) == pytest.approx(0, abs=0.03)


def test_the_next_step_of_the_stairs_is_not_the_ground() -> None:
    points = np.concatenate([scatter(30, 0), scatter(900, 0.2, near_m=0.7, far_m=1.1)])
    assert find_ground(points, HEAD) == pytest.approx(0, abs=0.03)


@pytest.mark.parametrize("height", [1.22, 1.88])
def test_the_head_may_be_low_or_high(height: float) -> None:
    points = scatter(25, HEAD[1] + height)
    assert find_ground(points, HEAD) == pytest.approx(HEAD[1] + height, abs=0.03)


def test_looks_wider_when_few_points_are_under_the_feet() -> None:
    points = np.concatenate(
        [
            scatter(10, 0),
            scatter(80, 0.1, near_m=0.7, far_m=1.1),
            scatter(5, 0.6, 0.7, 1.1),
            scatter(120, -0.5, 0.7, 1.1),  # 机
        ]
    )
    assert find_ground(points, HEAD) == pytest.approx(0.1, abs=0.03)


def test_does_not_guess_the_ground_where_there_are_no_points() -> None:
    far = scatter(500, 0.5, near_m=1.5, far_m=3)
    assert find_ground(far, HEAD) is None
    assert find_ground(scatter(29, 0.1, near_m=0.7, far_m=1.1), HEAD) is None
