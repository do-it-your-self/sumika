import type { KeyboardEvent, PointerEvent } from "react";
import { clampWidth, MAX_WIDTH, MIN_WIDTH } from "./use-attachments-panel";

/** 矢印キーを 1 回押したときに変える幅（px） */
const STEP = 16;

interface ColumnResizerProps {
  /** 右の列の、今の幅（px） */
  width: number;
  /** 幅を変えたとき。決まったとき（離したとき、キーで変えたとき）だけ save が true */
  onResize: (width: number, save: boolean) => void;
}

/**
 * やり取りと、メモとファイルの列のあいだの縦の仕切り。左右にドラッグすると、右の列の幅が変わる。
 * キーボードでは、選んでから左右の矢印キーで変える。
 * 右の列の左端に重ねて置く（右の列に relative が要る）。
 */
export function ColumnResizer({ width, onResize }: ColumnResizerProps) {
  function startDrag(event: PointerEvent<HTMLDivElement>) {
    if (event.button !== 0) return;
    // ドラッグの間に、文字を選ばないようにする
    event.preventDefault();
    const handle = event.currentTarget;
    const startX = event.clientX;
    const startWidth = width;
    let latest = width;
    handle.setPointerCapture(event.pointerId);

    function move(moving: globalThis.PointerEvent) {
      // 仕切りを左へ動かすほど、右の列が広がる
      latest = clampWidth(startWidth + startX - moving.clientX);
      onResize(latest, false);
    }
    function end() {
      handle.removeEventListener("pointermove", move);
      handle.removeEventListener("pointerup", end);
      handle.removeEventListener("pointercancel", end);
      onResize(latest, true);
    }
    handle.addEventListener("pointermove", move);
    handle.addEventListener("pointerup", end);
    handle.addEventListener("pointercancel", end);
  }

  function press(event: KeyboardEvent<HTMLDivElement>) {
    let next = width;
    if (event.key === "ArrowLeft") next = width + STEP;
    if (event.key === "ArrowRight") next = width - STEP;
    if (next === width) return;
    event.preventDefault();
    onResize(next, true);
  }

  return (
    // biome-ignore lint/a11y/useSemanticElements: hr では、ドラッグとキーボードで幅を変えられない
    <div
      role="separator"
      aria-orientation="vertical"
      aria-label="メモとファイルの列の幅"
      aria-valuenow={width}
      aria-valuemin={MIN_WIDTH}
      aria-valuemax={MAX_WIDTH}
      tabIndex={0}
      onPointerDown={startDrag}
      onKeyDown={press}
      className="group absolute inset-y-0 -left-1.5 z-10 w-3 cursor-col-resize touch-none outline-none"
    >
      {/* 指したときと、キーボードで選んだときだけ、線を太く、濃くする */}
      <span
        aria-hidden="true"
        className="absolute inset-y-0 left-1/2 w-0.5 -translate-x-1/2 group-hover:bg-accent group-focus-visible:bg-accent"
      />
    </div>
  );
}
