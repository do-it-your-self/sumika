import { INK, STROKE_WIDTH, type Stroke, toPath } from "./strokes";

interface HandwritingProps {
  strokes: Stroke[];
  color?: string;
  width?: number;
}

/** 手書きの線。svg の中に置く。 */
export function Handwriting({
  strokes,
  color = INK,
  width = STROKE_WIDTH,
}: HandwritingProps) {
  return (
    <path
      d={toPath(strokes)}
      fill="none"
      stroke={color}
      strokeWidth={width}
      strokeLinecap="round"
      strokeLinejoin="round"
    />
  );
}
