import { FileText, ImageIcon } from "lucide-react";
import type { InquiryFileDetail, QuotedMemo } from "../api";
import { nameMemo } from "../memos/memo-name";
import { BlobImage } from "../photos/BlobImage";
import { useAttachmentSource } from "./attachment-source";

/** 開いて見る、添えたファイルか、引用したメモ。 */
export type Attachment =
  | { kind: "file"; file: InquiryFileDetail }
  | { kind: "memo"; memo: QuotedMemo };

export type OpenAttachment = (attachment: Attachment) => void;

/** 開いたときの題。ファイルはファイル名、メモは書いた物から付けた呼び名。 */
export function nameAttachment(attachment: Attachment) {
  if (attachment.kind === "file") return attachment.file.original_name;
  return nameMemo(attachment.memo.object);
}

interface MessageAttachmentsProps {
  files: InquiryFileDetail[];
  memos: QuotedMemo[];
  onOpen: OpenAttachment;
}

/** 文に添えたファイルと、引用したメモ。押すと開く。 */
export function MessageAttachments({
  files,
  memos,
  onOpen,
}: MessageAttachmentsProps) {
  if (files.length === 0 && memos.length === 0) return null;
  return (
    <ul className="flex flex-wrap gap-2 group-data-[own=true]:justify-end">
      {memos.map((memo) => (
        <li key={`memo-${memo.id}`}>
          <button
            type="button"
            onClick={() => onOpen({ kind: "memo", memo })}
            className="grid w-36 gap-1 overflow-hidden rounded-lg border border-line bg-panel text-left hover:border-accent"
          >
            <MemoThumbnail memoId={memo.id} className="aspect-4/3 w-full" />
            <span className="truncate px-2 pb-1.5 text-xs">
              {nameMemo(memo.object)}
            </span>
          </button>
        </li>
      ))}
      {files.map((file) => (
        <li key={`file-${file.id}`}>
          <button
            type="button"
            onClick={() => onOpen({ kind: "file", file })}
            className="flex max-w-56 items-center gap-2 rounded-lg border border-line bg-panel px-3 py-2 text-left hover:border-accent"
          >
            <FileIcon contentType={file.content_type} />
            <span className="truncate">{file.original_name}</span>
          </button>
        </li>
      ))}
    </ul>
  );
}

export function FileIcon({ contentType }: { contentType: string }) {
  if (contentType === "application/pdf") {
    return <FileText aria-hidden="true" className="size-4 shrink-0" />;
  }
  return <ImageIcon aria-hidden="true" className="size-4 shrink-0" />;
}

interface MemoThumbnailProps {
  memoId: number;
  className: string;
}

/** 引用したメモの、囲んだ所の画像。 */
export function MemoThumbnail({ memoId, className }: MemoThumbnailProps) {
  const { data } = useAttachmentSource().useMemoThumbnail(memoId);
  return (
    <BlobImage
      image={data}
      label="囲んだ所"
      className={`bg-black object-contain ${className}`}
    />
  );
}
