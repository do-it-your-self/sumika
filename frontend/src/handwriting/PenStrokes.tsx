import type { NoteStroke } from "../api";
import { Handwriting } from "./Handwriting";
import { colorOf, widthOf } from "./pen";

/** 1 本ずつ色と太さが違う手書きの線。svg の中に置く。 */
export function PenStrokes({ strokes }: { strokes: NoteStroke[] }) {
  return strokes.map((stroke, index) => (
    <Handwriting
      // biome-ignore lint/suspicious/noArrayIndexKey: 線は並び替わらず、中に状態を持たない
      key={index}
      strokes={[stroke.points]}
      color={colorOf(stroke)}
      width={widthOf(stroke)}
    />
  ));
}
