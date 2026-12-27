import { MathUtils, type PerspectiveCamera, Vector3 } from "three";

/** 視界の外へ余分に広げる角度（度）。見回しても、選び直すまでの間に足りなくならない広さ */
const MARGIN = 15;
/** 視界の頂点を後ろへ下げる長さ（メートル）。歩いても、選び直すまでの間に足りなくならない長さ */
const SETBACK = 0.5;
/** 中央から左右や上下へ広げる角度の上限（度）。90 を超えると、面で囲めなくなる */
const MAX_HALF_ANGLE = 85;

/** 視界を、余裕を付けて広げた範囲。apex から広がる四角すいの内側。 */
export interface ViewRange {
  apex: Vector3;
  /** 上下左右の 4 面の、内側へ向いた法線 */
  normals: Vector3[];
}

/** camera の視界を広げた範囲。clip は、画面の端の何倍までを視界とみなすか。 */
export function widenView(camera: PerspectiveCamera, clip: number): ViewRange {
  const { slopeX, slopeY } = viewSlopes(camera, clip);
  const x = widen(slopeX);
  const y = widen(slopeY);
  const normals = [
    new Vector3(1, 0, -x),
    new Vector3(-1, 0, -x),
    new Vector3(0, 1, -y),
    new Vector3(0, -1, -y),
  ];
  for (const normal of normals) normal.applyQuaternion(camera.quaternion);
  const back = new Vector3(0, 0, SETBACK).applyQuaternion(camera.quaternion);
  return { apex: back.add(camera.position), normals };
}

/** camera の視界が、すっかり range に入っているか。 */
export function covers(
  range: ViewRange,
  camera: PerspectiveCamera,
  clip: number,
): boolean {
  const { slopeX, slopeY } = viewSlopes(camera, clip);
  const fromApex = camera.position.clone().sub(range.apex);
  const edges = [
    new Vector3(slopeX, slopeY, -1),
    new Vector3(-slopeX, slopeY, -1),
    new Vector3(slopeX, -slopeY, -1),
    new Vector3(-slopeX, -slopeY, -1),
  ];
  for (const edge of edges) edge.applyQuaternion(camera.quaternion);
  // 目の位置と、視界の四隅の向きが内側なら、視界はどこまで行っても外へ出ない
  return range.normals.every((normal) =>
    [fromApex, ...edges].every((vector) => normal.dot(vector) >= 0),
  );
}

/** 1 m 先で、視界の端が中央から何 m 離れるか。 */
function viewSlopes({ projectionMatrix }: PerspectiveCamera, clip: number) {
  const { elements } = projectionMatrix;
  return { slopeX: clip / elements[0], slopeY: clip / elements[5] };
}

function widen(slope: number): number {
  const angle = Math.atan(slope) + MathUtils.degToRad(MARGIN);
  return Math.tan(Math.min(angle, MathUtils.degToRad(MAX_HALF_ANGLE)));
}
