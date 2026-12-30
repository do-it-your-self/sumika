import { useQuery } from "@tanstack/react-query";
import type { MemoDetail } from "../api";
import { getMemoPictureOptions } from "../api/@tanstack/react-query.gen";
import { StrokesPicture } from "../handwriting/StrokesPicture";
import { BlobImage } from "../photos/BlobImage";
import { MemoImage } from "./MemoImage";
import { MemoMarkdown } from "./MemoMarkdown";
import { MemoThumbnail } from "./MemoThumbnail";
import { nameMemo } from "./memo-name";

const PICTURE_STYLE = "h-80 w-full shrink-0 bg-black object-contain";

interface MemoPreviewProps {
  memo: MemoDetail;
  /** false の間は、縮んで消える */
  isShown: boolean;
  onOpen: () => void;
}

/** 札が、その場所で大きくなったメモ。読むだけで、どこを押しても開いて書き足せる。 */
export function MemoPreview({ memo, isShown, onOpen }: MemoPreviewProps) {
  return (
    <section
      aria-label="メモのプレビュー"
      data-memo-id={memo.id}
      hidden={!isShown}
      className="pointer-events-auto relative flex max-h-[48rem] w-[min(40rem,80vw)] flex-col overflow-hidden rounded-3xl bg-panel shadow-2xl motion-safe:transition-[display,scale,opacity] motion-safe:transition-discrete motion-safe:duration-200 starting:scale-20 starting:opacity-0 [&[hidden]]:pointer-events-none [&[hidden]]:scale-20 [&[hidden]]:opacity-0"
    >
      {memo.has_edited_picture && <EditedPicture memoId={memo.id} />}
      {!memo.has_edited_picture && (
        <MemoThumbnail memoId={memo.id} className={PICTURE_STYLE} />
      )}
      <div className="grid min-h-0 content-start gap-3 overflow-hidden px-5 py-4 text-base leading-7">
        <h2 className="font-bold">{nameMemo(memo.object)}</h2>
        {memo.text.trim() && (
          <p className="wrap-break-word">
            <MemoMarkdown text={memo.text} />
          </p>
        )}
        {memo.images.length > 0 && (
          <div className="flex flex-wrap gap-2">
            {memo.images.map(({ id }) => (
              <MemoImage
                key={id}
                memoId={memo.id}
                imageId={id}
                className="h-32 w-auto rounded-lg"
              />
            ))}
          </div>
        )}
        {memo.note_strokes.length > 0 && (
          <StrokesPicture strokes={memo.note_strokes} className="h-40 w-full" />
        )}
      </div>
      {/* ボタンを、メモの全体に広げる */}
      <button
        type="button"
        onClick={onOpen}
        className="shrink-0 px-5 pb-4 text-left text-foreground/70 text-sm after:absolute after:inset-0"
      >
        クリックで編集
      </button>
    </section>
  );
}

/** AI が作った画像を残したメモは、作った方を出す。 */
function EditedPicture({ memoId }: { memoId: number }) {
  const { data } = useQuery(
    getMemoPictureOptions({ path: { memo_id: memoId, version: "edited" } }),
  );
  return (
    <BlobImage
      image={data}
      label="AI が作ったイメージ"
      className={PICTURE_STYLE}
    />
  );
}
