import { Handwriting } from "./Handwriting";
import { boundsOf, STROKE_WIDTH, type Stroke } from "./strokes";

interface StrokesPictureProps {
  /** 1 本以上 */
  strokes: Stroke[];
  className: string;
}

/** 手書きの線の、書いた所だけを、枠いっぱいに収めた絵。 */
export function StrokesPicture({ strokes, className }: StrokesPictureProps) {
  const { left, top, width, height } = boundsOf(strokes);
  const margin = STROKE_WIDTH;
  return (
    <svg
      aria-hidden="true"
      viewBox={`${left - margin} ${top - margin} ${width + margin * 2} ${height + margin * 2}`}
      className={className}
    >
      {/* 家の上に書いたときの黄色は、明るい札では見えない */}
      <Handwriting strokes={strokes} color="currentColor" />
    </svg>
  );
}
