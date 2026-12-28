import { beforeEach, expect, test } from "vitest";
import type { ObjectSummary, PointedPlace } from "../../src/api";
import { client } from "../../src/api/client.gen";
import { findCircledObject } from "../../src/circling/find-circled-object";
import type { Stroke } from "../../src/handwriting/strokes";
import type {
  HousePoint,
  ScreenPoint,
  SplatScene,
} from "../../src/house-viewer/splat-scene";

/** 真ん中 (x, y) が、奥行き z にある、1 辺 1 m の物。 */
function box(id: number, x: number, y: number, z: number): ObjectSummary {
  return {
    id,
    entity_id: id,
    local_id: id,
    label: { label_id: 1, name: "box", ja: "箱", kind: "object" },
    splat_count: 1,
    box_min: [x - 0.5, y - 0.5, z - 0.5],
    box_max: [x + 0.5, y + 0.5, z + 0.5],
    thumbnail_photo_id: null,
    opening: null,
  };
}

function windowAt(id: number, x: number, y: number, z: number): ObjectSummary {
  return {
    ...box(id, x, y, z),
    opening: { id, entity_id: id, kind: "window" },
  };
}

/** 原点から -z を向き、遠くても同じ大きさに見える家。10 m が画面の高さになる。 */
function houseShowing(surface: HousePoint | null) {
  return {
    viewpoint: { x: 0, y: 1, z: 0, yaw: 0, pitch: 0 },
    locate: ([x, y, z]: HousePoint) => {
      if (z > 0) return null;
      return { at: [x / 10, -y / 10], distance: -z };
    },
    findSurface: (points: ScreenPoint[]) => {
      aimed = points;
      if (!surface) return null;
      return { point: surface, splats: [[7, 0.6]] };
    },
  } as unknown as SplatScene;
}

/** 真ん中 (x, y) を、幅も高さも size m で囲む線。 */
function circle(x: number, y: number, size: number): Stroke {
  const half = size / 2;
  return [
    [(x - half) / 10, (-y - half) / 10],
    [(x + half) / 10, (-y + half) / 10],
  ];
}

const HIT = box(1, 0, 0, -3);
let aimed: ScreenPoint[];
let asked: PointedPlace[];
let answer: () => Response;

beforeEach(() => {
  aimed = [];
  asked = [];
  answer = () => Response.json(HIT);
  client.setConfig({
    baseUrl: "http://localhost",
    fetch: async (input) => {
      asked.push(await (input as Request).json());
      return answer();
    },
  });
});

test("囲みの真ん中へ出した光線が当たった物を選ぶ", async () => {
  const found = await findCircledObject(
    houseShowing([0, 0, -2.5]),
    "sample",
    circle(2, 0, 1),
    [],
  );

  expect(found?.id).toBe(1);
  expect(aimed).toHaveLength(1);
  expect(aimed[0][0]).toBeCloseTo(0.2);
  expect(asked).toEqual([
    { seen_from: [0, 1, 0], surface: [0, 0, -2.5], splats: [[7, 0.6]] },
  ]);
});

test("物でない所や、聞けなかったときは、物とみなさない", async () => {
  const find = () =>
    findCircledObject(houseShowing([0, 0, -2]), "sample", circle(0, 0, 1), [
      HIT,
    ]);

  answer = () => Response.json(null);
  expect(await find()).toBeNull();
  answer = () => Response.json({}, { status: 500 });
  expect(await find()).toBeNull();
});

test("窓は、光線がブラインドや外に当たっても、囲みと一番重なれば選ぶ", async () => {
  const objects = [windowAt(2, 0, 0, -3)];
  const find = (surface: HousePoint, size: number) =>
    findCircledObject(
      houseShowing(surface),
      "sample",
      circle(0, 0, size),
      objects,
    );

  for (const z of [-2.8, -20]) {
    expect((await find([0, 0, z], 1))?.id).toBe(2);
  }
  expect(asked).toEqual([]);
  // 手前の物に遮られているときや、窓の一部だけを囲んだときは、光線で決める
  expect((await find([0, 0, -1], 1))?.id).toBe(1);
  expect((await find([0, 0, -2.8], 0.3))?.id).toBe(1);
});

test("空しか見えない所では、囲みと重なる窓だけを選ぶ", async () => {
  const sky = houseShowing(null);
  const objects = [HIT, windowAt(2, 0.6, 0, -3), windowAt(3, 0, 0, -3)];
  const find = (line: Stroke, among: ObjectSummary[]) =>
    findCircledObject(sky, "sample", line, among);

  expect((await find(circle(0, 0, 1), objects))?.id).toBe(3);
  expect(await find(circle(0, 0, 1), [HIT])).toBeNull();
  expect(await find(circle(3, 3, 1), objects)).toBeNull();
  // 後ろまで続く窓は、見える大きさが決まらない
  expect(await find(circle(0, 0, 1), [windowAt(4, 0, 0, 0)])).toBeNull();
  expect(asked).toEqual([]);
});
