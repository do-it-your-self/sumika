import type { NewMemo, NoteStroke } from "../api";
import { centerOf, drawStrokes, type Stroke } from "../handwriting/strokes";
import type { SplatScene, VisibleSurface } from "../house-viewer/splat-scene";
import type { PastedImage } from "./note-paper";

/** サムネイルの縦の画素数 */
const THUMBNAIL_HEIGHT = 360;

/** 書いた人がノートに残すもの */
export interface Written {
  text: string;
  note_strokes: NoteStroke[];
  images: PastedImage[];
}

/** 家の画面で囲んだ所。objectId は、囲んだ物。物でない所なら null */
export interface Circled {
  strokes: Stroke[];
  objectId: number | null;
}

/** 囲みと、ノートに書いたものと、今の画面から、残すメモを作る。札を立てる所に家が無ければ null。 */
export function composeMemo(
  scene: SplatScene,
  { strokes, objectId }: Circled,
  written: Written,
): NewMemo | null {
  const seen = findSurfaceUnder(scene, strokes);
  if (!seen) return null;

  const thumbnail = scene.capture(THUMBNAIL_HEIGHT);
  drawStrokes(thumbnail, strokes);
  const [, base64] = thumbnail.toDataURL("image/jpeg", 0.8).split(",");
  return {
    ...written,
    strokes,
    anchor: seen.point,
    splats: seen.splats,
    object_id: objectId,
    viewpoint: scene.viewpoint,
    thumbnail: base64,
  };
}

/** 札を立てる所。囲みの真ん中か、そこに家が無ければ、線の書き始めの下にある家の表面。 */
function findSurfaceUnder(
  scene: SplatScene,
  strokes: Stroke[],
): VisibleSurface | null {
  const starts = strokes.map(([start]) => start);
  // 真ん中で見つかることが多いので、線の下は、見つからなかったときだけ調べる
  return scene.findSurface([centerOf(strokes)]) ?? scene.findSurface(starts);
}
