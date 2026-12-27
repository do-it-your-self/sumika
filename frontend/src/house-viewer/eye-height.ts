import type { Viewpoint } from "./viewpoint";

/** 内見を開いたときの、床から目までの高さ（メートル） */
export const DEFAULT_EYE_HEIGHT = 1.3;
/** API が、最初の場所と部屋の視点に使う高さ（メートル） */
const API_EYE_HEIGHT = 1.5;

/** API が決めた視点を、eyeHeight の高さから見る視点に直す。 */
export function atEyeHeight(from: Viewpoint, eyeHeight: number): Viewpoint {
  return raise(from, eyeHeight - API_EYE_HEIGHT);
}

/** 向きと場所を変えずに、目の高さだけを meters 上げた視点。 */
export function raise(from: Viewpoint, meters: number): Viewpoint {
  return { ...from, y: from.y + meters };
}
