import { expect, test } from "vitest";
import type { FloorPlanPin } from "../../src/api";
import { placeOnFloor } from "../../src/floor-plans/place-on-floor";

function pin(
  on_image: [number, number],
  on_floor: [number, number],
): FloorPlanPin {
  return { on_image, on_floor };
}

/** 画像の点が、床のどこに来るか。 */
function move(transform: string, [x, y]: [number, number]) {
  const [a, b, c, d, e, f] = transform
    .replace(/matrix\(|\)/g, "")
    .split(" ")
    .map(Number);
  return [a * x + c * y + e, b * x + d * y + f];
}

test.each([
  {
    name: "大きさと位置だけが違う",
    pins: [pin([0.1, 0.1], [2, 3]), pin([0.9, 0.5], [10, 7])],
    middle: [6, 5],
  },
  {
    name: "右へ 90 度回っている",
    pins: [pin([0, 0], [4, 0]), pin([1, 0], [4, 10])],
    middle: [4, 5],
  },
  {
    name: "ななめに置いてある",
    pins: [pin([0.2, 0.7], [-1, 2]), pin([0.6, 0.1], [5, 3])],
    middle: [2, 2.5],
  },
] as const)("2 つの点が、床の点に重なる：$name", ({ pins, middle }) => {
  const [first, second] = pins;
  const transform = placeOnFloor([first, second]);

  for (const { on_image, on_floor } of pins) {
    const [x, z] = move(transform, on_image);
    expect(x).toBeCloseTo(on_floor[0]);
    expect(z).toBeCloseTo(on_floor[1]);
  }
  const [x, z] = move(transform, [
    (first.on_image[0] + second.on_image[0]) / 2,
    (first.on_image[1] + second.on_image[1]) / 2,
  ]);
  expect(x).toBeCloseTo(middle[0]);
  expect(z).toBeCloseTo(middle[1]);
});

test("回しても、画像は裏返らない", () => {
  const transform = placeOnFloor([pin([0, 0], [4, 0]), pin([1, 0], [4, 10])]);

  // 画像の下の端は、右へ回すと、左に来る
  const [x, z] = move(transform, [0, 0.5]);
  expect(x).toBeCloseTo(-1);
  expect(z).toBeCloseTo(0);
});
