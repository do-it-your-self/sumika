import type { CircledPlace, NewMemo } from "../api";
import { centerOf, drawStrokes, type Stroke } from "../handwriting/strokes";
import type { SplatScene, VisibleSurface } from "../house-viewer/splat-scene";

/** サムネイルの縦の画素数 */
const THUMBNAIL_HEIGHT = 360;

/** 書いた人がノートに残すもの */
export interface Written {
  text: string;
  note_strokes: Stroke[];
}

/** 囲みと、ノートに書いたものと、今の画面から、残すメモを作る。札を立てる所に家が無ければ null。 */
export function composeMemo(
  scene: SplatScene,
  circled: CircledPlace,
  written: Written,
): NewMemo | null {
  const seen = findSurfaceUnder(scene, circled.line);
  if (!seen) return null;

  const thumbnail = scene.capture(THUMBNAIL_HEIGHT);
  drawStrokes(thumbnail, [circled.line]);
  const [, base64] = thumbnail.toDataURL("image/jpeg", 0.8).split(",");
  return {
    ...written,
    strokes: [circled.line],
    anchor: seen.point,
    splats: seen.splats,
    object_id: circled.object?.object_id ?? null,
    viewpoint: scene.viewpoint,
    thumbnail: base64,
  };
}

/** 札を立てる所。囲みの真ん中か、そこに家が無ければ、線の書き始めの下にある家の表面。 */
function findSurfaceUnder(
  scene: SplatScene,
  line: Stroke,
): VisibleSurface | null {
  const [start] = line;
  // 真ん中で見つかることが多いので、線の下は、見つからなかったときだけ調べる
  return scene.findSurface([centerOf([line])]) ?? scene.findSurface([start]);
}
