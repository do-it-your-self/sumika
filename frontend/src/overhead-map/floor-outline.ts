/** 床の上の点。家の座標の x と z（メートル）。上から見た図では、x が右、z が下になる。 */
export type FloorPoint = [x: number, z: number];

export interface FloorBounds {
  left: number;
  top: number;
  width: number;
  depth: number;
}

export function boundsOf(points: FloorPoint[]): FloorBounds {
  const xs = points.map(([x]) => x);
  const zs = points.map(([, z]) => z);
  const left = Math.min(...xs);
  const top = Math.min(...zs);
  return {
    left,
    top,
    width: Math.max(...xs) - left,
    depth: Math.max(...zs) - top,
  };
}

export function distanceBetween(a: FloorPoint, b: FloorPoint): number {
  return Math.hypot(a[0] - b[0], a[1] - b[1]);
}

/** 点から右へ伸ばした線が、まわりの線と奇数回交わるか。 */
export function isInside(outline: FloorPoint[], [x, z]: FloorPoint): boolean {
  const crossings = edgesOf(outline).filter(([[x1, z1], [x2, z2]]) => {
    if (z1 > z === z2 > z) return false;
    return x < x1 + ((z - z1) / (z2 - z1)) * (x2 - x1);
  });
  return crossings.length % 2 === 1;
}

/** 縦と横をそれぞれ何か所に分けて、名前を置く所を探すか */
const STEPS = 24;

/** 部屋の中で、まわりの線からいちばん離れた所。L 字の部屋でも、名前が部屋の外に出ない。 */
export function roomiestPoint(outline: FloorPoint[]): FloorPoint {
  const { left, top, width, depth } = boundsOf(outline);
  const [middleX, middleZ] = [left + width / 2, top + depth / 2];
  let best: FloorPoint = outline[0];
  let bestScore = -Infinity;
  for (let column = 1; column < STEPS; column++) {
    for (let row = 1; row < STEPS; row++) {
      const x = left + (width * column) / STEPS;
      const z = top + (depth * row) / STEPS;
      if (!isInside(outline, [x, z])) continue;
      // 細長い部屋では、同じだけ離れた所が並ぶので、真ん中に近いほうにする
      const fromMiddle = Math.hypot(x - middleX, z - middleZ);
      const score = distanceToEdge(outline, [x, z]) - fromMiddle * 0.01;
      if (score > bestScore) {
        best = [x, z];
        bestScore = score;
      }
    }
  }
  return best;
}

function distanceToEdge(outline: FloorPoint[], [x, z]: FloorPoint): number {
  const distances = edgesOf(outline).map(([[x1, z1], [x2, z2]]) => {
    const [dx, dz] = [x2 - x1, z2 - z1];
    const lengthSquared = dx * dx + dz * dz;
    if (lengthSquared === 0) return Math.hypot(x - x1, z - z1);
    const along = ((x - x1) * dx + (z - z1) * dz) / lengthSquared;
    const nearest = Math.min(1, Math.max(0, along));
    return Math.hypot(x - x1 - dx * nearest, z - z1 - dz * nearest);
  });
  return Math.min(...distances);
}

function edgesOf(outline: FloorPoint[]): [FloorPoint, FloorPoint][] {
  return outline.map((from, index) => [
    from,
    outline[(index + 1) % outline.length],
  ]);
}
