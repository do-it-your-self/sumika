import type { PackedSplats } from "@sparkjsdev/spark";
import { DataUtils } from "three";

/** 粒を数える升の、1 辺の長さ（メートル） */
const CELL = 0.05;
/** 升をまとめた区画の、1 辺の升の数。粒のある区画だけを持つ */
const BLOCK = 8;
/** 区画の番号に使う、1 つの向きの数。家の座標の 0 が、その真ん中になる */
const BLOCKS = 2 ** 11;
/** これより薄い粒は、もやとみなす（255 段階） */
const MIN_OPACITY = 77;
/** 足もとの広さ。真ん中の升から、前後左右に何升までか */
const FOOT = 2;
/** 足もとの、同じ高さの升にある粒がこれより少なければ、面とみなさない */
const MIN_SPLATS = 4;
/** 面の厚みとみなす升の数 */
const THICKNESS = 3;
/** 面の上に、粒の無い所がこれだけ要る（升の数）。壁を、段の積み重ねとして登らないようにする */
const HEADROOM = 10;
/** 面の上にあってもよい、粒の数。まばらに散った粒で、床を見落とさないようにする */
const MAX_SPLATS_ABOVE = 30;

/**
 * 家のどこに、足を置ける面があるか。粒を 5 cm の升ごとに数えておき、歩くたびに引く。
 * 床、段、階段、机の上などを見分けず、どれも同じ面として扱う。
 */
export class GroundMap {
  private readonly blocks = new Map<number, Uint8Array>();

  constructor({
    packedArray,
    numSplats,
  }: Pick<PackedSplats, "packedArray" | "numSplats">) {
    if (!packedArray) return;
    for (let splat = 0; splat < numSplats; splat += 1) {
      // 1 粒は 4 つの数。1 つ目の上の 8 ビットが濃さ、2 つ目と 3 つ目に、中心が半分の精度の小数で入っている
      if (packedArray[splat * 4] >>> 24 < MIN_OPACITY) continue;
      const xy = packedArray[splat * 4 + 1];
      const z = packedArray[splat * 4 + 2];
      this.add(
        toCell(DataUtils.fromHalfFloat(xy & 0xffff)),
        toCell(DataUtils.fromHalfFloat(xy >>> 16)),
        toCell(DataUtils.fromHalfFloat(z & 0xffff)),
      );
    }
  }

  /** x と z の真下で、高さが bottom から top までにある、一番高い面の高さ。無ければ null。 */
  findGround(x: number, z: number, bottom: number, top: number): number | null {
    const column = toCell(x);
    const row = toCell(z);
    const highest = toCell(top);
    const lowest = toCell(bottom);
    // 高さごとの、足もとの粒の数。lowest より下も、面の厚みの分だけ数える
    const base = lowest - THICKNESS;
    const counts: number[] = [];
    for (let y = base; y <= highest + THICKNESS + HEADROOM; y += 1) {
      counts.push(this.countLayer(column, y, row));
    }

    for (let y = highest; y >= lowest; y -= 1) {
      const at = y - base;
      if (counts[at] < MIN_SPLATS) continue;
      const above = counts.slice(at + THICKNESS, at + THICKNESS + HEADROOM);
      if (sum(above) > MAX_SPLATS_ABOVE) continue;
      // 面の粒は上下に散るので、厚みの中の平均を、面の高さとする
      const layers = counts.slice(at - THICKNESS + 1, at + 1);
      const middle = sum(layers.map((count, i) => count * i)) / sum(layers);
      return (y - THICKNESS + 1 + middle + 0.5) * CELL;
    }
    return null;
  }

  private add(x: number, y: number, z: number): void {
    const key = blockOf(x, y, z);
    let block = this.blocks.get(key);
    if (!block) {
      block = new Uint8Array(BLOCK ** 3);
      this.blocks.set(key, block);
    }
    const at = placeInBlock(x, y, z);
    if (block[at] < 255) block[at] += 1;
  }

  private countLayer(column: number, y: number, row: number): number {
    let count = 0;
    for (let x = column - FOOT; x <= column + FOOT; x += 1) {
      for (let z = row - FOOT; z <= row + FOOT; z += 1) {
        const block = this.blocks.get(blockOf(x, y, z));
        if (block) count += block[placeInBlock(x, y, z)];
      }
    }
    return count;
  }
}

function toCell(meters: number): number {
  return Math.floor(meters / CELL);
}

function blockOf(x: number, y: number, z: number): number {
  const index = (cell: number) => Math.floor(cell / BLOCK) + BLOCKS / 2;
  return (index(y) * BLOCKS + index(z)) * BLOCKS + index(x);
}

function placeInBlock(x: number, y: number, z: number): number {
  const mask = BLOCK - 1;
  return ((y & mask) * BLOCK + (z & mask)) * BLOCK + (x & mask);
}

function sum(numbers: number[]): number {
  return numbers.reduce((total, number) => total + number, 0);
}
