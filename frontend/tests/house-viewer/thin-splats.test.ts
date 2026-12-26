import { PackedSplats, unpackSplat } from "@sparkjsdev/spark";
import { Color, Quaternion, Vector3 } from "three";
import { expect, test } from "vitest";
import { thinSplats } from "../../src/house-viewer/thin-splats";

interface Splat {
  /** 広さ（メートル）。厚みは 1 mm */
  size?: number;
  opacity?: number;
}

/** 1 m おきに一列に並べた粒。 */
function lineUp(splats: Splat[]) {
  const packed = new PackedSplats({ maxSplats: splats.length });
  splats.forEach(({ size = 0.01, opacity = 0.9 }, i) => {
    packed.pushSplat(
      new Vector3(i, 0, 0),
      new Vector3(size, 0.001, size),
      new Quaternion(),
      opacity,
      new Color(i / splats.length, 0, 0),
    );
  });
  return packed;
}

function read(splats: PackedSplats, index: number) {
  const { center, scales } = unpackSplat(
    splats.packedArray as Uint32Array,
    index,
    splats.splatEncoding,
  );
  return { x: center.x, scales: scales.toArray() };
}

/** 残った粒の、もとの番号。 */
const keptSplats = (splats: PackedSplats) =>
  Array.from({ length: splats.numSplats }, (_, i) => read(splats, i).x);

test("上限を超えない家は、全部を残す。片付けても、もとの粒は残る", () => {
  const all = lineUp(Array(100).fill({}));
  all.ensureSplatsSh(1, 100);

  const { splats, findKept } = thinSplats(all, 100);

  expect(keptSplats(splats)).toEqual(keptSplats(all));
  expect(splats.getNumSh()).toBe(1);
  expect(findKept([3, 98])).toEqual([3, 98]);

  splats.dispose();
  expect(read(all, 3).x).toBe(3);
  expect(all.getNumSh()).toBe(1);
});

test("同じような粒なら、どの場所からも同じ割合で残し、面積を捨てた分だけ広げる", () => {
  const { splats } = thinSplats(lineUp(Array(1000).fill({})), 500);

  const kept = keptSplats(splats);
  expect(kept).toHaveLength(500);
  for (const from of [0, 250, 500, 750]) {
    const inQuarter = kept.filter((x) => x >= from && x < from + 250);
    expect(Math.abs(inQuarter.length - 125)).toBeLessThanOrEqual(1);
  }
  const [width, thickness, depth] = read(splats, 0).scales;
  expect((width * depth) / 0.01 ** 2).toBeGreaterThan(1.8);
  expect((width * depth) / 0.01 ** 2).toBeLessThan(2.3);
  expect(thickness).toBeCloseTo(0.001, 4);
});

test("広い粒と濃い粒ほど残し、小さい粒も残す", () => {
  const all = lineUp(
    Array.from({ length: 900 }, (_, i) => {
      if (i < 300) return { size: 0.05 };
      if (i < 600) return { size: 0.01 };
      return { size: 0.01, opacity: 0.1 };
    }),
  );

  const kept = keptSplats(thinSplats(all, 300).splats);

  const large = kept.filter((x) => x < 300).length;
  const small = kept.filter((x) => x >= 300 && x < 600).length;
  const faint = kept.filter((x) => x >= 600).length;
  expect(large).toBeGreaterThan(2 * small);
  expect(small).toBeGreaterThan(2 * faint);
  expect(faint).toBeGreaterThan(0);
});

test("必ず残す粒は、広げない", () => {
  const all = lineUp([{ size: 1 }, ...Array(99).fill({})]);

  const { splats } = thinSplats(all, 10);

  expect(read(splats, 0).x).toBe(0);
  expect(read(splats, 0).scales[0]).toBeCloseTo(1, 1);
});

test("向きで変わる色も、残した粒のものを写す", () => {
  const all = lineUp(Array(100).fill({}));
  const colors = all.ensureSplatsSh(1, 100);
  for (let i = 0; i < 200; i += 1) colors[i] = i;

  const { splats } = thinSplats(all, 50);

  const kept = keptSplats(splats);
  expect(splats.getNumSh()).toBe(1);
  expect([...(splats.extra.sh1 as Uint32Array).slice(0, 100)]).toEqual(
    kept.flatMap((original) => [original * 2, original * 2 + 1]),
  );
});

test("もとの番号で選んだ粒のうち、残したものを見つける", () => {
  const { splats, findKept } = thinSplats(lineUp(Array(100).fill({})), 50);

  const chosen = Array.from({ length: 20 }, (_, i) => i + 40);
  const found = findKept(chosen);

  expect(found.length).toBeGreaterThanOrEqual(9);
  expect(found.map((index) => read(splats, index).x)).toEqual(
    keptSplats(splats).filter((x) => chosen.includes(x)),
  );
});
