// @vitest-environment jsdom
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import type { Stroke } from "../../src/handwriting/strokes";
import type {
  HousePoint,
  ScreenPoint,
  SplatScene,
} from "../../src/house-viewer/splat-scene";
import { composeMemo, type Written } from "../../src/memos/compose-memo";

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

const CIRCLED: Written = { strokes: STROKES, text: "", note_strokes: [] };
const TYPED: Written = { strokes: [], text: "網戸", note_strokes: [] };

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
      points.map(([x]) => surfaces[x]).find(Boolean) ?? null,
    capture: () => document.createElement("canvas"),
  } as unknown as SplatScene;
}

test("札は、書いた所の真ん中に立てる", () => {
  const scene = sceneWith({ 0: [0, 1, 0], [-0.2]: [1, 1, 0] });

  expect(composeMemo(scene, CIRCLED)?.anchor).toEqual([0, 1, 0]);
});

test("真ん中に家が無ければ、線の書き始めに立てる", () => {
  const scene = sceneWith({ 0.1: [2, 1, 0] });

  expect(composeMemo(scene, CIRCLED)?.anchor).toEqual([2, 1, 0]);
});

test("線を引いていないメモの札は、画面の中央に立てる", () => {
  const scene = sceneWith({ 0: [0, 1, 0], 0.3: [3, 1, 0] });

  expect(composeMemo(scene, TYPED)?.anchor).toEqual([0, 1, 0]);
});

test("中央に家が無ければ、その近くに立てる", () => {
  const scene = sceneWith({ 0.3: [3, 1, 0] });

  expect(composeMemo(scene, TYPED)?.anchor).toEqual([3, 1, 0]);
});
