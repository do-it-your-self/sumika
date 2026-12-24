import { type PackedSplats, unpackSplat, utils } from "@sparkjsdev/spark";
import type { Color } from "three";

/** 元の色へ重ねる濃さ。物の形や模様が分かるように、元の色も残す */
const TINT_STRENGTH = 0.6;

/** 粒の色に tint を重ねる。返した関数で、元の色に戻す。 */
export function tintSplats(
  packedSplats: PackedSplats,
  splats: number[],
  tint: Color,
): () => void {
  const { packedArray, splatEncoding } = packedSplats;
  if (!packedArray) return () => {};

  // 1 粒は 4 つの数で、1 つ目が色と濃さ
  const originals = splats.map((splat) => packedArray[splat * 4]);
  for (const splat of splats) {
    const { color } = unpackSplat(packedArray, splat, splatEncoding);
    const { r, g, b } = color.lerp(tint, TINT_STRENGTH);
    utils.setPackedSplatRgb(packedArray, splat, r, g, b, splatEncoding);
  }
  packedSplats.needsUpdate = true;

  return () => {
    splats.forEach((splat, i) => {
      packedArray[splat * 4] = originals[i];
    });
    packedSplats.needsUpdate = true;
  };
}
