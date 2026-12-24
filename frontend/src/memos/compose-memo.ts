import type { NewMemo } from "../api";
import { boundsOf, drawStrokes, type Stroke } from "../handwriting/strokes";
import type {
  HousePoint,
  ScreenPoint,
  SplatScene,
} from "../house-viewer/splat-scene";

/** サムネイルの縦の画素数 */
const THUMBNAIL_HEIGHT = 360;

/** 書いた線と、今の画面から、残すメモを作る。書いた先に家が無ければ null。 */
export function composeMemo(
  scene: SplatScene,
  strokes: Stroke[],
): NewMemo | null {
  const anchor = findAnchor(scene, strokes);
  if (!anchor) return null;

  const thumbnail = scene.capture(THUMBNAIL_HEIGHT);
  drawStrokes(thumbnail, strokes);
  const [, base64] = thumbnail.toDataURL("image/jpeg", 0.8).split(",");
  return { strokes, anchor, viewpoint: scene.viewpoint, thumbnail: base64 };
}

/** 札を立てる所。書いた所の真ん中か、そこに家が無ければ、線の下にある家の表面。 */
function findAnchor(scene: SplatScene, strokes: Stroke[]): HousePoint | null {
  const { left, top, width, height } = boundsOf(strokes);
  const center: ScreenPoint = [left + width / 2, top + height / 2];
  const starts = strokes.map(([start]) => start);
  for (const point of [center, ...starts]) {
    const surface = scene.findSurface(point);
    if (surface) return surface;
  }
  return null;
}
