import type { CircledPlace, NewMemo } from "../api";
import { centerOf, drawStrokes, type Stroke } from "../handwriting/strokes";
import type {
  ScreenPoint,
  SplatScene,
  VisibleSurface,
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
export interface Written {
  strokes: Stroke[];
  text: string;
  note_strokes: Stroke[];
}

/**
 * 書いたものと、今の画面から、残すメモを作る。札を立てる所に家が無ければ null。
 * circled は、メモにする囲み。囲んだ線が残っていれば、囲んだ所のメモにする。
 */
export function composeMemo(
  scene: SplatScene,
  written: Written,
  circled?: CircledPlace,
): NewMemo | null {
  let aimed = written.strokes;
  let objectId: number | null = null;
  if (circled && written.strokes.includes(circled.line)) {
    aimed = [circled.line];
    objectId = circled.object?.object_id ?? null;
  }
  const seen = findSurfaceUnder(scene, aimed);
  if (!seen) return null;

  const thumbnail = scene.capture(THUMBNAIL_HEIGHT);
  drawStrokes(thumbnail, written.strokes);
  const [, base64] = thumbnail.toDataURL("image/jpeg", 0.8).split(",");
  return {
    ...written,
    anchor: seen.point,
    splats: seen.splats,
    object_id: objectId,
    viewpoint: scene.viewpoint,
    thumbnail: base64,
  };
}

/** 札を立てる所。線の真ん中か、そこに家が無ければ、線の下にある家の表面。 */
function findSurfaceUnder(
  scene: SplatScene,
  strokes: Stroke[],
): VisibleSurface | null {
  if (strokes.length === 0) return scene.findSurface(MIDDLE);
  const starts = strokes.map(([start]) => start);
  // 真ん中で見つかることが多いので、線の下は、見つからなかったときだけ調べる
  return scene.findSurface([centerOf(strokes)]) ?? scene.findSurface(starts);
}
