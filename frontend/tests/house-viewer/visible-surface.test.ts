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

  expect(findVisibleSurface(splats, origin, [forward])?.z).toBeCloseTo(-2);
});

test("薄い粒は、重なって半分まで隠れた所を表面とする", () => {
  const splats = wallsAt([
    { z: -4, opacity: 0.3 },
    { z: -2, opacity: 0.3 },
  ]);

  expect(findVisibleSurface(splats, origin, [forward])?.z).toBeCloseTo(-4);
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
  expect(find([up, forward, right])?.z).toBeCloseTo(-2);
  expect(find([up, right, forward])?.x).toBeCloseTo(3);
  expect(find([up])).toBeNull();
});
