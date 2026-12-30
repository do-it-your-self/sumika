import type { NewMemo, NoteStroke } from "../api";
import { centerOf, type Stroke } from "../handwriting/strokes";
import type { SplatScene, VisibleSurface } from "../house-viewer/splat-scene";
import { takeThumbnail } from "./circled-thumbnail";
import type { PastedImage } from "./note-paper";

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

/** 囲みと、ノートに書いたものと、今の画面から、残すメモを作る。付箋を貼る所に家が無ければ null。 */
export function composeMemo(
  scene: SplatScene,
  { strokes, objectId }: Circled,
  written: Written,
): NewMemo | null {
  const seen = findSurfaceUnder(scene, strokes);
  if (!seen) return null;

  return {
    ...written,
    strokes,
    anchor: seen.point,
    splats: seen.splats,
    object_id: objectId,
    viewpoint: scene.viewpoint,
    thumbnail: takeThumbnail(scene, strokes),
  };
}

/** 付箋を貼る所。囲みの真ん中か、そこに家が無ければ、線の書き始めの下にある家の表面。 */
function findSurfaceUnder(
  scene: SplatScene,
  strokes: Stroke[],
): VisibleSurface | null {
  const starts = strokes.map(([start]) => start);
  // 真ん中で見つかることが多いので、線の下は、見つからなかったときだけ調べる
  return scene.findSurface([centerOf(strokes)]) ?? scene.findSurface(starts);
}
