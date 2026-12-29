// @vitest-environment jsdom
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import type {
  HousePoint,
  ScreenPoint,
  SplatScene,
} from "../../src/house-viewer/splat-scene";
import { type Circled, composeMemo } from "../../src/memos/compose-memo";

/** 真ん中は x が 0、書き始めは x が -0.2 の囲み */
const CIRCLED: Circled = {
  strokes: [
    [
      [-0.2, 0],
      [0.2, 0],
    ],
  ],
  objectId: 3,
};
const WRITTEN = { text: "網戸", note_strokes: [], images: [] };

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
    canvas: document.createElement("canvas"),
    capture: () => document.createElement("canvas"),
  } as unknown as SplatScene;
}

test("札は、囲んだ所の真ん中に立て、囲んだ物のメモにする", () => {
  const scene = sceneWith({ 0: [0, 1, 0], [-0.2]: [1, 1, 0] });

  const memo = composeMemo(scene, CIRCLED, WRITTEN);
  expect(memo?.anchor).toEqual([0, 1, 0]);
  expect(memo?.splats).toEqual([[7, 0.6]]);
  expect(memo?.object_id).toBe(3);
  expect(memo?.strokes).toEqual(CIRCLED.strokes);
});

test("真ん中に家が無ければ、線の書き始めに立てる", () => {
  const scene = sceneWith({ [-0.2]: [2, 1, 0] });

  expect(composeMemo(scene, CIRCLED, WRITTEN)?.anchor).toEqual([2, 1, 0]);
});

test("囲んだ所に家が無ければ、残さない", () => {
  expect(composeMemo(sceneWith({}), CIRCLED, WRITTEN)).toBeNull();
});
