import { PackedSplats } from "@sparkjsdev/spark";
import { Color, Quaternion, Vector3 } from "three";
import { expect, test } from "vitest";
import { findSurfaceShapes } from "../../src/house-viewer/surface-shape";

const STEPS = [-0.1, -0.05, 0, 0.05, 0.1];

function splatsAt(centers: Vector3[]) {
  const splats = new PackedSplats({ maxSplats: centers.length + 1 });
  for (const center of centers) {
    splats.pushSplat(
      center,
      new Vector3(0.02, 0.02, 0.02),
      new Quaternion(),
      1,
      new Color(),
    );
  }
  return splats;
}

test("壁の向きは、見ていた側を向く", () => {
  // x = 2 にある、x を向いた壁
  const wall = STEPS.flatMap((y) => STEPS.map((z) => new Vector3(2, y, z)));
  const point = new Vector3(2, 0, 0);

  const [fromLeft, fromRight] = findSurfaceShapes(splatsAt(wall), [
    { point, seenFrom: new Vector3(0, 0.5, 1) },
    { point, seenFrom: new Vector3(4, 0.5, 1) },
  ]);

  expect(fromLeft.normal.distanceTo(new Vector3(-1, 0, 0))).toBeLessThan(0.01);
  expect(fromRight.normal.distanceTo(new Vector3(1, 0, 0))).toBeLessThan(0.01);
});

test("粒の無い窓と、平らでない植物では、見ていた人の方を、水平に向く", () => {
  const plant = STEPS.flatMap((x) =>
    STEPS.flatMap((y) => STEPS.map((z) => new Vector3(x, y, z))),
  );
  const spot = { point: new Vector3(), seenFrom: new Vector3(0, 1.5, 3) };

  for (const splats of [splatsAt([]), splatsAt(plant)]) {
    const [{ normal }] = findSurfaceShapes(splats, [spot]);
    expect(normal.distanceTo(new Vector3(0, 0, 1))).toBeLessThan(0.01);
  }
});

test("点が粒の間に埋もれていたら、一番手前の粒までの長さを返す", () => {
  // 点より 2 cm 手前にも粒がある、厚みのある壁
  const wall = [0, 0.02].flatMap((z) =>
    STEPS.flatMap((x) => STEPS.map((y) => new Vector3(x, y, z))),
  );

  const [{ height }] = findSurfaceShapes(splatsAt(wall), [
    { point: new Vector3(), seenFrom: new Vector3(0, 0, 3) },
  ]);

  expect(height).toBeCloseTo(0.02, 2);
});
