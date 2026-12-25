import { expect, test } from "vitest";
import {
  type FloorPoint,
  isInside,
  roomiestPoint,
} from "../../src/overhead-map/floor-outline";

/** 右上が欠けた L 字の部屋 */
const L_SHAPED: FloorPoint[] = [
  [0, 0],
  [2, 0],
  [2, 6],
  [8, 6],
  [8, 9],
  [0, 9],
];

test("L 字の部屋の、欠けた所は外になる", () => {
  expect(isInside(L_SHAPED, [1, 1])).toBe(true);
  expect(isInside(L_SHAPED, [7, 8])).toBe(true);
  expect(isInside(L_SHAPED, [5, 3])).toBe(false);
  expect(isInside(L_SHAPED, [-1, 1])).toBe(false);
});

test("名前は、L 字の部屋でも、部屋の中の広い所に置く", () => {
  const [x, z] = roomiestPoint(L_SHAPED);

  expect(isInside(L_SHAPED, [x, z])).toBe(true);
  expect(z).toBeGreaterThan(6);
});

test("名前は、細長い部屋では、真ん中に置く", () => {
  const corridor: FloorPoint[] = [
    [0, 0],
    [10, 0],
    [10, 2],
    [0, 2],
  ];

  expect(roomiestPoint(corridor)).toEqual([5, 1]);
});
