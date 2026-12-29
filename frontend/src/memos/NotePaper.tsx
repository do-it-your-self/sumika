import { lazy, type Ref, Suspense } from "react";
import { PenStrokes } from "../handwriting/PenStrokes";
import type { Pen } from "../handwriting/pen";
import { boundsOf } from "../handwriting/strokes";
import { PAPER_UNIT, WritingSurface } from "../handwriting/WritingSurface";
import { NoteImages } from "./NoteImages";
import type { Paper, PaperAction, PaperHistory } from "./note-paper";
import { PenToolbar } from "./PenToolbar";

// 打つ欄の部品（CodeMirror）は大きいので、ノートを開くときに読み込む
const MarkdownEditor = lazy(() => import("./MarkdownEditor"));

/** 文字の 1 行の高さ（leading-7）ごとに引く罫線 */
const RULED_PAPER = {
  backgroundImage:
    "repeating-linear-gradient(transparent 0 calc(1.75rem - 1px), var(--color-line) 0 1.75rem)",
};

interface NotePaperProps {
  /** 紙そのもの。見えている所を調べるのに使う */
  sheetRef: Ref<HTMLDivElement>;
  isPen: boolean;
  pen: Pen;
  onPenChange: (pen: Pen) => void;
  history: PaperHistory;
  onAction: (action: PaperAction) => void;
  /** 開いたときに打ってある文 */
  initialText: string;
  /** 打った文字（Markdown）が変わったとき */
  onTextChange: (text: string) => void;
}

/** ノートの紙。下から、打った文字、貼った画像、手書きの線の順に重ねる。 */
export function NotePaper({
  sheetRef,
  isPen,
  pen,
  onPenChange,
  history,
  onAction,
  initialText,
  onTextChange,
}: NotePaperProps) {
  const { strokes, images } = history.present;
  const lines = strokes.map(({ points }) => points);
  const { right, bottom } = extentOf(history.present);
  // 手書きの間は、道具が紙に重ならないように、紙を道具の下に置く
  let toolbarRoom = "0px";
  if (isPen) toolbarRoom = "3rem";

  let inkStyle = "pointer-events-none absolute inset-0 overflow-hidden";
  if (isPen) inkStyle = "absolute inset-0 overflow-hidden";

  return (
    <div className="relative flex min-h-0 flex-1 flex-col">
      {isPen && (
        <PenToolbar
          pen={pen}
          onPenChange={onPenChange}
          canUndo={history.past.length > 0}
          canRedo={history.future.length > 0}
          onUndo={() => onAction({ type: "undo" })}
          onRedo={() => onAction({ type: "redo" })}
        />
      )}
      <div className="min-h-0 flex-1 overflow-auto">
        <div style={{ height: toolbarRoom }} />
        <div
          ref={sheetRef}
          className="relative grid text-base leading-7"
          style={{
            ...RULED_PAPER,
            // 広げて右側に書いた線や画像は、幅を戻しても、横にスクロールして見られる
            minWidth: right * PAPER_UNIT,
            minHeight: `max(calc(100% - ${toolbarRoom}), ${bottom * PAPER_UNIT}px)`,
          }}
        >
          <Suspense fallback={<div />}>
            <MarkdownEditor
              label="メモ"
              initialText={initialText}
              onChange={onTextChange}
            />
          </Suspense>
          <div className="pointer-events-none absolute inset-0 overflow-hidden">
            <NoteImages
              images={images}
              isMovable={!isPen}
              onGrab={() => onAction({ type: "grab" })}
              onPlace={(id, place) => onAction({ type: "place", id, place })}
              onRemove={(id) => onAction({ type: "remove", id })}
            />
          </div>
          <div className={inkStyle}>
            <svg
              aria-hidden="true"
              viewBox="0 0 1 1"
              className="pointer-events-none absolute top-0 left-0 size-[352px] overflow-visible"
            >
              <PenStrokes strokes={strokes} />
            </svg>
            <WritingSurface
              label="ノートに手書きする所"
              surface="paper"
              strokes={lines}
              hidesStrokes
              onChange={(next) => onAction({ type: "write", lines: next, pen })}
            />
          </div>
        </div>
      </div>
    </div>
  );
}

/** 線と画像がある所の、右の端と下の端。何も無ければ 0 */
function extentOf({ strokes, images }: Paper) {
  const rights = images.map(({ x, width }) => x + width);
  const bottoms = images.map(({ y, width, ratio }) => y + width * ratio);
  if (strokes.length > 0) {
    const ink = boundsOf(strokes.map(({ points }) => points));
    rights.push(ink.left + ink.width);
    bottoms.push(ink.top + ink.height);
  }
  return { right: Math.max(0, ...rights), bottom: Math.max(0, ...bottoms) };
}
