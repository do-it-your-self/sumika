import { expect, test } from "vitest";
import type { EditedFloor } from "../../src/api";
import { moveChoice } from "../../src/floor-plans/plan-choice";

const [A, B, C] = [1, 2, 3].map((fileId) => ({ fileId, pageNumber: 1 }));

function floor(
  height_m: number,
  previous_height_m: number | null = null,
): EditedFloor {
  return { height_m, previous_height_m };
}

test("階の高さを直しても、同じ階の間取り図を選んだままにする", () => {
  const edited = [floor(0.2, 0), floor(3.2, 3)];

  expect(moveChoice([A, B, C], [0, 3], edited)).toEqual([A, B, C]);
});

test("消した階の間取り図を外し、足りなかった階を足すと、次の間取り図を当てる", () => {
  expect(moveChoice([A, B], [0, 3], [floor(3, 3)])).toEqual([B]);
  const added = [floor(0, 0), floor(3, 3), floor(6)];
  expect(moveChoice([A, B, C], [0, 3], added)).toEqual([A, B, C]);
});

test("下に階を足すと、その階の間取り図が無いので、選び直しになる", () => {
  expect(moveChoice([A], [0], [floor(-3), floor(0, 0)])).toEqual([]);
});
