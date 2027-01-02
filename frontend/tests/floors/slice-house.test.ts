import { PackedSplats } from "@sparkjsdev/spark";
import { Color, Quaternion, Vector3 } from "three";
import { expect, test } from "vitest";
import { sliceHouse } from "../../src/floors/slice-house";
import type { MapPicture } from "../../src/overhead-map/draw-floors";

function houseOf(splats: { at: [number, number, number]; color: string }[]) {
  const house = new PackedSplats({ maxSplats: splats.length });
  for (const { at, color } of splats) {
    house.pushSplat(
      new Vector3(...at),
      new Vector3(0.01, 0.01, 0.01),
      new Quaternion(),
      1,
      new Color(color),
    );
  }
  return house;
}

/** 家の座標の x と z にある画素。 */
function pixelAt({ area, columns, pixels }: MapPicture, x: number, z: number) {
  const column = Math.floor((x - area.left) * (columns / area.width));
  const row = Math.floor((z - area.top) * (columns / area.width));
  const start = (row * columns + column) * 4;
  return [...pixels.slice(start, start + 4)];
}

test("選んだ高さの近くにある粒だけを描く", async () => {
  const slices = await sliceHouse(
    houseOf([
      { at: [0.5, 0, 0.5], color: "#ff0000" },
      { at: [2.5, 3, 0.5], color: "#0000ff" },
    ]),
  );
  if (!slices) throw new Error("断面がありません");

  expect(slices.lowest).toBeLessThanOrEqual(0);
  expect(slices.highest).toBeGreaterThanOrEqual(3);
  const ground = slices.draw(0);
  expect(pixelAt(ground, 0.5, 0.5)).toEqual([255, 0, 0, 255]);
  expect(pixelAt(ground, 2.5, 0.5)[3]).toBe(0);
  const upstairs = slices.draw(3);
  expect(pixelAt(upstairs, 0.5, 0.5)[3]).toBe(0);
  expect(pixelAt(upstairs, 2.5, 0.5)).toEqual([0, 0, 255, 255]);
  expect(Math.max(...slices.draw(1.5).pixels)).toBe(0);
});

test("粒が無ければ、断面も無い", async () => {
  expect(await sliceHouse(houseOf([]))).toBeNull();
});
