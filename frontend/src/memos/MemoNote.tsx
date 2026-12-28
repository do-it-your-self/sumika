import {
  type LucideIcon,
  NotebookPen,
  PenLine,
  Type,
  Undo2,
} from "lucide-react";
import {
  type ComponentProps,
  lazy,
  type ReactNode,
  Suspense,
  useState,
} from "react";
import type { Stroke } from "../handwriting/strokes";
import { WritingSurface } from "../handwriting/WritingSurface";
import { CollapsedHeader, PanelTitle } from "../viewing/panel-header";

// 打つ欄の部品（CodeMirror）は大きいので、ノートを開くときに読み込む
const MarkdownEditor = lazy(() => import("./MarkdownEditor"));

/** 文字の 1 行の高さ（leading-7）ごとに引く罫線 */
const RULED_PAPER = {
  backgroundImage:
    "repeating-linear-gradient(transparent 0 calc(1.75rem - 1px), var(--color-line) 0 1.75rem)",
};

interface MemoNoteProps {
  /** 見出しだけにして、下のチャットに場所を譲る */
  isCollapsed: boolean;
  onExpand: () => void;
  /** 打った文字（Markdown）が変わったとき */
  onTextChange: (text: string) => void;
  /** 紙に手書きした線 */
  strokes: Stroke[];
  onStrokesChange: (strokes: Stroke[]) => void;
  /** 残している間は、書き足せない */
  isSaving: boolean;
  /** 紙の下に置くもの。残す、やめるのボタンと、うまくいかなかった知らせ */
  children: ReactNode;
}

/**
 * 右の列に出すノート。同じ紙に、キーボードで文字（Markdown）を打ち、
 * 「手書き」に切り替えると、上から線を書ける。
 * 見出しだけにしている間も、書いたものは残る。
 */
export function MemoNote({
  isCollapsed,
  onExpand,
  onTextChange,
  strokes,
  onStrokesChange,
  isSaving,
  children,
}: MemoNoteProps) {
  const [isPen, setIsPen] = useState(false);

  let inkStyle = "pointer-events-none absolute inset-0";
  if (isPen) inkStyle = "absolute inset-0";
  let height = "min-h-0 flex-1";
  if (isCollapsed) height = "flex-none";

  return (
    <section
      id="memo-note"
      aria-label="メモのノート"
      className={`pointer-events-auto flex w-88 max-w-full flex-col overflow-hidden rounded-2xl bg-panel text-sm shadow-md ${height}`}
    >
      {isCollapsed && (
        <CollapsedHeader icon={NotebookPen} name="メモ" onExpand={onExpand} />
      )}
      <div hidden={isCollapsed} className="flex min-h-0 flex-1 flex-col">
        <div className="flex items-center p-1.5">
          <PanelTitle icon={NotebookPen} name="メモ" />
          {/* 右に寄せるので、「1 本消す」が出ても、切り替えの 2 つは動かない */}
          <div className="ml-auto flex gap-1">
            {isPen && (
              <NoteButton
                icon={Undo2}
                label="1 本消す"
                disabled={strokes.length === 0 || isSaving}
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
          </div>
        </div>
        <div className="min-h-0 flex-1 overflow-y-auto">
          <div
            className="relative grid min-h-full text-base leading-7"
            style={RULED_PAPER}
          >
            <Suspense fallback={<div />}>
              <MarkdownEditor
                label="メモ"
                isReadOnly={isSaving}
                onChange={onTextChange}
              />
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
        <div className="grid gap-2 p-3">{children}</div>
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
