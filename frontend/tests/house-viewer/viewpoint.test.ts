import { expect, test } from "vitest";
import {
  combineInputs,
  look,
  STANDING_STILL,
  type Viewpoint,
  walk,
} from "../../src/house-viewer/viewpoint";

const origin: Viewpoint = { x: 0, y: 1.5, z: 0, yaw: 0, pitch: 0 };

function distance(to: Viewpoint) {
  return Math.hypot(to.x - origin.x, to.z - origin.z);
}

test("前へ歩くと、向いている方へ進む", () => {
  const ahead = walk(origin, { forward: 1, right: 0, turn: 0 }, 1);
  expect(ahead.x).toBeCloseTo(0);
  expect(ahead.z).toBeLessThan(0);

  const facingLeft = { ...origin, yaw: Math.PI / 2 };
  const left = walk(facingLeft, { forward: 1, right: 0, turn: 0 }, 1);
  expect(left.x).toBeLessThan(0);
  expect(left.z).toBeCloseTo(0);
});

test("右へ歩いても、向きは変わらない", () => {
  const right = walk(origin, { forward: 0, right: 1, turn: 0 }, 1);
  expect(right.x).toBeGreaterThan(0);
  expect(right.z).toBeCloseTo(0);
  expect(right.yaw).toBe(0);
});

test("斜めに歩いても速くならない", () => {
  const straight = walk(origin, { forward: 1, right: 0, turn: 0 }, 1);
  const diagonal = walk(origin, { forward: 1, right: 1, turn: 0 }, 1);
  expect(distance(diagonal)).toBeCloseTo(distance(straight));
});

test("進む距離は、フレームの刻み方によらない", () => {
  const once = walk(origin, { forward: 1, right: 0, turn: 0 }, 1);
  let stepped = origin;
  for (let frame = 0; frame < 60; frame += 1) {
    stepped = walk(stepped, { forward: 1, right: 0, turn: 0 }, 1 / 60);
  }
  expect(distance(stepped)).toBeCloseTo(distance(once));
});

test("見上げたまま歩いても、目の高さは変わらない", () => {
  const lookingUp = look(origin, 0, 1);
  const ahead = walk(lookingUp, { forward: 1, right: 0, turn: 0 }, 1);
  expect(ahead.y).toBe(origin.y);
});

test("止まっている間は、同じ視点を返す", () => {
  expect(walk(origin, STANDING_STILL, 1)).toBe(origin);
});

test("真上と真下の手前で止まり、裏返らない", () => {
  expect(look(origin, 0, 10).pitch).toBeLessThan(Math.PI / 2);
  expect(look(origin, 0, -10).pitch).toBeGreaterThan(-Math.PI / 2);
});

test("キーとスティックを一緒に使っても、歩く速さは変わらない", () => {
  const once = walk(origin, { forward: 1, right: 0, turn: 0 }, 1);
  const both = combineInputs([{ forward: 1 }, { forward: 1 }]);
  expect(distance(walk(origin, both, 1))).toBeCloseTo(distance(once));
});

test("走ると、前へ進むときだけ速くなる", () => {
  const run = (input: { forward: number; right: number }) => {
    const walked = walk(origin, { ...input, turn: 0 }, 1);
    const ran = walk(origin, { ...input, turn: 0, isRunning: true }, 1);
    return { walked, ran };
  };

  const ahead = run({ forward: 1, right: 0 });
  expect(distance(ahead.ran)).toBeGreaterThan(distance(ahead.walked));
  const back = run({ forward: -1, right: 0 });
  expect(back.ran).toEqual(back.walked);
  const aside = run({ forward: 0, right: 1 });
  expect(aside.ran).toEqual(aside.walked);
  // 斜めでは、前へ進む分だけが速くなる
  const diagonal = run({ forward: 1, right: 1 });
  expect(diagonal.ran.x).toBeCloseTo(diagonal.walked.x);
  expect(diagonal.ran.z).toBeLessThan(diagonal.walked.z);
});
