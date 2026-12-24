import type { PackedSplats } from "@sparkjsdev/spark";
import { Quaternion, type Ray, Vector3 } from "three";

/** 粒の中心から、標準偏差の何倍まで見えるとみなすか */
const REACH = 2.5;
/** 光線がここまで隠れた所を、表面とみなす */
const HIDDEN = 0.5;

/**
 * 光線の先に見えている表面。どこまで行っても隠れなければ null。
 * 1 粒ずつは透けているので、描くときと同じように、手前から不透明度を重ねて決める。
 */
export function findVisibleSurface(
  splats: PackedSplats,
  ray: Ray,
): Vector3 | null {
  const hits: { distance: number; opacity: number }[] = [];
  const toCenter = new Vector3();
  const direction = new Vector3();
  const rotation = new Quaternion();

  splats.forEachSplat((_index, center, scales, quaternion, opacity) => {
    toCenter.subVectors(center, ray.origin);
    const along = toCenter.dot(ray.direction);
    const reach = REACH * Math.max(scales.x, scales.y, scales.z);
    if (along <= 0 || toCenter.lengthSq() - along * along > reach * reach) {
      return;
    }

    // 粒が半径 1 の球になる座標で、光線が中心に一番近づく所を求める
    rotation.copy(quaternion).conjugate();
    toCenter.applyQuaternion(rotation).divide(scales);
    direction.copy(ray.direction).applyQuaternion(rotation).divide(scales);
    const distance = toCenter.dot(direction) / direction.lengthSq();
    const offset = toCenter.addScaledVector(direction, -distance).lengthSq();
    if (distance <= 0 || offset > REACH * REACH) return;
    hits.push({ distance, opacity: opacity * Math.exp(-offset / 2) });
  });

  hits.sort((a, b) => a.distance - b.distance);
  let seen = 1;
  for (const { distance, opacity } of hits) {
    seen *= 1 - Math.min(opacity, 1);
    if (seen <= 1 - HIDDEN) return ray.at(distance, new Vector3());
  }
  return null;
}
