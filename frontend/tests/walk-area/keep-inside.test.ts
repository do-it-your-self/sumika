import { expect, test } from "vitest";
import type { WalkArea } from "../../src/api";
import {
  STANDING_STILL,
  type Viewpoint,
  WALK_SPEED,
  walk,
} from "../../src/house-viewer/viewpoint";
import { keepInside } from "../../src/walk-area/keep-inside";

/** 1 階は 4 m 四方。そこから x の正の向きへ上がり、折り返して 2 階へ着く階段がある。 */
const HOUSE: WalkArea = {
  floors: [
    {
      floor_height_m: 0,
      outline: [
        [0, 0],
        [4, 0],
        [4, 4],
        [0, 4],
      ],
    },
    {
      floor_height_m: 3,
      outline: [
        [0, 1],
        [4, 1],
        [4, 4],
        [0, 4],
      ],
    },
  ],
  stairs: [
    {
      lower_floor_height_m: 0,
      upper_floor_height_m: 3,
      path: [
        [3.8, 1],
        [6, 1],
        [6, 2],
        [3.8, 2],
      ],
      width_m: 0.9,
    },
  ],
  start: { floor_height_m: 0, x: 1, z: 1, yaw: 0 },
};

const TO_RIGHT = -Math.PI / 2;
const TO_LEFT = Math.PI / 2;
const TO_FRONT = 0;
const TO_BACK = Math.PI;

function at(x: number, z: number, yaw = 0, y = 1.5): Viewpoint {
  return { x, y, z, yaw, pitch: 0 };
}

/** yaw を向いて、およそ 60 fps で meters だけ前へ歩く。 */
function walkForward(
  from: Viewpoint,
  yaw: number,
  meters: number,
  eyeHeight = 1.5,
): Viewpoint {
  const keep = keepInside(HOUSE);
  const frames = Math.ceil((meters / WALK_SPEED) * 60);
  const seconds = meters / WALK_SPEED / frames;
  let now = { ...from, yaw };
  for (let step = 0; step < frames; step += 1) {
    now = keep(
      now,
      walk(now, { ...STANDING_STILL, forward: 1 }, seconds),
      eyeHeight,
    );
  }
  return now;
}

test("範囲の縁で止まる", () => {
  const { x, y, z } = walkForward(at(1, 3), TO_LEFT, 3);

  expect(x).toBeCloseTo(0);
  expect(z).toBeCloseTo(3);
  expect(y).toBe(1.5);
});

test("縁に斜めに当たると、縁に沿って進む", () => {
  const { x, z } = walkForward(at(2, 1), Math.PI / 4, 1.9);

  expect(z).toBeCloseTo(0);
  expect(x).toBeLessThan(1);
});

test("階段を歩いて 2 階へ上がり、また 1 階へ下りる", () => {
  const corner = walkForward(at(2, 1), TO_RIGHT, 4);
  expect(corner.y).toBeGreaterThan(2.5);
  const turned = walkForward(corner, TO_BACK, 1);
  const upstairs = walkForward(turned, TO_LEFT, 4);
  expect(upstairs.x).toBeCloseTo(turned.x - 4, 1);
  expect(upstairs.y).toBeCloseTo(4.5);

  const backCorner = walkForward(upstairs, TO_RIGHT, 4);
  const backTurned = walkForward(backCorner, TO_FRONT, 1);
  const downstairs = walkForward(backTurned, TO_LEFT, 4);
  expect(downstairs.y).toBeCloseTo(1.5);
});

test("階段の途中から、横へは落ちない", () => {
  const onStairs = walkForward(at(2, 1), TO_RIGHT, 3);
  const { y, z } = walkForward(onStairs, TO_FRONT, 2);

  expect(z).toBeCloseTo(0.55);
  expect(y).toBeCloseTo(onStairs.y);
});

test("範囲の外へ移っていても、見回すだけなら動かず、歩き始めると一番近い所へ戻る", () => {
  const keep = keepInside(HOUSE);
  const outside = at(-2, 3, 0, 4.4);
  const turned = { ...outside, yaw: 1 };

  expect(keep(outside, turned, 1.5)).toBe(turned);
  expect(keep(outside, { ...outside, x: -2.1 }, 1.5)).toEqual({
    ...outside,
    x: 0,
    y: 4.5,
  });
});

test("1 フレームが長くても、走って壁の向こうの部屋へ抜けない", () => {
  const { floors, ...house } = HOUSE;
  const nextRoom = {
    floor_height_m: 0,
    outline: [
      [-4, 0],
      [-0.1, 0],
      [-0.1, 4],
      [-4, 4],
    ] satisfies [number, number][],
  };
  const keep = keepInside({ ...house, floors: [...floors, nextRoom] });
  const from = at(0.2, 3, TO_LEFT);
  const input = { ...STANDING_STILL, forward: 1, isRunning: true };

  expect(keep(from, walk(from, input, 0.1), 1.5).x).toBeCloseTo(0);
});

test("1 フレームが長くても、走って階段を上がれる", () => {
  const keep = keepInside(HOUSE);
  const input = { ...STANDING_STILL, forward: 1, isRunning: true };
  let now = at(2, 1, TO_RIGHT);
  for (let step = 0; step < 10; step += 1) {
    now = keep(now, walk(now, input, 0.1), 1.5);
  }

  expect(now.x).toBeGreaterThan(6);
  expect(now.y).toBeGreaterThan(2.5);
});

test("低い目の高さでも、階段を上がると、2 階の床から同じ高さになる", () => {
  const eyeHeight = 0.6;
  const corner = walkForward(at(2, 1, 0, 0.6), TO_RIGHT, 4, eyeHeight);
  const turned = walkForward(corner, TO_BACK, 1, eyeHeight);
  const upstairs = walkForward(turned, TO_LEFT, 4, eyeHeight);
  expect(upstairs.y).toBeCloseTo(3.6);
});

test("選んだ高さと違う高さの所へ移っても、その場から歩き出し、選んだ高さに戻る", () => {
  const keep = keepInside(HOUSE);
  for (const y of [0.6, 1.5, 2]) {
    const arrived = at(3.6, 1.6, 0, y);
    const stepped = keep(arrived, { ...arrived, x: 3.5 }, 0.9);

    expect(stepped.x).toBeCloseTo(3.5);
    expect(stepped.y).toBeCloseTo(0.9);
  }
});
