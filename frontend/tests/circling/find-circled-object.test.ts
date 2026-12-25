import { expect, test } from "vitest";
import type { ObjectSummary } from "../../src/api";
import { findCircledObject } from "../../src/circling/find-circled-object";
import type { Stroke } from "../../src/handwriting/strokes";
import type {
  HousePoint,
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
    viewpoint: { x: 0, y: 0, z: 0, yaw: 0, pitch: 0 },
    locate: ([x, y, z]: HousePoint) => {
      if (z > 0) return null;
      return { at: [x / 10, -y / 10], distance: -z };
    },
    findSurface: () => surface,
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

const NEAR = box(1, 0, 0, -3);

test("囲みと一番重なる物を選ぶ。大きさがずれていてもよい", () => {
  const objects = [box(2, 0.6, 0, -3), NEAR, box(3, 3, 0, -3)];
  const scene = houseShowing([0, 0, -2.5]);

  for (const size of [0.7, 1, 1.6]) {
    expect(findCircledObject(scene, circle(0, 0, size), objects)?.id).toBe(1);
  }
});

test("物から離れた所や、物よりずっと大きく囲んだ所は、物とみなさない", () => {
  const scene = houseShowing([0, 0, -2.5]);

  expect(findCircledObject(scene, circle(3, 3, 1), [NEAR])).toBeNull();
  expect(findCircledObject(scene, circle(0, 0, 4), [NEAR])).toBeNull();
});

test("壁の向こうに隠れた物は選ばない", () => {
  const behind = box(1, 0, 0, -6);

  expect(
    findCircledObject(houseShowing([0, 0, -2]), circle(0, 0, 1), [behind]),
  ).toBeNull();
});

test("窓は、外が見えていても、空しか見えなくても選ぶ。手前が遮られていれば選ばない", () => {
  const objects = [windowAt(1, 0, 0, -3)];
  const line = circle(0, 0, 1);

  for (const surface of [[0, 0, -20], null] as (HousePoint | null)[]) {
    expect(findCircledObject(houseShowing(surface), line, objects)?.id).toBe(1);
  }
  expect(findCircledObject(houseShowing([0, 0, -1]), line, objects)).toBeNull();
});

test("後ろまで続く物は選ばない", () => {
  const scene = houseShowing([0, 0, -0.2]);

  expect(
    findCircledObject(scene, circle(0, 0, 1), [box(1, 0, 0, 0)]),
  ).toBeNull();
});
