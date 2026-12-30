import { fromHalf, type PackedSplats, unpackSplat } from "@sparkjsdev/spark";
import { Vector3 } from "three";

/** 粒の中心から、標準偏差の何倍まで見えるとみなすか */
const REACH = 2.5;
/** 光線がここまで隠れた所を、表面とみなす */
const HIDDEN = 0.5;

/** 中心の座標は 16 ビットの小数で入っている。1 つずつ計算すると遅いので、全部の値を先に求めておく */
export const COORDINATES = Float32Array.from({ length: 0x10000 }, (_, half) =>
  fromHalf(half),
);

type Hit = { splat: number; distance: number; opacity: number };

/** 光線を遮った粒の番号と、遮った量。全部の粒で隠しきると、量の合計が 1 */
export type CoveringSplat = [splat: number, amount: number];

interface Surface {
  point: Vector3;
  /** 表面までの間に、光線を遮った粒 */
  splats: CoveringSplat[];
}

/**
 * origin から directions のそれぞれへ向かう光線の先に、見えている表面。
 * 先に並べた光線を優先し、どの光線も、どこまで行っても隠れなければ null。
 */
export function findVisibleSurface(
  splats: PackedSplats,
  origin: Vector3,
  directions: Vector3[],
): Surface | null {
  const hits = findHits(splats, origin, directions);
  for (const [index, direction] of directions.entries()) {
    const hidden = hideRay(hits[index]);
    if (!hidden) continue;
    return {
      point: origin.clone().addScaledVector(direction, hidden.distance),
      splats: hidden.splats,
    };
  }
  return null;
}

/** 光線ごとの、光線が通る粒。粒の数が多いので、何本あっても、粒を順に見るのは 1 度で済ませる。 */
function findHits(
  { packedArray, numSplats, splatEncoding }: PackedSplats,
  origin: Vector3,
  directions: Vector3[],
): Hit[][] {
  const hits: Hit[][] = directions.map(() => []);
  if (!packedArray) return hits;

  const reaches = reachesBySize(splatEncoding);
  const toCenter = new Vector3();
  for (let splat = 0; splat < numSplats; splat++) {
    // 家には数百万の粒があり、ほとんどは光線から遠い。離れた粒は、中身をすべて取り出す前に除く
    const xy = packedArray[splat * 4 + 1];
    const x = COORDINATES[xy & 0xffff] - origin.x;
    const y = COORDINATES[xy >>> 16] - origin.y;
    const z = COORDINATES[packedArray[splat * 4 + 2] & 0xffff] - origin.z;
    const lengthSq = x * x + y * y + z * z;
    const sizes = packedArray[splat * 4 + 3];

    for (let i = 0; i < directions.length; i++) {
      const direction = directions[i];
      const along = x * direction.x + y * direction.y + z * direction.z;
      if (along <= 0) continue;
      const reach = Math.max(
        reaches[sizes & 0xff],
        reaches[(sizes >>> 8) & 0xff],
        reaches[(sizes >>> 16) & 0xff],
      );
      if (lengthSq - along * along > reach * reach) continue;
      const hit = hitSplat(
        unpackSplat(packedArray, splat, splatEncoding),
        toCenter.set(x, y, z),
        direction,
      );
      if (hit) hits[i].push({ splat, ...hit });
    }
  }
  return hits;
}

/** 光線が粒の中心に一番近づく所までの距離と、そこでの濃さ。粒を通らなければ null。 */
function hitSplat(
  { scales, quaternion, opacity }: ReturnType<typeof unpackSplat>,
  toCenter: Vector3,
  direction: Vector3,
): Omit<Hit, "splat"> | null {
  // 粒が半径 1 の球になる座標で求める
  const rotation = quaternion.clone().conjugate();
  const center = toCenter.clone().applyQuaternion(rotation).divide(scales);
  const ahead = direction.clone().applyQuaternion(rotation).divide(scales);
  const distance = center.dot(ahead) / ahead.lengthSq();
  const offset = center.addScaledVector(ahead, -distance).lengthSq();
  if (distance <= 0 || offset > REACH * REACH) return null;
  return { distance, opacity: opacity * Math.exp(-offset / 2) };
}

/**
 * 半分まで隠れた所までの距離と、そこまでに遮った粒。どこまで行っても隠れなければ null。
 * 1 粒ずつは透けているので、描くときと同じように、手前から不透明度を重ねて決める。
 */
function hideRay(
  hits: Hit[],
): { distance: number; splats: CoveringSplat[] } | null {
  hits.sort((a, b) => a.distance - b.distance);
  const splats: CoveringSplat[] = [];
  let seen = 1;
  for (const { splat, distance, opacity } of hits) {
    const amount = seen * Math.min(opacity, 1);
    splats.push([splat, amount]);
    seen -= amount;
    if (seen <= 1 - HIDDEN) return { distance, splats };
  }
  return null;
}

/** 粒の大きさは 1 バイトで入っている。その値ごとの、中心から見える所までの長さ。 */
function reachesBySize(encoding: PackedSplats["splatEncoding"]): Float64Array {
  return Float64Array.from({ length: 0x100 }, (_, size) => {
    const splat = Uint32Array.of(0, 0, 0, size);
    return REACH * unpackSplat(splat, 0, encoding).scales.x;
  });
}
