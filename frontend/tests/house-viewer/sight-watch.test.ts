import { beforeEach, expect, test, vi } from "vitest";
import { SightWatch } from "../../src/house-viewer/sight-watch";
import type { HousePoint } from "../../src/house-viewer/splat-scene";

const A: HousePoint = [1, 0, 0];
const B: HousePoint = [2, 0, 0];
const HERE = { x: 0, y: 0, z: 0 };
const THERE = { x: 0, y: 0, z: 1 };

let checked: HousePoint[];
let look: () => Promise<boolean>;
let watch: SightWatch;
let now = 0;

beforeEach(() => {
  checked = [];
  look = async () => true;
  watch = new SightWatch((point) => {
    checked.push(point);
    return look();
  });
});

/** milliseconds 後に、eye の位置で描き直す。 */
async function frame(eye: typeof HERE, milliseconds: number) {
  now += milliseconds;
  watch.update(eye, now);
  // 調べ終わるのを待つ
  await new Promise((resolve) => setTimeout(resolve));
}

/** 1 秒ごとに、eye の位置から times 回、調べる機会を作る。 */
async function pass(eye: typeof HERE, times: number) {
  for (let i = 0; i < times; i += 1) {
    await frame(eye, 1000);
  }
}

test("1 点ずつ順に調べ、動くまでは調べ直さない", async () => {
  const onChange = vi.fn();
  watch.add(A, () => true, onChange);
  watch.add(B, () => true, onChange);

  await pass(HERE, 4);
  expect(checked).toEqual([A, B]);
  expect(onChange).toHaveBeenCalledTimes(2);

  look = async () => false;
  await pass(THERE, 4);
  expect(checked).toEqual([A, B, A, B]);
  expect(onChange).toHaveBeenLastCalledWith(false);
});

test("動き続けていても、間を空けて調べる", async () => {
  watch.add(A, () => true, vi.fn());

  for (let count = 0; count < 60; count += 1) {
    await frame({ x: 0, y: 0, z: count }, 1000 / 60);
  }
  expect(checked.length).toBeGreaterThan(5);
  expect(checked.length).toBeLessThanOrEqual(10);
});

test("調べなくてよい点と、やめた点は調べない", async () => {
  watch.add(A, () => false, vi.fn());
  const stop = watch.add(B, () => true, vi.fn());
  stop();

  await pass(HERE, 2);
  expect(checked).toEqual([]);
});

test("調べられなかった点は、もう一度調べる", async () => {
  const onChange = vi.fn();
  look = async () => {
    throw new Error("GPU がリセットされました");
  };
  watch.add(A, () => true, onChange);
  await pass(HERE, 1);
  expect(onChange).not.toHaveBeenCalled();

  look = async () => true;
  await pass(HERE, 1);
  expect(onChange).toHaveBeenCalledWith(true);
});
