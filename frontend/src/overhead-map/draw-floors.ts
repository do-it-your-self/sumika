import { type PackedSplats, unpackSplat } from "@sparkjsdev/spark";
import type { Color, Vector3 } from "three";

/** 1 m を何画素で描くか */
const PIXELS_PER_METER = 30;
/** 床から数えて、この高さの間にある粒だけを描く（メートル）。床と天井の粒が、壁や家具を隠すため */
const LOWEST = 0.25;
const HIGHEST = 1.9;
/** これより薄い粒は、もやとみなして描かない */
export const MIN_OPACITY = 0.3;
/** 1 m 四方の粒の数が、一番多い所のこの割合より少なければ、家から離れて散った粒とみなす */
const CROWDED_SHARE = 0.1;
/** 図の端と、家の間に空ける長さ（メートル） */
const MARGIN = 0.5;
/** 続けて読む粒の数。多いほど、その間、画面が止まる */
const SPLATS_AT_ONCE = 50_000;

/** 図に描く範囲。長さはメートルで、家の座標の x と z。 */
export interface MapArea {
  left: number;
  top: number;
  width: number;
  height: number;
}

/** 上から見た家の図。右が x、下が z の大きくなる向き。 */
export interface MapPicture {
  area: MapArea;
  /** 横と縦の画素数 */
  columns: number;
  rows: number;
  /** 画素ごとの赤、緑、青、濃さ */
  pixels: Uint8ClampedArray<ArrayBuffer>;
}

/** 上から見た、1 つの階の図。 */
export interface FloorPicture extends MapPicture {
  floorHeight: number;
}

/** 床の高さ（家の座標の y）ごとに、その階を真上から見た図を描く。どの図も、同じ範囲を同じ大きさで描く。 */
export async function drawFloors(
  splats: PackedSplats,
  floorHeights: number[],
): Promise<FloorPicture[]> {
  const area = await findArea(splats, (y) =>
    floorHeights.some((height) => isInFloor(y, height)),
  );
  if (!area) return [];
  const columns = Math.ceil(area.width * PIXELS_PER_METER);
  const rows = Math.ceil(area.height * PIXELS_PER_METER);
  // 画素ごとの、赤、緑、青の合計と、粒の数
  const sums = floorHeights.map(() => new Float32Array(columns * rows * 4));

  await readSplats(splats, (center, opacity, color) => {
    if (opacity < MIN_OPACITY) return;
    const column = Math.floor((center.x - area.left) * PIXELS_PER_METER);
    const row = Math.floor((center.z - area.top) * PIXELS_PER_METER);
    if (column < 0 || column >= columns || row < 0 || row >= rows) return;
    const at = (row * columns + column) * 4;
    floorHeights.forEach((floorHeight, floor) => {
      if (!isInFloor(center.y, floorHeight)) return;
      const sum = sums[floor];
      sum[at] += color.r;
      sum[at + 1] += color.g;
      sum[at + 2] += color.b;
      sum[at + 3] += 1;
    });
  });

  return floorHeights.map((floorHeight, floor) => ({
    floorHeight,
    area,
    columns,
    rows,
    pixels: paint(sums[floor]),
  }));
}

/** すべての粒を読む。間に、画面を動かす時間を空ける。 */
export async function readSplats(
  { packedArray, numSplats, splatEncoding }: PackedSplats,
  read: (center: Vector3, opacity: number, color: Color) => void,
) {
  if (!packedArray) return;
  for (let index = 0; index < numSplats; index += 1) {
    if (index % SPLATS_AT_ONCE === 0) {
      await new Promise((resolve) => setTimeout(resolve));
    }
    const splat = unpackSplat(packedArray, index, splatEncoding);
    read(splat.center, splat.opacity, splat.color);
  }
}

function isInFloor(y: number, floorHeight: number): boolean {
  return y >= floorHeight + LOWEST && y <= floorHeight + HIGHEST;
}

/** 図に描く高さの粒が、集まっている範囲。粒が無ければ null。 */
export async function findArea(
  splats: PackedSplats,
  isShown: (y: number) => boolean,
  crowdedShare = CROWDED_SHARE,
): Promise<MapArea | null> {
  const blocks = new Map<string, { x: number; z: number; count: number }>();
  await readSplats(splats, (center, opacity) => {
    if (opacity < MIN_OPACITY) return;
    if (!isShown(center.y)) return;
    const x = Math.floor(center.x);
    const z = Math.floor(center.z);
    const key = `${x},${z}`;
    const block = blocks.get(key) ?? { x, z, count: 0 };
    block.count += 1;
    blocks.set(key, block);
  });
  if (blocks.size === 0) return null;

  const all = [...blocks.values()];
  const most = Math.max(...all.map(({ count }) => count));
  const crowded = all.filter(({ count }) => count >= most * crowdedShare);
  const xs = crowded.map(({ x }) => x);
  const zs = crowded.map(({ z }) => z);
  const left = Math.min(...xs) - MARGIN;
  const top = Math.min(...zs) - MARGIN;
  return {
    left,
    top,
    width: Math.max(...xs) + 1 + MARGIN - left,
    height: Math.max(...zs) + 1 + MARGIN - top,
  };
}

/** 粒の平均の色で塗る。壁のように縦に粒が重なる所ほど、濃くする。 */
export function paint(sums: Float32Array): Uint8ClampedArray<ArrayBuffer> {
  const pixels = new Uint8ClampedArray(sums.length);
  const counts = sums.filter((sum, at) => at % 4 === 3 && sum > 0).sort();
  // 1 か所だけ粒が多い所に合わせると、ほかが薄くなりすぎる
  const many = counts[Math.floor(counts.length * 0.95)];
  for (let at = 0; at < sums.length; at += 4) {
    const count = sums[at + 3];
    if (count === 0) continue;
    for (const channel of [0, 1, 2]) {
      pixels[at + channel] = (sums[at + channel] / count) * 255;
    }
    pixels[at + 3] = (Math.log1p(count) / Math.log1p(many)) * 255;
  }
  return pixels;
}
