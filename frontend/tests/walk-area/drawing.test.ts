import { expect, test } from "vitest";
import type { FloorPoint } from "../../src/overhead-map/floor-outline";
import {
  type Drawing,
  findCorner,
  findProblem,
  findShape,
  moveCorner,
  removeShape,
} from "../../src/walk-area/drawing";

const HEIGHTS = [0, 3];
const OUTLINE: FloorPoint[] = [
  [0, 0],
  [4, 0],
  [4, 4],
  [0, 4],
];
const DRAWN: Drawing = {
  floors: [
    { floor_height_m: 0, outline: OUTLINE },
    { floor_height_m: 3, outline: OUTLINE.map(([x, z]) => [x + 7, z]) },
  ],
  stairs: [
    {
      lower_floor_height_m: 0,
      upper_floor_height_m: 3,
      path: [
        [3.5, 2],
        [7.5, 2],
      ],
      width_m: 0.5,
    },
  ],
  start: { floor_height_m: 0, x: 1, z: 1, yaw: 0 },
};

test("近くの角だけを見つけて動かす", () => {
  const corner = findCorner(DRAWN, 0, [3.9, 0.1], 0.3);
  expect(corner).toEqual({ kind: "floors", index: 0, corner: 1 });
  expect(findCorner(DRAWN, 0, [2, 1], 0.3)).toBeNull();
  // ほかの階の角は動かさない
  expect(findCorner(DRAWN, 0, [11, 0], 0.3)).toBeNull();

  if (!corner) throw new Error("角が無い");
  const moved = moveCorner(DRAWN, corner, [5, 0]);
  expect(moved.floors[0].outline[1]).toEqual([5, 0]);
  expect(DRAWN.floors[0].outline[1]).toEqual([4, 0]);
});

test("重なっている所では階段を選び、選んだものだけを消す", () => {
  const stairs = findShape(DRAWN, 0, [3.8, 2.1]);
  expect(stairs).toEqual({ kind: "stairs", index: 0 });
  expect(findShape(DRAWN, 0, [1, 1])).toEqual({ kind: "floors", index: 0 });
  expect(findShape(DRAWN, 0, [6, 6])).toBeNull();

  if (!stairs) throw new Error("階段が無い");
  const removed = removeShape(DRAWN, stairs);
  expect(removed.stairs).toEqual([]);
  expect(removed.floors).toHaveLength(2);
});

test.each<[string | null, Partial<Drawing>]>([
  [null, {}],
  ["歩ける範囲を囲んでください", { floors: [] }],
  ["最初に立つ位置を置いてください", { start: null }],
  [
    "最初に立つ位置を、歩ける範囲の中に置いてください",
    { start: { floor_height_m: 3, x: 1, z: 1, yaw: 0 } },
  ],
  [
    "階段の端を、2 階の歩ける範囲につなげてください",
    { floors: [DRAWN.floors[0]] },
  ],
])("保存できない理由：%s", (problem, changes) => {
  expect(findProblem({ ...DRAWN, ...changes }, HEIGHTS)).toBe(problem);
});
