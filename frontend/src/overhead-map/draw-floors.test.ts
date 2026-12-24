import type { PackedSplats } from "@sparkjsdev/spark";
import { Color, Quaternion, Vector3 } from "three";
import { expect, test } from "vitest";
import { drawFloors, type FloorPicture } from "./draw-floors";

interface Splat {
  at: [x: number, y: number, z: number];
  color?: string;
  opacity?: number;
}

function houseOf(splats: Splat[]) {
  return {
    forEachSplat(callback: (...splat: unknown[]) => void) {
      for (const [index, splat] of splats.entries()) {
        const { at, color = "white", opacity = 1 } = splat;
        const size = new Vector3(0.01, 0.01, 0.01);
        callback(
          index,
          new Vector3(...at),
          size,
          new Quaternion(),
          opacity,
          new Color(color),
        );
      }
    },
  } as unknown as PackedSplats;
}

/** 家の座標の x と z にある画素。 */
function pixelAt(
  { area, columns, rows, pixels }: FloorPicture,
  x: number,
  z: number,
) {
  const column = Math.floor(((x - area.left) / area.width) * columns);
  const row = Math.floor(((z - area.top) / area.height) * rows);
  const start = (row * columns + column) * 4;
  return [...pixels.slice(start, start + 4)];
}

const wall: Splat = { at: [0, 1, 0], color: "#ff0000" };

test("床の高さごとに、その階の粒だけを、同じ範囲に描く", () => {
  const upstairs: Splat = { at: [2, 4, 3], color: "#0000ff" };
  const [first, second] = drawFloors(houseOf([wall, upstairs]), [0, 3]);

  expect(first.area).toEqual(second.area);
  expect(pixelAt(first, 0, 0)).toEqual([255, 0, 0, 255]);
  expect(pixelAt(first, 2, 3)[3]).toBe(0);
  expect(pixelAt(second, 2, 3)).toEqual([0, 0, 255, 255]);
});

test("床と天井の粒と、薄い粒は描かない", () => {
  const house = houseOf([
    wall,
    { at: [1, 0, 0] },
    { at: [2, 2.4, 0] },
    { at: [3, 1, 0], opacity: 0.1 },
    { at: [4, 1, 0] },
  ]);
  const [floor] = drawFloors(house, [0]);

  expect(pixelAt(floor, 4, 0)[3]).toBe(255);
  for (const x of [1, 2, 3]) expect(pixelAt(floor, x, 0)[3]).toBe(0);
});

test("家から離れて散った粒は、図の外に出す", () => {
  const walls = Array.from({ length: 1000 }, (_, i) => ({
    at: [i / 100, 1, i / 100] as Splat["at"],
  }));
  const [floor] = drawFloors(houseOf([...walls, { at: [500, 1, 0] }]), [0]);

  expect(floor.area.width).toBeLessThan(12);
});

test("描く粒が無ければ、図も無い", () => {
  expect(drawFloors(houseOf([]), [0])).toEqual([]);
});
