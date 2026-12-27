import { type PointerEvent, useEffect, useRef } from "react";
import type { ScreenPoint } from "../house-viewer/splat-scene";
import { Handwriting } from "./Handwriting";
import type { Stroke } from "./strokes";

interface WritingSurfaceProps {
  /** 何を書く所か */
  label: string;
  strokes: Stroke[];
  /** 線を、手書きの色で出さない。別の姿で重ねるときに使う */
  hidesStrokes?: boolean;
  onChange: (strokes: Stroke[]) => void;
  /** 線を 1 本書き終えたとき */
  onStrokeEnd?: (stroke: Stroke) => void;
}

/** 家の表示いっぱいに重ね、ペン、指、マウスで線を書く所。 */
export function WritingSurface({
  label,
  strokes,
  hidesStrokes = false,
  onChange,
  onStrokeEnd,
}: WritingSurfaceProps) {
  // 2 本目の指で線が飛ばないように、先に触れた 1 つだけを追う
  const heldPointerRef = useRef<number | null>(null);
  // 画面に出る前に次の点が届いても、つながるようにする
  const strokesRef = useRef(strokes);
  strokesRef.current = strokes;

  // 動かしながら指を離すと、ブラウザーが画面の流れを止める操作とみなし、次に押したボタンが効かない。
  // React の onTouchStart では止められない
  const surfaceRef = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const surface = surfaceRef.current;
    const stop = (event: TouchEvent) => event.preventDefault();
    surface?.addEventListener("touchstart", stop, { passive: false });
    return () => surface?.removeEventListener("touchstart", stop);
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
        <svg
          aria-hidden="true"
          viewBox="-0.5 -0.5 1 1"
          className="absolute left-1/2 h-full -translate-x-1/2 overflow-visible"
        >
          <Handwriting strokes={strokes} />
        </svg>
      )}
    </div>
  );
}

function pointOf(event: PointerEvent<HTMLElement>): ScreenPoint {
  const { left, top, width, height } =
    event.currentTarget.getBoundingClientRect();
  return [
    round((event.clientX - left - width / 2) / height),
    round((event.clientY - top - height / 2) / height),
  ];
}

/** 画面の 1 px より細かい違いは残さない。 */
function round(value: number): number {
  return Math.round(value * 10_000) / 10_000;
}
