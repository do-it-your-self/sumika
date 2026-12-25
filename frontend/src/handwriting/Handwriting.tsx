import { INK, STROKE_WIDTH, type Stroke, toPath } from "./strokes";

interface HandwritingProps {
  strokes: Stroke[];
  color?: string;
}

/** 手書きの線。svg の中に置く。 */
export function Handwriting({ strokes, color = INK }: HandwritingProps) {
  return (
    <path
      d={toPath(strokes)}
      fill="none"
      stroke={color}
      strokeWidth={STROKE_WIDTH}
      strokeLinecap="round"
      strokeLinejoin="round"
    />
  );
}
