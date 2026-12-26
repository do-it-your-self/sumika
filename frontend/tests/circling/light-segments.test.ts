import { expect, test } from "vitest";
import { toLightSegments } from "../../src/circling/light-segments";
import type { Stroke } from "../../src/handwriting/strokes";

// 一周の長さは 1.2
const LOOP: Stroke = [
  [0, 0],
  [0.3, 0],
  [0.3, 0.3],
  [0, 0.3],
  [0, 0],
];

test("書き終えた線では、終わりまで流れた光が、始まりへ続く", () => {
  const segments = toLightSegments(LOOP, false);

  const first = segments[0].phases[0];
  const last = segments.at(-1)?.phases[1] ?? 0;
  expect(first).toBe(0);
  expect(last).toBeGreaterThan(0);
  expect(last).toBeCloseTo(Math.round(last));
});

test("書いている間は、線を伸ばしても、書いた所の光が動かない", () => {
  const before = toLightSegments(LOOP.slice(0, 3), true);
  const after = toLightSegments(LOOP, true);

  expect(after.slice(0, 3)).toEqual(before);
});

test("触れただけの点も、1 つの区間になる", () => {
  expect(toLightSegments([[0.1, 0.2]], false)).toEqual([
    { from: [0.1, 0.2], to: [0.1, 0.2], phases: [0, 0] },
  ]);
});
