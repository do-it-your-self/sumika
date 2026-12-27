import { DataUtils, PerspectiveCamera } from "three";
import { expect, test } from "vitest";
import { boxSplats, pickSplats } from "../../src/house-viewer/pick-splats";
import { widenView } from "../../src/house-viewer/view-range";

type Center = [x: number, y: number, z: number];

/** centers の 1 つずつに、256 粒（まとめて調べる数）を続けて置く。 */
function groupsAt(centers: Center[]) {
  const words = centers.flatMap(([x, y, z]) => {
    const half = DataUtils.toHalfFloat;
    const splat = [0, (half(x) | (half(y) << 16)) >>> 0, half(z), 0];
    return Array.from({ length: 256 }, () => splat).flat();
  });
  return boxSplats(Uint32Array.from(words), centers.length * 256);
}

const view = widenView(new PerspectiveCamera(60, 1, 0.05, 100), 1.4);

test("視界の中の粒だけを、順番を変えずに選ぶ", () => {
  const boxes = groupsAt([
    [0, 0, -5],
    [0, 0, 5],
    [1, -1, -3],
    [40, 0, -3],
  ]);
  const order = Uint32Array.of(1023, 600, 300, 5, 512, 0);

  expect([...pickSplats(order, boxes, view)]).toEqual([600, 5, 512, 0]);
});

test("一部だけが視界にかかるまとまりは、すべて選ぶ", () => {
  const [ahead] = groupsAt([[0, 0, -5]]);
  const [behind] = groupsAt([[0, 0, 5]]);
  const across = { min: ahead.min, max: behind.max };

  expect([...pickSplats(Uint32Array.of(7), [across], view)]).toEqual([7]);
});
