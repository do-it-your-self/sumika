import type { QuotedMemo } from "../api";
import { describeTime } from "../describe-time";
import { StrokesPicture } from "../handwriting/StrokesPicture";
import { MemoMarkdown } from "../memos/MemoMarkdown";
import { BlobImage } from "../photos/BlobImage";
import { MemoThumbnail } from "./Attachments";
import { useAttachmentSource } from "./attachment-source";

/** 引用したメモの、画面の画像、AI が作った画像、文、貼った画像、手書き。 */
export function MemoView({ memo }: { memo: QuotedMemo }) {
  const picture = useAttachmentSource().useMemoPicture(
    memo.id,
    memo.has_edited_picture,
  );

  return (
    <div className="mx-auto grid max-w-3xl gap-4 p-4">
      <MemoThumbnail
        memoId={memo.id}
        className="aspect-4/3 w-full rounded-lg"
      />
      {memo.has_edited_picture && (
        <figure className="grid gap-1">
          <BlobImage
            image={picture.data}
            label="AI が作ったイメージ"
            className="aspect-video w-full rounded-lg bg-black object-contain"
          />
          <figcaption className="text-foreground/70 text-sm">
            AI が作ったイメージ
          </figcaption>
        </figure>
      )}
      {memo.text.trim() && (
        <div className="wrap-break-word">
          <MemoMarkdown text={memo.text} />
        </div>
      )}
      {memo.images.length > 0 && (
        <div className="flex flex-wrap gap-2">
          {memo.images.map(({ id }) => (
            <NoteImage key={id} memoId={memo.id} imageId={id} />
          ))}
        </div>
      )}
      {memo.note_strokes.length > 0 && (
        <StrokesPicture strokes={memo.note_strokes} className="h-40 w-full" />
      )}
      <p className="text-foreground/70 text-sm">
        {describeTime(memo.created_at)}
      </p>
    </div>
  );
}

function NoteImage({ memoId, imageId }: { memoId: number; imageId: string }) {
  const { data } = useAttachmentSource().useMemoImage(memoId, imageId);
  return (
    <BlobImage
      image={data}
      label="貼った画像"
      className="h-40 w-auto rounded"
    />
  );
}
