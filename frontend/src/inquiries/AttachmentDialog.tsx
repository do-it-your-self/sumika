import { X } from "lucide-react";
import { useEffect, useId, useRef } from "react";
import { type Attachment, nameAttachment } from "./Attachments";
import { FileView } from "./FileView";
import { MemoView } from "./MemoView";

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
            {nameAttachment(attachment)}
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
          {attachment.kind === "file" && <FileView file={attachment.file} />}
          {attachment.kind === "memo" && <MemoView memo={attachment.memo} />}
        </div>
      </div>
    </dialog>
  );
}
