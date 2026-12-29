import { expect, test } from "vitest";
import type { Stroke } from "../../src/handwriting/strokes";
import { cropAround } from "../../src/memos/circled-thumbnail";

/** 横長の画面。幅 ÷ 高さ */
const SCREEN = 16 / 9;

/** 左上と右下を通る囲み */
const circle = (
  left: number,
  top: number,
  right: number,
  bottom: number,
): Stroke[] => [
  [
    [left, top],
    [right, bottom],
  ],
];

test("小さい囲みは、ぼやけない大きさの 4:3 で、真ん中に置いて切り抜く", () => {
  const area = cropAround(circle(-0.02, -0.02, 0.02, 0.02), SCREEN);

  expect(area.height).toBe(0.25);
  expect(area.width).toBeCloseTo(0.25 * (4 / 3));
  expect(area.left + area.width / 2).toBeCloseTo(0);
  expect(area.top + area.height / 2).toBeCloseTo(0);
});

test("囲みは、まわりに余白を残して全部入れる", () => {
  const area = cropAround(circle(-0.2, -0.1, 0.4, 0.2), SCREEN);

  expect(area.left).toBeLessThan(-0.2);
  expect(area.left + area.width).toBeGreaterThan(0.4);
  expect(area.top).toBeLessThan(-0.1);
  expect(area.top + area.height).toBeGreaterThan(0.2);
  expect(area.width / area.height).toBeCloseTo(4 / 3);
});

test("画面の端の囲みは、画面からはみ出さないようにずらす", () => {
  const area = cropAround(circle(0.8, 0.4, 0.88, 0.49), SCREEN);

  expect(area.left + area.width).toBeCloseTo(SCREEN / 2);
  expect(area.top + area.height).toBeCloseTo(0.5);
});

test("縦長の画面いっぱいの囲みは、画面の幅で切り抜く", () => {
  const area = cropAround(circle(-0.25, -0.4, 0.25, 0.4), 0.5);

  expect(area.width).toBeCloseTo(0.5);
  expect(area.left).toBeCloseTo(-0.25);
});
