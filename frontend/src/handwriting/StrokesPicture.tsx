import type { NoteStroke } from "../api";
import { PenStrokes } from "./PenStrokes";
import { widthOf } from "./pen";
import { boundsOf } from "./strokes";

interface StrokesPictureProps {
  /** 1 本以上 */
  strokes: NoteStroke[];
  className: string;
}

/** 手書きの線の、書いた所だけを、枠いっぱいに収めた絵。黒い線は、周りの文字の色で出る。 */
export function StrokesPicture({ strokes, className }: StrokesPictureProps) {
  const { left, top, width, height } = boundsOf(
    strokes.map(({ points }) => points),
  );
  const margin = Math.max(...strokes.map(widthOf));
  return (
    <svg
      aria-hidden="true"
      viewBox={`${left - margin} ${top - margin} ${width + margin * 2} ${height + margin * 2}`}
      className={className}
    >
      <PenStrokes strokes={strokes} />
    </svg>
  );
}
