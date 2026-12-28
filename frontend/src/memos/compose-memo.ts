import type { NewMemo } from "../api";
import { boundsOf, drawStrokes, type Stroke } from "../handwriting/strokes";
import type {
  HousePoint,
  ScreenPoint,
  SplatScene,
} from "../house-viewer/splat-scene";

/** サムネイルの縦の画素数 */
const THUMBNAIL_HEIGHT = 360;

/** 線を引いていないメモの札を立てる所。画面の中央から順に探す */
const MIDDLE: ScreenPoint[] = [
  [0, 0],
  [0, 0.2],
  [0, -0.2],
  [-0.3, 0],
  [0.3, 0],
];

/** 書いた人が残すもの。strokes は家の画面の上の線 */
export type Written = Pick<NewMemo, "strokes" | "text" | "note_strokes">;

/** 書いたものと、今の画面から、残すメモを作る。札を立てる所に家が無ければ null。 */
export function composeMemo(
  scene: SplatScene,
  written: Written,
): NewMemo | null {
  const anchor = findAnchor(scene, written.strokes);
  if (!anchor) return null;

  const thumbnail = scene.capture(THUMBNAIL_HEIGHT);
  drawStrokes(thumbnail, written.strokes);
  const [, base64] = thumbnail.toDataURL("image/jpeg", 0.8).split(",");
  return {
    ...written,
    anchor,
    viewpoint: scene.viewpoint,
    thumbnail: base64,
  };
}

/** 札を立てる所。線の真ん中か、そこに家が無ければ、線の下にある家の表面。 */
function findAnchor(scene: SplatScene, strokes: Stroke[]): HousePoint | null {
  if (strokes.length === 0) return scene.findSurface(MIDDLE);
  const { left, top, width, height } = boundsOf(strokes);
  const center: ScreenPoint = [left + width / 2, top + height / 2];
  const starts = strokes.map(([start]) => start);
  // 真ん中で見つかることが多いので、線の下は、見つからなかったときだけ調べる
  return scene.findSurface([center]) ?? scene.findSurface(starts);
}
