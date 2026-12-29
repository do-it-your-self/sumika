import {
  FoldHorizontal,
  type LucideIcon,
  NotebookPen,
  PenLine,
  Type,
  Undo2,
  UnfoldHorizontal,
} from "lucide-react";
import {
  type ComponentProps,
  lazy,
  type ReactNode,
  Suspense,
  useState,
} from "react";
import { boundsOf, type Stroke } from "../handwriting/strokes";
import { PAPER_UNIT, WritingSurface } from "../handwriting/WritingSurface";
import { CollapsedHeader, PanelTitle } from "../viewing/panel-header";
import type { NotePanel } from "./note-panel";

// 打つ欄の部品（CodeMirror）は大きいので、ノートを開くときに読み込む
const MarkdownEditor = lazy(() => import("./MarkdownEditor"));

/** 文字の 1 行の高さ（leading-7）ごとに引く罫線 */
const RULED_PAPER = {
  backgroundImage:
    "repeating-linear-gradient(transparent 0 calc(1.75rem - 1px), var(--color-line) 0 1.75rem)",
};

interface MemoNoteProps {
  panel: NotePanel;
  /** 打った文字（Markdown）が変わったとき */
  onTextChange: (text: string) => void;
  /** 紙に手書きした線 */
  strokes: Stroke[];
  onStrokesChange: (strokes: Stroke[]) => void;
  /** 見出しの名前の右に置くもの。自動保存の様子 */
  saveMark: ReactNode;
  /** 紙の下に置くもの。残せないわけ */
  children: ReactNode;
}

/**
 * 右の列に出すノート。同じ紙に、キーボードで文字（Markdown）を打ち、
 * 「手書き」に切り替えると、上から線を書ける。
 * 見出しだけにしている間も、書いたものは残る。
 */
export function MemoNote({
  panel,
  onTextChange,
  strokes,
  onStrokesChange,
  saveMark,
  children,
}: MemoNoteProps) {
  const { isCollapsed, isWide, onExpand, onToggleWide } = panel;
  const [isPen, setIsPen] = useState(false);
  let WidthIcon = UnfoldHorizontal;
  if (isWide) WidthIcon = FoldHorizontal;

  let inkStyle = "pointer-events-none absolute inset-0";
  if (isPen) inkStyle = "absolute inset-0";
  let height = "min-h-0 grow";
  if (isCollapsed) height = "min-h-14 grow-0";
  // 広げて右側に書いた線は、幅を戻しても、横にスクロールして見られる
  let inkWidth = 0;
  if (strokes.length > 0) {
    const { left, width } = boundsOf(strokes);
    inkWidth = (left + width) * PAPER_UNIT;
  }

  return (
    <section
      id="memo-note"
      data-tool-panel
      aria-label="メモのノート"
      className={`pointer-events-auto flex w-88 max-w-full basis-0 flex-col overflow-hidden rounded-2xl bg-panel text-sm shadow-md motion-safe:animate-emerge motion-safe:transition-[flex-grow,min-height] motion-safe:duration-150 ${height}`}
    >
      {isCollapsed && (
        <CollapsedHeader icon={NotebookPen} name="メモ" onExpand={onExpand} />
      )}
      <div hidden={isCollapsed} className="flex items-center p-1.5">
        <PanelTitle icon={NotebookPen} name="メモ" />
        {saveMark}
        {/* 右に寄せるので、「1 本消す」が出ても、右の 3 つは動かない */}
        <div className="ml-auto flex gap-1">
          {isPen && (
            <NoteButton
              icon={Undo2}
              label="1 本消す"
              disabled={strokes.length === 0}
              onClick={() => onStrokesChange(strokes.slice(0, -1))}
            />
          )}
          <NoteButton
            icon={Type}
            label="文字を打つ"
            aria-pressed={!isPen}
            onClick={() => setIsPen(false)}
          />
          <NoteButton
            icon={PenLine}
            label="手書きする"
            aria-pressed={isPen}
            onClick={() => setIsPen(true)}
          />
          {/* スマートフォンの幅では、広げる余地が無い */}
          <NoteButton
            icon={WidthIcon}
            label="横に広げる"
            aria-pressed={isWide}
            onClick={onToggleWide}
            className="max-sm:hidden"
          />
        </div>
      </div>
      {/* 見出しだけにするときは、枠が縮み終えるまで、中身を残す */}
      <div
        hidden={isCollapsed}
        className="flex min-h-0 flex-1 flex-col motion-safe:transition-[display] motion-safe:transition-discrete motion-safe:duration-150"
      >
        <div className="min-h-0 flex-1 overflow-auto">
          <div
            className="relative grid min-h-full text-base leading-7"
            style={{ ...RULED_PAPER, minWidth: inkWidth }}
          >
            <Suspense fallback={<div />}>
              <MarkdownEditor label="メモ" onChange={onTextChange} />
            </Suspense>
            <div className={inkStyle}>
              <WritingSurface
                label="ノートに手書きする所"
                surface="paper"
                strokes={strokes}
                onChange={onStrokesChange}
              />
            </div>
          </div>
        </div>
        {children}
      </div>
    </section>
  );
}

interface NoteButtonProps extends ComponentProps<"button"> {
  icon: LucideIcon;
  label: string;
}

function NoteButton({
  icon: Icon,
  label,
  className = "",
  ...props
}: NoteButtonProps) {
  return (
    <button
      type="button"
      aria-label={label}
      title={label}
      className={`grid size-11 place-content-center rounded-full enabled:not-aria-pressed:hover:bg-foreground/10 disabled:opacity-40 aria-pressed:bg-accent aria-pressed:text-background ${className}`}
      {...props}
    >
      <Icon aria-hidden="true" className="size-5" />
    </button>
  );
}
