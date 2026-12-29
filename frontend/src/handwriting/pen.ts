import type { NoteStroke } from "../api";
import { STROKE_WIDTH, type Stroke } from "./strokes";

/** ノートに線を書くペン */
export type Pen = Pick<NoteStroke, "color" | "width">;

/** ペンの色。黒は、線を出す所の文字の色にする */
export const PEN_COLORS = [
  { color: "black", label: "黒", value: "currentColor" },
  { color: "red", label: "赤", value: "#c62828" },
  { color: "blue", label: "青", value: "#1565c0" },
  { color: "green", label: "緑", value: "#2e7d32" },
] as const;

/** ペンの太さ。単位は、線の座標と同じ */
export const PEN_WIDTHS = [
  { width: "thin", label: "細い線", value: 0.003 },
  { width: "medium", label: "ふつうの線", value: STROKE_WIDTH },
  { width: "thick", label: "太い線", value: 0.016 },
] as const;

export const DEFAULT_PEN: Pen = { color: "black", width: "medium" };

export function colorOf(pen: Pen): string {
  return PEN_COLORS.find(({ color }) => color === pen.color)?.value ?? "";
}

export function widthOf(pen: Pen): number {
  return (
    PEN_WIDTHS.find(({ width }) => width === pen.width)?.value ?? STROKE_WIDTH
  );
}

/** 色と太さを持たない線（家の画面の囲み）を、ノートの線と同じ形にする。 */
export function inDefaultPen(lines: Stroke[]): NoteStroke[] {
  return lines.map((points) => ({ points, ...DEFAULT_PEN }));
}
