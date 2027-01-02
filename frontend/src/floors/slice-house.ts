import type { PackedSplats } from "@sparkjsdev/spark";
import {
  findArea,
  type MapPicture,
  MIN_OPACITY,
  paint,
  readSplats,
} from "../overhead-map/draw-floors";

/** 断面の高さを動かす刻み（メートル） */
export const SLICE_STEP = 0.05;
/** 1 m を何画素で描くか。断面の粒は少ないので、大きい画素で、床や壁をつなげて見せる */
const PIXELS_PER_METER = 15;
/** 断面では庭の地面も描けるので、上から見た図より、粒の多い所だけを家とみなす */
const CROWDED_SHARE = 0.25;
/** 断面に描く粒の、選んだ高さから上下への幅（刻みの数） */
const REACH = 1;
/** 粒の数を低い順に数えて、両端のこの割合は、家から離れて散った粒とみなす */
const SCATTERED_SHARE = 0.005;

/** 家を水平に切った断面。高さは、家の座標の y（メートル）。 */
export interface HouseSlices {
  lowest: number;
  highest: number;
  draw: (height: number) => MapPicture;
}

/** 家の粒を高さの順に並べておき、どの高さの断面もすぐに描けるようにする。粒が無ければ null。 */
export async function sliceHouse(
  splats: PackedSplats,
): Promise<HouseSlices | null> {
  const range = await findHeightRange(splats);
  if (!range) return null;
  const [lowest, highest] = range;
  const area = await findArea(
    splats,
    (y) => y >= lowest && y <= highest,
    CROWDED_SHARE,
  );
  if (!area) return null;
  const columns = Math.ceil(area.width * PIXELS_PER_METER);
  const rows = Math.ceil(area.height * PIXELS_PER_METER);
  const layerOf = (y: number) => Math.round((y - lowest) / SLICE_STEP);
  /** 刻みごとの、粒の画素の番号、赤、緑、青 */
  const layers: number[][] = Array.from(
    { length: layerOf(highest) + 1 },
    () => [],
  );

  await readSplats(splats, (center, opacity, color) => {
    if (opacity < MIN_OPACITY) return;
    const column = Math.floor((center.x - area.left) * PIXELS_PER_METER);
    const row = Math.floor((center.z - area.top) * PIXELS_PER_METER);
    if (column < 0 || column >= columns || row < 0 || row >= rows) return;
    layers[layerOf(center.y)]?.push(
      row * columns + column,
      color.r,
      color.g,
      color.b,
    );
  });

  return {
    lowest,
    highest,
    draw: (height) => {
      const sums = new Float32Array(columns * rows * 4);
      const middle = layerOf(height);
      for (const layer of layers.slice(
        Math.max(0, middle - REACH),
        middle + REACH + 1,
      )) {
        for (let index = 0; index < layer.length; index += 4) {
          const at = layer[index] * 4;
          sums[at] += layer[index + 1];
          sums[at + 1] += layer[index + 2];
          sums[at + 2] += layer[index + 3];
          sums[at + 3] += 1;
        }
      }
      return { area, columns, rows, pixels: paint(sums) };
    },
  };
}

/** 家のある高さの、一番下と一番上。粒が無ければ null。 */
async function findHeightRange(
  splats: PackedSplats,
): Promise<[number, number] | null> {
  const heights: number[] = [];
  await readSplats(splats, (center, opacity) => {
    if (opacity >= MIN_OPACITY) heights.push(center.y);
  });
  if (heights.length === 0) return null;
  const sorted = Float32Array.from(heights).sort();
  const scattered = Math.floor(sorted.length * SCATTERED_SHARE);
  return [
    Math.floor(sorted[scattered] / SLICE_STEP) * SLICE_STEP,
    Math.ceil(sorted[sorted.length - 1 - scattered] / SLICE_STEP) * SLICE_STEP,
  ];
}
