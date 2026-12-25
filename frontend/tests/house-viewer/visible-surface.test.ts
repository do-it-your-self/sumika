import type { PackedSplats } from "@sparkjsdev/spark";
import { Quaternion, Ray, Vector3 } from "three";
import { expect, test } from "vitest";
import { findVisibleSurface } from "../../src/house-viewer/visible-surface";

/** -z へ向かう光線の先に、壁のように薄い粒を置く。 */
function wallsAt(walls: { z: number; opacity: number; x?: number }[]) {
  return {
    forEachSplat(callback: (...splat: unknown[]) => void) {
      for (const [index, { z, opacity, x = 0 }] of walls.entries()) {
        const center = new Vector3(x, 0, z);
        const scales = new Vector3(0.1, 0.1, 0.001);
        callback(index, center, scales, new Quaternion(), opacity);
      }
    },
  } as unknown as PackedSplats;
}
const forward = new Ray(new Vector3(), new Vector3(0, 0, -1));

test("はっきり見える粒を、表面とする", () => {
  const splats = wallsAt([
    { z: -5, opacity: 1 },
    { z: -2, opacity: 0.9 },
  ]);

  expect(findVisibleSurface(splats, forward)?.z).toBeCloseTo(-2);
});

test("薄い粒は、重なって半分まで隠れた所を表面とする", () => {
  const splats = wallsAt([
    { z: -4, opacity: 0.3 },
    { z: -2, opacity: 0.3 },
  ]);

  expect(findVisibleSurface(splats, forward)?.z).toBeCloseTo(-4);
});

test("後ろの粒と、光線から離れた粒は、表面としない", () => {
  const splats = wallsAt([
    { z: 2, opacity: 1 },
    { z: -2, opacity: 1, x: 1 },
  ]);

  expect(findVisibleSurface(splats, forward)).toBeNull();
});
