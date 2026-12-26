import type { Stroke } from "../handwriting/strokes";

/** 光の強い所の間隔。画面の高さが 1 */
const PEAK_SPACING = 0.45;

/** 線の、隣り合う 2 点の間。 */
export interface LightSegment {
  from: Stroke[number];
  to: Stroke[number];
  /** 両端が、光の強い所いくつ分だけ、線の始まりから離れているか */
  phases: [from: number, to: number];
}

/**
 * 線を、光らせる区間に分ける。書き終えた線では、光の強い所の間隔を少し変えて、
 * 終わりまで流れた光が、続けて始まりから流れるようにする。
 */
export function toLightSegments(
  stroke: Stroke,
  isWriting: boolean,
): LightSegment[] {
  let length = 0;
  const segments = stroke.map((to, index): LightSegment => {
    const from = stroke[Math.max(index - 1, 0)];
    const start = length;
    length += Math.hypot(to[0] - from[0], to[1] - from[1]);
    return { from, to, phases: [start, length] };
  });
  let spacing = PEAK_SPACING;
  if (!isWriting && length > 0) {
    spacing = length / Math.max(Math.round(length / PEAK_SPACING), 1);
  }
  return segments.map(({ from, to, phases: [start, end] }) => ({
    from,
    to,
    phases: [start / spacing, end / spacing],
  }));
}
