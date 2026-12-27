import { DataUtils } from "three";
import { expect, test } from "vitest";
import { GroundMap } from "../../src/ground/ground-map";

type Point = [x: number, y: number, z: number];

/** 粒を、ライブラリと同じ並びの数にする。 */
function mapOf(points: Point[], opacity = 255): GroundMap {
  const half = DataUtils.toHalfFloat;
  const packedArray = new Uint32Array(
    points.flatMap(([x, y, z]) => [
      opacity * 2 ** 24,
      half(x) + half(y) * 2 ** 16,
      half(z),
      0,
    ]),
  );
  return new GroundMap({ packedArray, numSplats: points.length });
}

/** 真ん中が x と z の、1 m 四方の板。 */
function plate(y: number, x = 0, z = 0): Point[] {
  const points: Point[] = [];
  for (let i = -10; i <= 10; i += 1) {
    for (let j = -10; j <= 10; j += 1) {
      points.push([x + i * 0.05, y, z + j * 0.05]);
    }
  }
  return points;
}

test("決めた範囲の中で、一番高い面の高さを返す", () => {
  const map = mapOf([...plate(-1.8), ...plate(-1.1), ...plate(1)]);

  expect(map.findGround(0, 0, -3, -1.5)).toBeCloseTo(-1.8, 1);
  expect(map.findGround(0, 0, -3, 0)).toBeCloseTo(-1.1, 1);
  expect(map.findGround(0, 0, -3, 2)).toBeCloseTo(1, 1);
  expect(map.findGround(0, 0, -0.9, 0.5)).toBeNull();
  expect(map.findGround(3, 0, -3, 2)).toBeNull();
});

test("壁の途中には立てない", () => {
  const wall: Point[] = [];
  for (let y = 0; y < 2.4; y += 0.02) {
    for (let x = -0.5; x < 0.5; x += 0.04) wall.push([x, y, 0]);
  }
  const map = mapOf([...plate(0), ...wall]);

  expect(map.findGround(0, 0, -1, 1)).toBeNull();
  expect(map.findGround(0, 0.3, -1, 1)).toBeCloseTo(0, 1);
});

test("床の上に、粒がまばらに散っていても、床を見つける", () => {
  const map = mapOf([...plate(0), [0, 0.3, 0], [0.02, 0.4, 0]]);

  expect(map.findGround(0, 0, -1, 0.35)).toBeCloseTo(0, 1);
});

test("薄い粒は、面とみなさない", () => {
  expect(mapOf(plate(0), 50).findGround(0, 0, -1, 1)).toBeNull();
});
