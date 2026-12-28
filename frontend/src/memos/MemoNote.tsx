import { type LucideIcon, PenLine, Type, Undo2 } from "lucide-react";
import {
  type ComponentProps,
  type ReactNode,
  useEffect,
  useRef,
  useState,
} from "react";
import type { Stroke } from "../handwriting/strokes";
import { WritingSurface } from "../handwriting/WritingSurface";

/** 文字の 1 行の高さ（leading-7）ごとに引く罫線 */
const RULED_PAPER = {
  backgroundImage:
    "repeating-linear-gradient(transparent 0 calc(1.75rem - 1px), var(--color-line) 0 1.75rem)",
};

interface MemoNoteProps {
  /** Markdown の文字 */
  text: string;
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
 * 画面の右に出すノート。同じ紙に、キーボードで文字（Markdown）を打ち、
 * 「手書き」に切り替えると、上から線を書ける。
 */
export function MemoNote({
  text,
  onTextChange,
  strokes,
  onStrokesChange,
  isSaving,
  children,
}: MemoNoteProps) {
  const [isPen, setIsPen] = useState(false);

  // 開いたら、すぐに打ち始められる
  const inputRef = useRef<HTMLTextAreaElement>(null);
  useEffect(() => {
    inputRef.current?.focus({ preventScroll: true });
  }, []);

  let inkStyle = "pointer-events-none absolute inset-0";
  if (isPen) inkStyle = "absolute inset-0";

  return (
    <section
      id="memo-note"
      aria-label="メモのノート"
      // 幅が足りない画面では、下の中央のツールバーの上で止める
      className="absolute top-4 right-4 bottom-24 z-20 flex w-[min(22rem,calc(100%-2rem))] flex-col overflow-hidden rounded-2xl bg-panel text-sm shadow-md xl:bottom-4"
    >
      <div className="flex items-center gap-1 p-1.5">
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
        {isPen && (
          <NoteButton
            icon={Undo2}
            label="1 本消す"
            className="ml-auto"
            disabled={strokes.length === 0 || isSaving}
            onClick={() => onStrokesChange(strokes.slice(0, -1))}
          />
        )}
      </div>
      <div className="min-h-0 flex-1 overflow-y-auto">
        <div
          className="relative grid min-h-full px-4 text-base leading-7"
          style={RULED_PAPER}
        >
          {/* 入力欄の高さを、打った文字の高さに合わせて伸ばすための、同じ文字の影 */}
          <div
            aria-hidden="true"
            className="wrap-break-word invisible whitespace-pre-wrap [grid-area:1/1]"
          >
            {`${text}\n`}
          </div>
          <textarea
            ref={inputRef}
            aria-label="メモ"
            value={text}
            readOnly={isSaving}
            onChange={({ target }) => onTextChange(target.value)}
            className="wrap-break-word resize-none overflow-hidden bg-transparent outline-none [grid-area:1/1]"
          />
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
