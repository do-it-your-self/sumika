import { PackedSplats } from "@sparkjsdev/spark";
import { Color, Quaternion, Vector3 } from "three";
import { expect, test } from "vitest";
import { findVisibleSurface } from "../../src/house-viewer/visible-surface";

/** 原点から -z へ向かう光線の先に、壁のように薄い粒を置く。 */
function wallsAt(walls: { z: number; opacity: number; x?: number }[]) {
  const splats = new PackedSplats({ maxSplats: walls.length });
  for (const { z, opacity, x = 0 } of walls) {
    splats.pushSplat(
      new Vector3(x, 0, z),
      new Vector3(0.1, 0.1, 0.001),
      new Quaternion(),
      opacity,
      new Color(),
    );
  }
  return splats;
}
const origin = new Vector3();
const forward = new Vector3(0, 0, -1);
const right = new Vector3(1, 0, 0);
const up = new Vector3(0, 1, 0);

test("はっきり見える粒を、表面とする", () => {
  const splats = wallsAt([
    { z: -5, opacity: 1 },
    { z: -2, opacity: 0.9 },
  ]);

  expect(findVisibleSurface(splats, origin, [forward])?.point.z).toBeCloseTo(
    -2,
  );
});

test("薄い粒は、重なって半分まで隠れた所を表面とする", () => {
  const splats = wallsAt([
    { z: -4, opacity: 0.3 },
    { z: -2, opacity: 0.3 },
  ]);

  expect(findVisibleSurface(splats, origin, [forward])?.point.z).toBeCloseTo(
    -4,
  );
});

test("後ろの粒と、光線から離れた粒は、表面としない", () => {
  const splats = wallsAt([
    { z: 2, opacity: 1 },
    { z: -2, opacity: 1, x: 1 },
  ]);

  expect(findVisibleSurface(splats, origin, [forward])).toBeNull();
});

test("何本も調べるときは、先に並べた光線で見つかった表面を返す", () => {
  const splats = wallsAt([
    { z: -2, opacity: 1 },
    { z: 0, opacity: 1, x: 3 },
  ]);

  const find = (directions: Vector3[]) =>
    findVisibleSurface(splats, origin, directions);
  expect(find([up, forward, right])?.point.z).toBeCloseTo(-2);
  expect(find([up, right, forward])?.point.x).toBeCloseTo(3);
  expect(find([up])).toBeNull();
});

test("表面までに光線を遮った粒と、遮った量を返す。表面より後ろの粒は入れない", () => {
  const splats = wallsAt([
    { z: -5, opacity: 1 },
    { z: -4, opacity: 0.5 },
    { z: -2, opacity: 0.2 },
  ]);

  const covering = findVisibleSurface(splats, origin, [forward])?.splats ?? [];

  expect(covering.map(([splat]) => splat)).toEqual([2, 1]);
  expect(covering[0][1]).toBeCloseTo(0.2, 1);
  // 手前で 2 割が隠れた残りの、半分
  expect(covering[1][1]).toBeCloseTo(0.4, 1);
});
