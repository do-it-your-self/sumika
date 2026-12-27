import { PackedSplats } from "@sparkjsdev/spark";

/** 残した粒を広げる倍率（面積）の上限。大きいほど穴は埋まるが、輪郭がぼやける */
const MAX_GROWTH = 9;
/** 向きで変わる色の、1 粒あたりの数の個数。ライブラリの持ち方に合わせる */
const DIRECTIONAL_COLORS = [
  { level: 1, name: "sh1", size: 2 },
  { level: 2, name: "sh2", size: 4 },
  { level: 3, name: "sh3", size: 4 },
] as const;

export interface ThinnedSplats {
  /** もとの粒とは別に、片付けられる */
  splats: PackedSplats;
  /** もとの番号で選んだ粒のうち、残したものの、splats の中での番号 */
  findKept: (originals: number[]) => number[];
}

/**
 * 粒を maxSplats 個まで減らす。それより少ない家は、全部を残す。
 * 濃くて広い粒ほど残しやすくし、残した粒を、捨てた粒の分だけ広げて穴を埋める。
 */
export function thinSplats(
  all: PackedSplats,
  maxSplats: number,
): ThinnedSplats {
  const { packedArray, numSplats, splatEncoding, extra } = all;
  if (!packedArray) throw new Error("家をまだ読み込んでいません");
  if (numSplats <= maxSplats) {
    const { sh1, sh2, sh3 } = extra;
    return {
      // 粒の中身は写さずに、同じものを使う
      splats: new PackedSplats({
        packedArray,
        numSplats,
        splatEncoding,
        extra: { sh1, sh2, sh3 },
      }),
      findKept: (originals) => originals,
    };
  }

  // 1 粒は 4 つの数で、4 つ目の下 3 バイトが、3 方向の長さの対数
  const { lnScaleMin, lnScaleMax } = splatEncoding;
  const lnScaleStep = (lnScaleMax - lnScaleMin) / 254;
  const chances = findChances(
    weighSplats(packedArray, numSplats, lnScaleStep),
    maxSplats,
  );
  const kept = pickEvenly(chances, maxSplats);

  const splats = new PackedSplats({ maxSplats: kept.length, splatEncoding });
  const thinned = splats.ensureSplats(kept.length);
  splats.numSplats = kept.length;
  copySplats(packedArray, kept, thinned, 4);
  for (const { level, name, size } of DIRECTIONAL_COLORS) {
    const colors = extra[name];
    if (!colors) continue;
    copySplats(colors, kept, splats.ensureSplatsSh(level, kept.length), size);
  }
  kept.forEach((original, index) => {
    const growth = Math.min(1 / chances[original], MAX_GROWTH);
    // 面積の倍率を、2 方向に分ける
    const steps = Math.round(Math.log(growth) / 2 / lnScaleStep);
    thinned[index * 4 + 3] = widen(thinned[index * 4 + 3], steps);
  });

  return {
    splats,
    findKept: (originals) => {
      const wanted = new Set(originals);
      const found: number[] = [];
      kept.forEach((original, index) => {
        if (wanted.has(original)) found.push(index);
      });
      return found;
    },
  };
}

/**
 * 粒ごとの、残しやすさの重み。濃さと面積の積の平方根。
 * 平方根にしないと、壁などの大きな粒に偏り、時計のような小さな物が消える
 */
function weighSplats(
  packedArray: Uint32Array,
  splatCount: number,
  lnScaleStep: number,
): Float32Array {
  const weights = new Float32Array(splatCount);
  for (let splat = 0; splat < splatCount; splat += 1) {
    // 見えない粒も 0 にしない。残す確率を求めるときに、0 で割らないようにする
    const opacity = Math.max(packedArray[splat * 4] >>> 24, 1) / 255;
    const [x, y, z] = readScales(packedArray[splat * 4 + 3]);
    // 粒は平たいので、一番短い方向は厚みとみなす
    const lnArea = (x + y + z - Math.min(x, y, z)) * lnScaleStep;
    weights[splat] = Math.sqrt(opacity * Math.exp(lnArea));
  }
  return weights;
}

/** 重みに比例し、合計が count になる確率。1 を超える粒は必ず残し、残りの枠をほかの粒で分ける。 */
function findChances(weights: Float32Array, count: number): Float32Array {
  let scale = 0;
  let sureCount = -1;
  for (;;) {
    let sure = 0;
    let rest = 0;
    for (const weight of weights) {
      if (weight * scale >= 1) sure += 1;
      else rest += weight;
    }
    if (sure === sureCount) break;
    sureCount = sure;
    scale = (count - sure) / rest;
  }
  return weights.map((weight) => Math.min(weight * scale, 1));
}

/**
 * 番号の順に確率を足していき、1 たまるごとに 1 粒を残す。家のファイルでは近くの粒が
 * 続けて並ぶので、どの場所からもむらなく残る。毎回、同じ粒が残る。
 */
function pickEvenly(chances: Float32Array, maxSplats: number): Uint32Array {
  const kept = new Uint32Array(maxSplats);
  let count = 0;
  let sum = 0.5;
  for (let splat = 0; splat < chances.length; splat += 1) {
    sum += chances[splat];
    if (sum < 1 || count === maxSplats) continue;
    sum -= 1;
    kept[count] = splat;
    count += 1;
  }
  return kept.slice(0, count);
}

function copySplats(
  from: Uint32Array,
  kept: Uint32Array,
  to: Uint32Array,
  size: number,
): void {
  for (let index = 0; index < kept.length; index += 1) {
    for (let i = 0; i < size; i += 1) {
      to[index * size + i] = from[kept[index] * size + i];
    }
  }
}

/** 厚みはそのままで、残りの 2 方向を広げる。 */
function widen(word: number, steps: number): number {
  const scales = readScales(word);
  const thinnest = scales.indexOf(Math.min(...scales));
  const [x, y, z] = scales.map((scale, axis) => {
    // 0 は、長さが無い印
    if (axis === thinnest || scale === 0) return scale;
    return Math.min(scale + steps, 255);
  });
  // 一番上のバイトは、向きの一部
  return (word & 0xff000000) | (z << 16) | (y << 8) | x;
}

function readScales(word: number): [number, number, number] {
  return [word & 0xff, (word >>> 8) & 0xff, (word >>> 16) & 0xff];
}
