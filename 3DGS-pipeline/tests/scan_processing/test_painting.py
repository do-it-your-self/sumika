import numpy as np
import pytest

from scan_processing.labels.painting import Mask, paint_masks

SHAPE = (6, 8)
WALL, FLOOR, DESK, CUP = 1, 2, 30, 31


def cover(rows: slice, columns: slice) -> np.ndarray:
    pixels = np.zeros(SHAPE, bool)
    pixels[rows, columns] = True
    return pixels


EVERYWHERE = cover(slice(None), slice(None))


def test_a_pixel_without_a_name_is_zero() -> None:
    painted = paint_masks([Mask(DESK, False, 0.9, cover(slice(2, 4), slice(1, 5)))], SHAPE)
    assert painted.dtype == np.uint8
    assert np.array_equal(painted, np.where(cover(slice(2, 4), slice(1, 5)), DESK, 0))


@pytest.mark.parametrize("order", [1, -1])
def test_a_small_object_is_kept_on_a_large_object_and_on_a_surface(order: int) -> None:
    """面や大きい物のほうが、点数が高くても変わらない。"""
    masks = [
        Mask(WALL, True, 0.99, EVERYWHERE),
        Mask(DESK, False, 0.9, cover(slice(2, 6), slice(0, 6))),
        Mask(CUP, False, 0.5, cover(slice(3, 4), slice(2, 3))),
    ]
    painted = paint_masks(masks[::order], SHAPE)
    assert (painted[0, 0], painted[2, 0], painted[3, 2]) == (WALL, DESK, CUP)


@pytest.mark.parametrize("order", [1, -1])
def test_the_surface_with_the_higher_score_is_kept(order: int) -> None:
    masks = [
        Mask(WALL, True, 0.6, EVERYWHERE),
        Mask(FLOOR, True, 0.7, cover(slice(3, 6), slice(None))),
    ]
    painted = paint_masks(masks[::order], SHAPE)
    assert (painted[2, 0], painted[3, 0]) == (WALL, FLOOR)
