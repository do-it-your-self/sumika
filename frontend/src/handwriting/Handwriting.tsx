import { INK, STROKE_WIDTH, type Stroke, toPath } from "./strokes";

/** 手書きの線。svg の中に置く。 */
export function Handwriting({ strokes }: { strokes: Stroke[] }) {
  return (
    <path
      d={toPath(strokes)}
      fill="none"
      stroke={INK}
      strokeWidth={STROKE_WIDTH}
      strokeLinecap="round"
      strokeLinejoin="round"
    />
  );
}
