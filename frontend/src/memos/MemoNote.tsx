import {
  FoldHorizontal,
  ImagePlus,
  type LucideIcon,
  NotebookPen,
  PenLine,
  Type,
  UnfoldHorizontal,
} from "lucide-react";
import {
  type ComponentProps,
  type ReactNode,
  type SyntheticEvent,
  useEffect,
  useRef,
  useState,
} from "react";
import { DEFAULT_PEN } from "../handwriting/pen";
import { PAPER_UNIT } from "../handwriting/WritingSurface";
import { CollapsedHeader, PanelTitle } from "../viewing/panel-header";
import { loadImage } from "./load-image";
import { NotePaper } from "./NotePaper";
import type { NotePanel } from "./note-panel";
import { MAX_IMAGES, type PaperAction, type PaperHistory } from "./note-paper";

interface MemoNoteProps {
  panel: NotePanel;
  /** 見出しと紙の間に出す、囲んだ所の画像 */
  picture: ReactNode;
  /** 開いたときに打ってある文 */
  initialText: string;
  /** 打った文字（Markdown）が変わったとき */
  onTextChange: (text: string) => void;
  /** 紙に手書きした線と、貼った画像 */
  history: PaperHistory;
  onAction: (action: PaperAction) => void;
  /** 見出しの名前の右に置くもの。自動保存の様子 */
  saveMark: ReactNode;
  /** 紙の下に置くもの。残せないわけと、閉じる・消すボタン */
  children: ReactNode;
  /** 浮いたダイアログで Esc を押したとき */
  onEscape?: () => void;
}

/**
 * 右の列か、札のある所に浮いたダイアログに出すノート。同じ紙に、キーボードで文字（Markdown）を打ち、
 * 画像を貼り、「手書き」に切り替えると、上から線を書ける。
 * 見出しだけにしている間も、書いたものは残る。
 */
export function MemoNote({
  panel,
  picture,
  initialText,
  onTextChange,
  history,
  onAction,
  saveMark,
  children,
  onEscape,
}: MemoNoteProps) {
  const {
    isCollapsed,
    isWide,
    isFloating = false,
    onExpand,
    onToggleWide,
  } = panel;
  const noteRef = useRef<HTMLElement>(null);
  const [isPen, setIsPen] = useState(false);
  const [pen, setPen] = useState(DEFAULT_PEN);
  const [isUnreadable, setIsUnreadable] = useState(false);
  const sheetRef = useRef<HTMLDivElement>(null);
  const pickerRef = useRef<HTMLInputElement>(null);
  const { images } = history.present;
  const isFull = images.length >= MAX_IMAGES;
  let WidthIcon = UnfoldHorizontal;
  if (isWide) WidthIcon = FoldHorizontal;
  let pasteLabel = "画像を貼る";
  if (isFull) pasteLabel = `画像は ${MAX_IMAGES} 枚まで`;
  let height = "min-h-0 grow";
  if (isCollapsed) height = "min-h-14 grow-0";
  let frame = `w-88 max-w-full basis-0 rounded-2xl shadow-md motion-safe:animate-emerge motion-safe:transition-[flex-grow,min-height] motion-safe:duration-150 ${height}`;
  let role: "dialog" | undefined;
  if (isFloating) {
    // 札の所で大きくなっていたメモが、そのまま書けるようになったように見せる
    frame =
      "size-full rounded-3xl shadow-2xl motion-safe:transition-[scale] motion-safe:duration-150 starting:scale-90";
    role = "dialog";
  }

  // 浮いたダイアログは、開いたら選んで、すぐ Esc で閉じられるようにする
  useEffect(() => {
    if (isFloating) noteRef.current?.focus({ preventScroll: true });
  }, [isFloating]);
  useEffect(() => {
    if (!onEscape) return;
    function closeByKey({ key, isComposing, target }: KeyboardEvent) {
      // 日本語の変換をやめる Esc では閉じない
      if (key !== "Escape" || isComposing) return;
      // 押したボタンが押せなくなると、何も選んでいない状態（body）になる。
      // チャットなど、ほかの部品を使っているときの Esc では閉じない
      const isInNote = noteRef.current?.contains(target as Node);
      if (isInNote || target === document.body) onEscape?.();
    }
    document.addEventListener("keydown", closeByKey);
    return () => document.removeEventListener("keydown", closeByKey);
  }, [onEscape]);

  /** 紙の見えている所の上の端。長さの単位は、手書きの線と同じ */
  function visibleTop(): number {
    const sheet = sheetRef.current;
    const scroller = sheet?.parentElement;
    if (!sheet || !scroller) return 0;
    const hidden =
      scroller.getBoundingClientRect().top - sheet.getBoundingClientRect().top;
    return Math.max(0, hidden) / PAPER_UNIT;
  }

  async function paste(files: File[]) {
    setIsUnreadable(false);
    const top = visibleTop();
    const room = MAX_IMAGES - images.length;
    for (const [index, file] of files.slice(0, room).entries()) {
      try {
        const picture = await loadImage(file);
        // 重ねて貼っても、下の画像を掴めるように、少しずつずらす
        const shift = (images.length + index) * 0.05;
        onAction({
          type: "paste",
          image: {
            id: crypto.randomUUID(),
            x: 0.1 + shift,
            y: top + 0.15 + shift,
            width: 0.7,
            ...picture,
          },
        });
        // 貼った画像をすぐ動かせるように、文字を打つ方に戻す
        setIsPen(false);
      } catch {
        setIsUnreadable(true);
      }
    }
  }

  // 打つ欄が画像を文字として読み込まないように、先に受け取る
  function take(event: SyntheticEvent, data: DataTransfer | null) {
    const pictures = [...(data?.files ?? [])].filter(({ type }) =>
      type.startsWith("image/"),
    );
    if (pictures.length === 0) return;
    event.preventDefault();
    event.stopPropagation();
    void paste(pictures);
  }

  return (
    <section
      ref={noteRef}
      id="memo-note"
      data-tool-panel
      aria-label="メモのノート"
      role={role}
      tabIndex={-1}
      className={`pointer-events-auto flex flex-col overflow-hidden bg-panel text-sm outline-none ${frame}`}
      onPasteCapture={(event) => take(event, event.clipboardData)}
      onDropCapture={(event) => take(event, event.dataTransfer)}
      onDragOver={(event) => {
        if (event.dataTransfer.types.includes("Files")) event.preventDefault();
      }}
    >
      {isCollapsed && (
        <CollapsedHeader icon={NotebookPen} name="メモ" onExpand={onExpand} />
      )}
      <div hidden={isCollapsed} className="flex items-center p-1.5">
        <PanelTitle icon={NotebookPen} name="メモ" />
        {saveMark}
        <div className="ml-auto flex gap-1">
          <NoteButton
            icon={ImagePlus}
            label={pasteLabel}
            disabled={isFull}
            onClick={() => pickerRef.current?.click()}
          />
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
          {/* スマートフォンの幅では、広げる余地が無い。浮いたダイアログは、初めから広い */}
          {!isFloating && (
            <NoteButton
              icon={WidthIcon}
              label="横に広げる"
              aria-pressed={isWide}
              onClick={onToggleWide}
              className="max-sm:hidden"
            />
          )}
        </div>
        <input
          ref={pickerRef}
          type="file"
          accept="image/*"
          multiple
          hidden
          aria-label="貼る画像を選ぶ"
          onChange={(event) => {
            void paste([...(event.target.files ?? [])]);
            // 同じ画像をもう一度選べるようにする
            event.target.value = "";
          }}
        />
      </div>
      {/* 見出しだけにするときは、枠が縮み終えるまで、中身を残す */}
      <div
        hidden={isCollapsed}
        className="flex min-h-0 flex-1 flex-col motion-safe:transition-[display] motion-safe:transition-discrete motion-safe:duration-150"
      >
        {picture}
        <NotePaper
          initialText={initialText}
          sheetRef={sheetRef}
          isPen={isPen}
          pen={pen}
          onPenChange={setPen}
          history={history}
          onAction={onAction}
          onTextChange={onTextChange}
        />
        {isUnreadable && (
          <p role="alert" className="p-3 text-alert">
            画像を読み込めませんでした。JPEG か PNG の画像を選んでください
          </p>
        )}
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
