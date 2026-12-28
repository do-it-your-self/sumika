import type { ScreenPoint } from "../house-viewer/splat-scene";

/** 手書きの 1 本の線。 */
export type Stroke = ScreenPoint[];

/** 線の太さ。画面の高さを 1 とする */
export const STROKE_WIDTH = 0.006;
/** 線の色。家の中の、明るい所でも暗い所でも見える */
export const INK = "#ffd400";

/** 画面の上の四角。単位は、ScreenPoint と同じ */
export interface Bounds {
  left: number;
  top: number;
  width: number;
  height: number;
}

/** 線を囲む四角。 */
export function boundsOf(strokes: Stroke[]): Bounds {
  const xs = strokes.flat().map(([x]) => x);
  const ys = strokes.flat().map(([, y]) => y);
  const left = Math.min(...xs);
  const top = Math.min(...ys);
  return {
    left,
    top,
    width: Math.max(...xs) - left,
    height: Math.max(...ys) - top,
  };
}

/** 線を囲む四角の真ん中。 */
export function centerOf(strokes: Stroke[]): ScreenPoint {
  const { left, top, width, height } = boundsOf(strokes);
  return [left + width / 2, top + height / 2];
}

/** SVG の path の形にする。長さ 0 の線は canvas に描かれないので、点だけの線も見えるように、終わりを少し伸ばす。 */
export function toPath(strokes: Stroke[]): string {
  return strokes
    .map((stroke) => {
      const points = stroke.map(([x, y]) => `${x} ${y}`);
      return `M${points.join("L")}h0.0001`;
    })
    .join("");
}

/** 絵の上に線を重ねる。 */
export function drawStrokes(picture: HTMLCanvasElement, strokes: Stroke[]) {
  const context = picture.getContext("2d");
  if (!context) return;
  context.translate(picture.width / 2, picture.height / 2);
  context.scale(picture.height, picture.height);
  context.lineWidth = STROKE_WIDTH;
  context.lineCap = "round";
  context.lineJoin = "round";
  context.strokeStyle = INK;
  context.stroke(new Path2D(toPath(strokes)));
}
