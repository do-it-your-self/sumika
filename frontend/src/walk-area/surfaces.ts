import type { WalkArea } from "../api";

/** 床の上の点。家の座標の x と z（メートル）。 */
export type FloorPoint = [x: number, z: number];

/** 床の上で、人が足を置く所。長さはメートル、y が上。 */
export interface Footing {
  x: number;
  y: number;
  z: number;
}

/** 床の上の点に、一番近い足場。 */
interface NearestFooting {
  footing: Footing;
  /** 点から足場までの、水平の距離。乗っていれば 0 */
  distance: number;
  /** 階段では、階段の真ん中の線までの距離。床では、いつも一番遠い */
  offCenter: number;
}

/** 歩ける面。床か、まっすぐな階段。 */
export type Surface = (point: FloorPoint) => NearestFooting;

/** 歩ける範囲を、面に分ける。折れ曲がった階段は、角で分けて、まっすぐな階段の集まりにする。 */
export function surfacesOf({
  floors,
  stairs,
}: Pick<WalkArea, "floors" | "stairs">): Surface[] {
  return [
    ...floors.map(({ floor_height_m, outline }) =>
      floorSurface(outline, floor_height_m),
    ),
    ...stairs.flatMap((row) =>
      stairSurfaces(
        row.path,
        row.lower_floor_height_m,
        row.upper_floor_height_m,
        row.width_m / 2,
      ),
    ),
  ];
}

function floorSurface(outline: FloorPoint[], y: number): Surface {
  return (point) => {
    const offCenter = Number.POSITIVE_INFINITY;
    if (isInside(outline, point)) {
      const [x, z] = point;
      return { footing: { x, y, z }, distance: 0, offCenter };
    }
    const edges = outline.map((corner, i) =>
      nearestOnLine(corner, outline[(i + 1) % outline.length], point),
    );
    const { at, distance } = edges.reduce((a, b) => {
      if (b.distance < a.distance) return b;
      return a;
    });
    return { footing: { x: at[0], y, z: at[1] }, distance, offCenter };
  };
}

function stairSurfaces(
  path: FloorPoint[],
  bottom: number,
  top: number,
  halfWidth: number,
): Surface[] {
  const lengths = path
    .slice(1)
    .map(([x, z], i) => Math.hypot(x - path[i][0], z - path[i][1]));
  const total = lengths.reduce((sum, length) => sum + length, 0);
  let walked = 0;
  return lengths.map((length, i) => {
    const low = bottom + ((top - bottom) * walked) / total;
    walked += length;
    const high = bottom + ((top - bottom) * walked) / total;
    return stairSurface(path[i], path[i + 1], low, high, halfWidth);
  });
}

/** 線の両端は、半円の形に広げる。床や、次の階段と重なり、乗り移れるようにするため。 */
function stairSurface(
  from: FloorPoint,
  to: FloorPoint,
  low: number,
  high: number,
  halfWidth: number,
): Surface {
  return ([x, z]) => {
    const { at, distance: offCenter, share } = nearestOnLine(from, to, [x, z]);
    const y = low + (high - low) * share;
    if (offCenter <= halfWidth) {
      return { footing: { x, y, z }, distance: 0, offCenter };
    }
    const reach = halfWidth / offCenter;
    return {
      footing: {
        x: at[0] + (x - at[0]) * reach,
        y,
        z: at[1] + (z - at[1]) * reach,
      },
      distance: offCenter - halfWidth,
      offCenter,
    };
  };
}

/** from から to への線の上で、point に一番近い点。share は、from からの割合。 */
function nearestOnLine(
  from: FloorPoint,
  to: FloorPoint,
  point: FloorPoint,
): { at: FloorPoint; distance: number; share: number } {
  const dx = to[0] - from[0];
  const dz = to[1] - from[1];
  const along = (point[0] - from[0]) * dx + (point[1] - from[1]) * dz;
  // 同じ点が 2 つ続いた線でも、0 で割らない
  const lengthSquared = dx * dx + dz * dz || 1;
  const share = Math.min(1, Math.max(0, along / lengthSquared));
  const at: FloorPoint = [from[0] + dx * share, from[1] + dz * share];
  return {
    at,
    distance: Math.hypot(point[0] - at[0], point[1] - at[1]),
    share,
  };
}

/** 点から x の大きい方へ伸ばした線が、まわりの線と奇数回交わるか。 */
export function isInside(outline: FloorPoint[], [x, z]: FloorPoint): boolean {
  let inside = false;
  outline.forEach(([x1, z1], i) => {
    const [x2, z2] = outline[(i + 1) % outline.length];
    if (z1 > z === z2 > z) return;
    if (x < x1 + ((z - z1) / (z2 - z1)) * (x2 - x1)) inside = !inside;
  });
  return inside;
}
