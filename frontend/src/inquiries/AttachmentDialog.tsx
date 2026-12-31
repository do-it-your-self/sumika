import { X } from "lucide-react";
import { useEffect, useId, useRef, useState } from "react";
import type { InquiryFileDetail, QuotedMemo } from "../api";
import { describeTime } from "../describe-time";
import { StrokesPicture } from "../handwriting/StrokesPicture";
import { MemoMarkdown } from "../memos/MemoMarkdown";
import { nameMemo } from "../memos/memo-name";
import { BlobImage } from "../photos/BlobImage";
import type { Attachment } from "./Attachments";
import { MemoThumbnail } from "./Attachments";
import { useAttachmentSource } from "./attachment-source";

interface AttachmentDialogProps {
  attachment: Attachment;
  onClose: () => void;
}

/** 添えたファイルか、引用したメモを、大きく開くダイアログ。 */
export function AttachmentDialog({
  attachment,
  onClose,
}: AttachmentDialogProps) {
  const dialogRef = useRef<HTMLDialogElement>(null);
  const titleId = useId();
  useEffect(() => dialogRef.current?.showModal(), []);

  let title = "";
  if (attachment.kind === "file") title = attachment.file.original_name;
  if (attachment.kind === "memo") title = nameMemo(attachment.memo.object);

  return (
    // biome-ignore lint/a11y/useKeyWithClickEvents: キーボードでは、Esc か「閉じる」で閉じる
    <dialog
      ref={dialogRef}
      aria-labelledby={titleId}
      onClose={onClose}
      onClick={(event) => {
        if (event.target === event.currentTarget) dialogRef.current?.close();
      }}
      className="m-auto h-[min(48rem,calc(100dvh-2rem))] max-h-none w-[min(64rem,calc(100%-2rem))] max-w-none overflow-hidden rounded-[18px] bg-background text-foreground backdrop:bg-black/40"
    >
      <div className="flex h-full flex-col">
        <div className="flex items-center gap-3 border-foreground/15 border-b py-2 pr-2 pl-6">
          <h2 id={titleId} className="min-w-0 flex-1 truncate font-bold">
            {title}
          </h2>
          <button
            type="button"
            aria-label="閉じる"
            onClick={() => dialogRef.current?.close()}
            className="grid size-11 place-items-center rounded-full outline-accent hover:bg-foreground/10"
          >
            <X aria-hidden="true" className="size-6" />
          </button>
        </div>
        <div className="min-h-0 flex-1 overflow-y-auto">
          {attachment.kind === "file" && <OpenedFile file={attachment.file} />}
          {attachment.kind === "memo" && <OpenedMemo memo={attachment.memo} />}
        </div>
      </div>
    </dialog>
  );
}

function OpenedFile({ file }: { file: InquiryFileDetail }) {
  const content = useAttachmentSource().useFile(file.id);
  const url = useBlobUrl(content.data);

  if (content.isError) {
    return (
      <p role="alert" className="p-6 text-alert">
        ファイルを開けませんでした。時間をおいて、もう一度開いてください
      </p>
    );
  }
  if (!url) return <p className="p-6 text-foreground/70">読み込んでいます</p>;
  if (file.content_type === "application/pdf") {
    return (
      <iframe src={url} title={file.original_name} className="size-full" />
    );
  }
  return (
    <img
      src={url}
      alt={file.original_name}
      className="size-full bg-black object-contain"
    />
  );
}

function OpenedMemo({ memo }: { memo: QuotedMemo }) {
  const picture = useAttachmentSource().useMemoPicture(
    memo.id,
    memo.has_edited_picture,
  );

  return (
    <div className="mx-auto grid max-w-3xl gap-4 p-6">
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

/** 画面で開ける、Blob の URL。閉じたら捨てる。 */
function useBlobUrl(blob: Blob | undefined) {
  const [url, setUrl] = useState<string>();
  useEffect(() => {
    if (!blob) return;
    const next = URL.createObjectURL(blob);
    setUrl(next);
    return () => URL.revokeObjectURL(next);
  }, [blob]);
  return url;
}
