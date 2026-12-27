import { expect, test } from "vitest";
import { boundsOf, toPath } from "../../src/handwriting/strokes";

test("線を囲む四角を、すべての線から求める", () => {
  const strokes: [number, number][][] = [
    [
      [-0.5, 0],
      [0, 0.25],
    ],
    [[0.5, -0.25]],
  ];

  expect(boundsOf(strokes)).toEqual({
    left: -0.5,
    top: -0.25,
    width: 1,
    height: 0.5,
  });
});

test("点だけの線も、見える長さにして残す", () => {
  expect(
    toPath([
      [
        [0, 0],
        [0.1, 0.2],
      ],
      [[0.3, 0.3]],
    ]),
  ).toBe("M0 0L0.1 0.2h0.0001M0.3 0.3h0.0001");
});
