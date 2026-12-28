import { type PointerEvent, useEffect, useRef } from "react";
import type { ScreenPoint } from "../house-viewer/splat-scene";
import { Handwriting } from "./Handwriting";
import { INK, type Stroke } from "./strokes";

/** ノートの手書きの、長さ 1（px）。横に広げる前の紙の幅 */
export const PAPER_UNIT = 352;

/**
 * 線の座標の決め方。家の画面（screen）は、中央が 0 で、高さが 1。
 * ノートの紙（paper）は、左上が 0 で、長さ 1 はいつも同じ。紙を横に広げても、線は伸びない
 */
const SURFACES = {
  screen: {
    origin: (box: DOMRect) => [
      box.left + box.width / 2,
      box.top + box.height / 2,
    ],
    unit: (box: DOMRect) => box.height,
    viewBox: "-0.5 -0.5 1 1",
    drawing: "absolute left-1/2 h-full -translate-x-1/2 overflow-visible",
    color: INK,
  },
  paper: {
    origin: (box: DOMRect) => [box.left, box.top],
    unit: () => PAPER_UNIT,
    viewBox: "0 0 1 1",
    drawing: "absolute top-0 left-0 size-[352px] overflow-visible",
    color: "currentColor",
  },
};

interface WritingSurfaceProps {
  /** 何を書く所か */
  label: string;
  strokes: Stroke[];
  /** 書く先。指定しなければ、家の画面 */
  surface?: keyof typeof SURFACES;
  /** 線を、手書きの色で出さない。別の姿で重ねるときに使う */
  hidesStrokes?: boolean;
  onChange: (strokes: Stroke[]) => void;
  /** 線を 1 本書き終えたとき */
  onStrokeEnd?: (stroke: Stroke) => void;
}

/** 家の表示やノートの紙いっぱいに重ね、ペン、指、マウスで線を書く所。 */
export function WritingSurface({
  label,
  strokes,
  surface = "screen",
  hidesStrokes = false,
  onChange,
  onStrokeEnd,
}: WritingSurfaceProps) {
  const { viewBox, drawing, color } = SURFACES[surface];

  function pointOf(event: PointerEvent<HTMLElement>): ScreenPoint {
    const box = event.currentTarget.getBoundingClientRect();
    const { origin, unit } = SURFACES[surface];
    const [left, top] = origin(box);
    return [
      round((event.clientX - left) / unit(box)),
      round((event.clientY - top) / unit(box)),
    ];
  }

  // 2 本目の指で線が飛ばないように、先に触れた 1 つだけを追う
  const heldPointerRef = useRef<number | null>(null);
  // 画面に出る前に次の点が届いても、つながるようにする
  const strokesRef = useRef(strokes);
  strokesRef.current = strokes;

  // 動かしながら指を離すと、ブラウザーが画面の流れを止める操作とみなし、次に押したボタンが効かない。
  // React の onTouchStart では止められない
  const surfaceRef = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const area = surfaceRef.current;
    const stop = (event: TouchEvent) => event.preventDefault();
    area?.addEventListener("touchstart", stop, { passive: false });
    return () => area?.removeEventListener("touchstart", stop);
  }, []);

  function change(next: Stroke[]) {
    strokesRef.current = next;
    onChange(next);
  }

  return (
    <div
      ref={surfaceRef}
      role="img"
      aria-label={label}
      className="absolute inset-0 cursor-crosshair touch-none overflow-hidden"
      onPointerDown={(event) => {
        if (heldPointerRef.current !== null || event.button !== 0) return;
        heldPointerRef.current = event.pointerId;
        event.currentTarget.setPointerCapture(event.pointerId);
        change([...strokesRef.current, [pointOf(event)]]);
      }}
      onPointerMove={(event) => {
        if (event.pointerId !== heldPointerRef.current) return;
        const writing = strokesRef.current.at(-1) ?? [];
        change([
          ...strokesRef.current.slice(0, -1),
          [...writing, pointOf(event)],
        ]);
      }}
      onLostPointerCapture={(event) => {
        if (event.pointerId !== heldPointerRef.current) return;
        heldPointerRef.current = null;
        const written = strokesRef.current.at(-1);
        if (written) onStrokeEnd?.(written);
      }}
    >
      {!hidesStrokes && (
        <svg aria-hidden="true" viewBox={viewBox} className={drawing}>
          <Handwriting strokes={strokes} color={color} />
        </svg>
      )}
    </div>
  );
}

/** 画面の 1 px より細かい違いは残さない。 */
function round(value: number): number {
  return Math.round(value * 10_000) / 10_000;
}
