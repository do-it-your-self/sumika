from pathlib import Path

import numpy as np
import pytest

from scan_processing.splats.plan import SIZE_PX, draw_plan
from scan_processing.splats.ply import read_splats
from tests.splat_files import write_splats

GROUND_M = 1.0
RED, BLUE = 0.5 / 0.28209479, -0.5 / 0.28209479
WHITE_PIXEL = (255, 255, 255)
# x が 0〜10、z が 0〜5 の範囲の、4 隅にある粒
CORNERS = [[0, 1, 0], [10, 1, 0], [0, 1, 5], [10, 1, 5]]


@pytest.fixture
def draw(work_dir: Path):
    """4 隅と centers の粒を描き、centers の 1 つ目がある所の色を返す。"""

    def draw_splats(centers: list[list[float]], **values: list[float]) -> tuple[int, ...]:
        every = {name: [0.0] * 4 + value for name, value in values.items()}
        if "opacity" in every:
            every["opacity"][:4] = [10] * 4
        if "scale_1" in every:
            every["scale_1"][:4] = [np.log(0.01)] * 4
        write_splats(work_dir / "splats.ply", np.array([*CORNERS, *centers]), **every)
        plan = draw_plan(read_splats(work_dir / "splats.ply"), GROUND_M)
        x, _, z = centers[0]
        pixel = (
            int((x - plan.left_m) / plan.metres_per_pixel),
            int((z - plan.top_m) / plan.metres_per_pixel),
        )
        return plan.picture.getpixel(pixel)

    return draw_splats


def test_shows_the_whole_house_from_above(work_dir: Path) -> None:
    write_splats(work_dir / "splats.ply", np.array(CORNERS), f_dc_0=[RED, BLUE, BLUE, BLUE])
    plan = draw_plan(read_splats(work_dir / "splats.ply"), GROUND_M)
    width_m = SIZE_PX * plan.metres_per_pixel
    # 広いほうの 10 m に、4 % ずつの余白が付く。短いほうは、真ん中に置く
    assert width_m == pytest.approx(10.8, abs=0.1)
    assert (plan.left_m, plan.top_m) == pytest.approx((-0.4, 2.5 - 5.4), abs=0.1)
    pixels = np.asarray(plan.picture)
    rows, columns = np.nonzero((pixels != 255).any(2))
    # 赤いのは x も z も小さい、左上の粒だけ
    red = pixels[rows.min(), columns.min()]
    assert red.tolist() == [255, 128, 128]
    assert len(rows) == 4


@pytest.mark.parametrize(
    ("height", "is_drawn"), [(0.69, False), (0.71, True), (3.49, True), (3.51, False)]
)
def test_the_roof_and_what_is_under_the_ground_are_left_out(
    draw, height: float, is_drawn: bool
) -> None:
    assert (draw([[5.0, height, 2.0]]) != WHITE_PIXEL) == is_drawn


@pytest.mark.parametrize(
    ("values", "is_drawn"),
    [
        ({"opacity": [0.1]}, True),
        ({"opacity": [-0.1]}, False),
        ({"scale_1": [float(np.log(0.14))]}, True),
        ({"scale_1": [float(np.log(0.16))]}, False),
    ],
)
def test_faint_and_wide_splats_are_left_out(draw, values: dict, is_drawn: bool) -> None:
    assert (draw([[5.0, 1.0, 2.0]], **values) != WHITE_PIXEL) == is_drawn


def test_what_is_higher_covers_what_is_lower(draw) -> None:
    low, high = [5.0, 1.0, 2.0], [5.0, 2.0, 2.0]
    assert draw([high, low], f_dc_0=[RED, BLUE]) == (255, 128, 128)
    assert draw([low, high], f_dc_0=[RED, BLUE]) == (0, 128, 128)


def test_the_color_of_a_splat_is_drawn(draw) -> None:
    assert draw([[5.0, 1.0, 2.0]], f_dc_0=[RED / 2]) == (191, 128, 128)


def test_a_few_splats_far_away_do_not_shrink_the_house(work_dir: Path) -> None:
    near = np.random.default_rng(0).uniform([0, 1, 0], [10, 2, 10], (2000, 3))
    write_splats(work_dir / "splats.ply", np.concatenate([near, [[500, 1, 500]]]))
    plan = draw_plan(read_splats(work_dir / "splats.ply"), GROUND_M)
    assert SIZE_PX * plan.metres_per_pixel < 11
