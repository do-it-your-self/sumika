import { PackedSplats, unpackSplat } from "@sparkjsdev/spark";
import { Color, Quaternion, Vector3 } from "three";
import { expect, test } from "vitest";
import { tintSplats } from "../../src/house-viewer/tint-splats";

test("選んだ粒だけに色を重ね、元の色に戻せる", () => {
  const packedSplats = new PackedSplats({ maxSplats: 2 });
  for (let i = 0; i < 2; i += 1) {
    packedSplats.pushSplat(
      new Vector3(i, 0, 0),
      new Vector3(1, 1, 1),
      new Quaternion(),
      0.5,
      new Color(0, 0, 0),
    );
  }
  const packed = packedSplats.packedArray as Uint32Array;
  const before = [...packed];

  const restore = tintSplats(packedSplats, [1], new Color(1, 0, 0));

  const { color, opacity } = unpackSplat(packed, 1);
  expect(color.r).toBeGreaterThan(0.5);
  expect(color.g).toBe(0);
  expect(opacity).toBeCloseTo(0.5, 2);
  expect([...packed.slice(0, 4)]).toEqual(before.slice(0, 4));

  restore();
  expect([...packed]).toEqual(before);
});
