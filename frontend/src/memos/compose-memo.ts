import type { CircledPlace, NewMemo } from "../api";
import { centerOf, drawStrokes, type Stroke } from "../handwriting/strokes";
import type { SplatScene, VisibleSurface } from "../house-viewer/splat-scene";

/** サムネイルの縦の画素数 */
const THUMBNAIL_HEIGHT = 360;

/**
 * 書いた線と、今の画面から、残すメモを作る。書いた先に家が無ければ null。
 * circled は、メモにする囲み。囲んだ線が残っていれば、書き足した線によらず、囲んだ所のメモにする。
 */
export function composeMemo(
  scene: SplatScene,
  strokes: Stroke[],
  circled?: CircledPlace,
): NewMemo | null {
  let aimed = strokes;
  let objectId: number | null = null;
  if (circled && strokes.includes(circled.line)) {
    aimed = [circled.line];
    objectId = circled.object?.object_id ?? null;
  }
  const seen = findSurfaceUnder(scene, aimed);
  if (!seen) return null;

  const thumbnail = scene.capture(THUMBNAIL_HEIGHT);
  drawStrokes(thumbnail, strokes);
  const [, base64] = thumbnail.toDataURL("image/jpeg", 0.8).split(",");
  return {
    strokes,
    anchor: seen.point,
    splats: seen.splats,
    object_id: objectId,
    viewpoint: scene.viewpoint,
    thumbnail: base64,
  };
}

/** 札を立てる所。書いた所の真ん中か、そこに家が無ければ、線の下にある家の表面。 */
function findSurfaceUnder(
  scene: SplatScene,
  strokes: Stroke[],
): VisibleSurface | null {
  const starts = strokes.map(([start]) => start);
  // 真ん中で見つかることが多いので、線の下は、見つからなかったときだけ調べる
  return scene.findSurface([centerOf(strokes)]) ?? scene.findSurface(starts);
}
