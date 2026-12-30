import { type PackedSplats, unpackSplat } from "@sparkjsdev/spark";
import { Vector3 } from "three";
import { COORDINATES } from "./visible-surface";

/** 面の形を決めるのに使う、周りの広さ（m） */
const RADIUS = 0.12;
/** これより薄い粒は、もやのように漂っているだけのことが多いので、数えない */
const MIN_OPACITY = 0.2;
/** 粒の散らばりのうち、面に垂直な向きの割合。これより大きければ、平らな面とみなさない */
const MAX_THICKNESS = 0.12;
/** 面の粒の、手前からこの割合までは、面から飛び出した物とみなす */
const STICKING_OUT = 0.03;
/** 点から面の手前までの長さの上限（m） */
const MAX_HEIGHT = 0.05;
/** 向きを求める計算の繰り返しの数 */
const STEPS = 60;

/** 形を知りたい面の上の点と、そこを見ていた目の位置 */
export interface SurfaceSpot {
  point: Vector3;
  seenFrom: Vector3;
}

export interface SurfaceShape {
  /** 面の向き。見ていた側を向く、長さ 1 の矢印 */
  normal: Vector3;
  /** 点から、面を作る粒の一番手前までの長さ（m）。粒には厚みがあり、点は粒の間にある */
  height: number;
}

/**
 * spots のそれぞれの周りの、家の表面の形。
 * 植物のように平らでない所と、窓のように粒の無い所では、見ていた人の方を向く。
 */
export function findSurfaceShapes(
  splats: PackedSplats,
  spots: SurfaceSpot[],
): SurfaceShape[] {
  return findNeighbors(splats, spots).map((neighbors, i) => {
    const { point, seenFrom } = spots[i];
    const toViewer = seenFrom.clone().sub(point);
    const normal =
      findThinnest(neighbors, toViewer) ?? toViewer.clone().setY(0).normalize();
    if (normal.dot(toViewer) < 0) normal.negate();
    return { normal, height: findHeight(neighbors, normal) };
  });
}

/** spots のそれぞれの周りにある粒の、点から見た位置。点が増えても、粒を順に見るのは 1 度で済ませる */
function findNeighbors(
  { packedArray, numSplats, splatEncoding }: PackedSplats,
  spots: SurfaceSpot[],
): Vector3[][] {
  const neighbors: Vector3[][] = spots.map(() => []);
  if (!packedArray || spots.length === 0) return neighbors;
  for (let splat = 0; splat < numSplats; splat += 1) {
    const xy = packedArray[splat * 4 + 1];
    const x = COORDINATES[xy & 0xffff];
    const y = COORDINATES[xy >>> 16];
    const z = COORDINATES[packedArray[splat * 4 + 2] & 0xffff];
    for (let i = 0; i < spots.length; i += 1) {
      const { point } = spots[i];
      const dx = x - point.x;
      if (dx > RADIUS || dx < -RADIUS) continue;
      const dy = y - point.y;
      const dz = z - point.z;
      if (dx * dx + dy * dy + dz * dz > RADIUS * RADIUS) continue;
      const { opacity } = unpackSplat(packedArray, splat, splatEncoding);
      if (opacity > MIN_OPACITY) neighbors[i].push(new Vector3(dx, dy, dz));
    }
  }
  return neighbors;
}

/** 点の散らばりの、一番薄い向き。平らに広がっていなければ null。 */
function findThinnest(points: Vector3[], guess: Vector3): Vector3 | null {
  if (points.length === 0) return null;
  const mean = new Vector3();
  for (const point of points) mean.addScaledVector(point, 1 / points.length);
  const from = points.map((point) => point.clone().sub(mean));
  const total = from.reduce((sum, point) => sum + point.lengthSq(), 0);
  if (total === 0) return null;

  // 散らばりを全体から引くと、一番薄い向きが一番長くなる。掛け続けると、その向きにそろう
  const normal = guess.clone().normalize();
  for (let step = 0; step < STEPS; step += 1) {
    const spread = new Vector3();
    for (const point of from) spread.addScaledVector(point, point.dot(normal));
    normal.multiplyScalar(total).sub(spread).normalize();
  }
  const thickness = from.reduce((sum, p) => sum + p.dot(normal) ** 2, 0);
  if (thickness / total > MAX_THICKNESS) return null;
  return normal;
}

function findHeight(points: Vector3[], normal: Vector3): number {
  const heights = points
    .map((point) => point.dot(normal))
    .sort((a, b) => b - a);
  const front = heights[Math.floor(heights.length * STICKING_OUT)] ?? 0;
  return Math.min(MAX_HEIGHT, Math.max(0, front));
}
