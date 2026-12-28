// @vitest-environment jsdom
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import type { Stroke } from "../../src/handwriting/strokes";
import type {
  HousePoint,
  ScreenPoint,
  SplatScene,
} from "../../src/house-viewer/splat-scene";
import { composeMemo } from "../../src/memos/compose-memo";

const STROKES: Stroke[] = [
  [
    [-0.2, 0],
    [-0.1, 0],
  ],
  [
    [0.1, 0],
    [0.2, 0],
  ],
];

beforeEach(() => {
  // jsdom は canvas を持たない
  vi.spyOn(HTMLCanvasElement.prototype, "getContext").mockReturnValue(null);
  vi.spyOn(HTMLCanvasElement.prototype, "toDataURL").mockReturnValue(
    "data:image/jpeg;base64,AAAA",
  );
});
afterEach(() => {
  vi.restoreAllMocks();
});

/** 画面の横の位置 x ごとに、見えている家の表面を決める。 */
function sceneWith(surfaces: Record<number, HousePoint>) {
  return {
    viewpoint: { x: 0, y: 0, z: 0, yaw: 0, pitch: 0 },
    findSurface: (points: ScreenPoint[]) =>
      points
        .map(([x]) => surfaces[Number(x.toFixed(2))])
        .filter(Boolean)
        .map((point) => ({ point, splats: [[7, 0.6]] }))
        .at(0) ?? null,
    capture: () => document.createElement("canvas"),
  } as unknown as SplatScene;
}

test("札は、書いた所の真ん中に立てる", () => {
  const scene = sceneWith({ 0: [0, 1, 0], [-0.2]: [1, 1, 0] });

  expect(composeMemo(scene, STROKES)?.anchor).toEqual([0, 1, 0]);
});

test("真ん中に家が無ければ、線の書き始めに立てる", () => {
  const scene = sceneWith({ 0.1: [2, 1, 0] });

  expect(composeMemo(scene, STROKES)?.anchor).toEqual([2, 1, 0]);
});

test("囲んでから書き足しても、囲んだ所の真ん中に立てる", () => {
  const scene = sceneWith({ 0: [0, 1, 0], [-0.15]: [1, 1, 0] });
  const [circle, added] = STROKES;

  const circled = { line: circle, object: { object_id: 3, name: "棚" } };
  const memo = composeMemo(scene, [circle, added], circled);
  expect(memo?.anchor).toEqual([1, 1, 0]);
  expect(memo?.splats).toEqual([[7, 0.6]]);
  expect(memo?.object_id).toBe(3);
  // 囲んだ線を消したら、残った線の真ん中にする
  const rest = sceneWith({ 0.15: [2, 1, 0] });
  const left = composeMemo(rest, [added], circled);
  expect(left?.anchor).toEqual([2, 1, 0]);
  expect(left?.object_id).toBeNull();
});
