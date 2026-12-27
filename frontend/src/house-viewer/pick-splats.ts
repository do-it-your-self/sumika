import { DataUtils } from "three";
import type { ViewRange } from "./view-range";

/**
 * まとめて調べる粒の数は、2 の何乗か。家のファイルでは近くの粒が続けて並ぶので、
 * 続き番号の粒をまとめて調べても、余分に選ぶ粒は少ない
 */
const GROUP_BITS = 8;
const GROUP_SIZE = 2 ** GROUP_BITS;

/** 続き番号の粒の中心を囲む箱。 */
export interface Box {
  min: number[];
  max: number[];
}

/** 粒を番号順にまとめて、それぞれの中心を囲む箱を求める。 */
export function boxSplats(packedArray: Uint32Array, splatCount: number): Box[] {
  const boxes: Box[] = [];
  for (let splat = 0; splat < splatCount; splat += 1) {
    if (splat % GROUP_SIZE === 0) {
      boxes.push({
        min: [Infinity, Infinity, Infinity],
        max: [-Infinity, -Infinity, -Infinity],
      });
    }
    // 1 粒は 4 つの数で、2 つ目と 3 つ目に、中心が半分の精度の小数で入っている
    const xy = packedArray[splat * 4 + 1];
    const z = packedArray[splat * 4 + 2];
    const { min, max } = boxes[boxes.length - 1];
    [xy & 0xffff, xy >>> 16, z & 0xffff].forEach((half, axis) => {
      const value = DataUtils.fromHalfFloat(half);
      min[axis] = Math.min(min[axis], value);
      max[axis] = Math.max(max[axis], value);
    });
  }
  return boxes;
}

/** order に並んだ番号の粒から、箱が range にかかる粒を、順番のまま選ぶ。 */
export function pickSplats(
  order: Uint32Array,
  boxes: Box[],
  range: ViewRange,
): Uint32Array {
  // 数百万粒を 1 つずつ調べるので、分かれ道を作らず、選ぶなら 1 を足して進める
  const steps = Uint8Array.from(boxes, (box) => Number(touches(box, range)));
  const picked = new Uint32Array(order.length);
  let count = 0;
  for (let i = 0; i < order.length; i += 1) {
    picked[count] = order[i];
    count += steps[order[i] >> GROUP_BITS];
  }
  return picked.slice(0, count);
}

function touches({ min, max }: Box, { apex, normals }: ViewRange): boolean {
  return normals.every((normal) => {
    // 面の内側へ一番入り込んだ角が外なら、箱はすっかり外にある
    const x = Math.max(normal.x * min[0], normal.x * max[0]);
    const y = Math.max(normal.y * min[1], normal.y * max[1]);
    const z = Math.max(normal.z * min[2], normal.z * max[2]);
    const { x: ax, y: ay, z: az } = apex;
    return x + y + z >= normal.x * ax + normal.y * ay + normal.z * az;
  });
}
