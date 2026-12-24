import type { WalkArea } from "../api";
import type { Viewpoint } from "../house-viewer/viewpoint";
import { type Footing, type Surface, surfacesOf } from "./surfaces";

/** 床から目までの高さ（メートル）。API が最初の視点に使う高さと同じにする */
const EYE_HEIGHT = 1.5;
/** 足をそのまま踏み出せる段差（メートル）。階段の途中から、下の床へ落ちないようにする */
const MAX_STEP = 0.3;
/** 計算の誤差で、縁に立っているのに外にいるとみなさないための長さ（メートル） */
const EDGE = 0.01;

/** 歩く前と、歩いた後の視点から、実際に立つ視点を決める。 */
export type KeepInside = (from: Viewpoint, walked: Viewpoint) => Viewpoint;

/**
 * 歩ける範囲の中にとどめ、床の高さに合わせて目の高さを変える。縁に当たると、縁に沿って進む。
 * メモなどから範囲の外へ移っていたときは、歩き始めたときに、一番近い所へ戻す。
 */
export function keepInside(area: WalkArea): KeepInside {
  const surfaces = surfacesOf(area);
  return (from, walked) => {
    // 向きを変えただけなら、範囲の外にいても、そのまま見せる
    if (walked.x === from.x && walked.z === from.z) return walked;
    const feet = { x: from.x, y: from.y - EYE_HEIGHT, z: from.z };
    if (!isStanding(surfaces, feet)) {
      return standOn(walked, findClosest(surfaces, feet));
    }
    return standOn(walked, stepTo(surfaces, feet, walked));
  };
}

function standOn(viewpoint: Viewpoint, { x, y, z }: Footing): Viewpoint {
  return { ...viewpoint, x, y: y + EYE_HEIGHT, z };
}

function isStanding(surfaces: Surface[], feet: Footing): boolean {
  return surfaces.some((surface) => {
    const { footing, distance } = surface([feet.x, feet.z]);
    return distance <= EDGE && isInReach(feet, footing);
  });
}

function isInReach(feet: Footing, { y }: Footing): boolean {
  return Math.abs(y - feet.y) <= MAX_STEP;
}

/** 今の足の高さから踏み出せる面のうち、行き先に一番近い所。床と階段が重なる所では、階段に乗る。 */
function stepTo(
  surfaces: Surface[],
  feet: Footing,
  { x, z }: Viewpoint,
): Footing {
  const reachable = surfaces
    .map((surface) => surface([x, z]))
    .filter(({ footing }) => isInReach(feet, footing));
  if (reachable.length === 0) return feet;
  return reachable.reduce((a, b) => {
    if (b.distance < a.distance) return b;
    if (b.distance === a.distance && b.offCenter < a.offCenter) return b;
    return a;
  }).footing;
}

function findClosest(surfaces: Surface[], feet: Footing): Footing {
  const footings = surfaces.map((surface) => surface([feet.x, feet.z]).footing);
  return footings.reduce((a, b) => {
    if (distanceBetween(feet, b) < distanceBetween(feet, a)) return b;
    return a;
  });
}

function distanceBetween(a: Footing, b: Footing): number {
  return Math.hypot(a.x - b.x, a.y - b.y, a.z - b.z);
}
