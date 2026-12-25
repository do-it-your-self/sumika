import { expect, test } from "vitest";
import { Walker } from "../../src/ground/walker";
import {
  STANDING_STILL,
  type Viewpoint,
} from "../../src/house-viewer/viewpoint";

const START: Viewpoint = { x: 0, y: 1.3, z: 0, yaw: 0, pitch: 0 };
const EYE = 1.3;
const FORWARD = { ...STANDING_STILL, forward: 1 };

/** z だけで高さの決まる面。前へ歩くと、z は小さくなる。surfacesAt は、その場所の面の高さ。 */
function groundOf(surfacesAt: (z: number) => number[]) {
  return {
    findGround: (_x: number, z: number, bottom: number, top: number) => {
      const found = surfacesAt(z).filter((y) => y >= bottom && y <= top);
      if (found.length === 0) return null;
      return Math.max(...found);
    },
  };
}

function walkTo(walker: Walker, from: Viewpoint, z: number, eye = EYE) {
  let now = from;
  while (now.z > z) now = walker.step(now, FORWARD, 1 / 60, eye);
  return rest(walker, now, eye);
}

/** 止まって、目の高さが落ち着くまで待つ。 */
function rest(walker: Walker, from: Viewpoint, eye = EYE) {
  let now = from;
  for (let i = 0; i < 120; i += 1) {
    now = walker.step(now, STANDING_STILL, 1 / 60, eye);
  }
  return now;
}

test("階段を上がり、上の床に立つ", () => {
  // 25 cm 進むごとに 20 cm 上がる、10 段の階段
  const stairs = groundOf((z) => [
    0.2 * Math.max(0, Math.min(10, Math.ceil((-z - 1) / 0.25))),
  ]);
  const walker = new Walker({ ground: stairs });

  expect(walkTo(walker, START, -5).y).toBeCloseTo(2 + EYE);
});

test("踏み出せない高さの物は、登らずに通り抜ける", () => {
  const surfaces = (z: number) => {
    if (z < -1 && z > -2) return [0, 0.7];
    return [0];
  };
  const walker = new Walker({ ground: groundOf(surfaces) });

  expect(walkTo(walker, START, -1.5).y).toBeCloseTo(EYE);
});

test("段を下りるときは、目の高さが滑らかに下がる", () => {
  const ground = groundOf((z) => {
    if (z > -1) return [0];
    return [-0.7];
  });
  const walker = new Walker({ ground });
  let now: Viewpoint = START;
  while (now.z > -2) {
    const next = walker.step(now, FORWARD, 1 / 60, EYE);
    expect(now.y - next.y).toBeLessThan(0.1);
    now = next;
  }
  expect(rest(walker, now).y).toBeCloseTo(EYE - 0.7);
});

test("狭い穴は同じ高さのまま渡り、広く床が無ければ、下の面へ下りる", () => {
  const narrow = groundOf((z) => {
    if (z < -1 && z > -1.4) return [-2.9];
    return [0, -2.9];
  });
  const across = new Walker({ ground: narrow });
  expect(walkTo(across, START, -1.3).y).toBeCloseTo(EYE);
  expect(walkTo(across, { ...START, z: -0.1 }, -3).y).toBeCloseTo(EYE);

  const wide = groundOf((z) => {
    if (z < -1) return [-2.9];
    return [0, -2.9];
  });
  const falling = new Walker({ ground: wide });
  expect(walkTo(falling, START, -2).y).toBeCloseTo(EYE - 2.9);
});

test("面がどこにも無ければ、同じ高さのまま進む", () => {
  const walker = new Walker({ ground: groundOf(() => []) });

  expect(walkTo(walker, START, -5).y).toBeCloseTo(EYE);
});

test("立たせた場所では、歩く前から面に立つ", () => {
  const walker = new Walker({ ground: groundOf(() => [-1]) });
  walker.stand(START, EYE);

  const settled = rest(walker, START);
  expect(settled.y).toBeCloseTo(EYE - 1);
  // 動かない間は同じ視点を返し、画面を描き直させない
  expect(walker.step(settled, STANDING_STILL, 1 / 60, EYE)).toBe(settled);
});

test("移った先では、歩き始めるまで、その高さのまま見せる", () => {
  const walker = new Walker({ ground: groundOf(() => [0]) });
  const photo = { ...START, y: 1.7 };

  const turned = walker.step(
    photo,
    { ...STANDING_STILL, turn: 1 },
    1 / 60,
    0.6,
  );
  expect(turned.y).toBe(1.7);
  expect(rest(walker, turned, 0.6)).toBe(turned);
  expect(walkTo(walker, turned, -0.5, 0.6).y).toBeCloseTo(0.6);
});

test("歩ける範囲があれば、その床に近い面にだけ立つ", () => {
  const ground = groundOf((z) => {
    // 床が 15 cm 低い所と、床の粒が抜けて、下の階が見える所
    if (z < -1 && z > -2) return [-0.15];
    if (z < -3) return [-2.9];
    return [0];
  });
  const walker = new Walker({
    ground,
    keepInside: (_from, walked) => ({
      ...walked,
      y: EYE,
      z: Math.max(-5, walked.z),
    }),
  });

  const low = walkTo(walker, START, -1.5);
  expect(low.y).toBeCloseTo(EYE - 0.15);
  const missing = walkTo(walker, low, -4.99);
  expect(missing.y).toBeCloseTo(EYE);
  expect(walker.step(missing, FORWARD, 1, EYE).z).toBe(-5);
});
