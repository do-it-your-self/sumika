import { ArrowLeft, StickyNote, X } from "lucide-react";
import type { InquiryFileDetail, InquiryRoom } from "../api";
import { describeTime } from "../describe-time";
import {
  type Attachment,
  FileIcon,
  MemoThumbnail,
  nameAttachment,
  type OpenAttachment,
} from "../inquiries/Attachments";
import { useAttachmentSource } from "../inquiries/attachment-source";
import { FileView } from "../inquiries/FileView";
import { MemoView } from "../inquiries/MemoView";
import { nameMemo } from "../memos/memo-name";
import { BlobImage } from "../photos/BlobImage";
import { ColumnResizer } from "./ColumnResizer";
import { COLUMN_HEADER } from "./column-header";

interface RoomAttachmentsProps {
  room: InquiryRoom;
  onOpen: OpenAttachment;
  /** 列の幅（px） */
  width: number;
  /** 左の仕切りで幅を変えたとき */
  onResize: (width: number, save: boolean) => void;
  /** 見出しの「閉じる」を押したとき */
  onClose: () => void;
  /** 列の中で開いているファイルかメモ。一覧を出しているときは無い */
  viewing?: Attachment;
  /** 開いているファイルかメモから、一覧に戻るとき */
  onBack: () => void;
}

/**
 * やり取りに引用されたメモと、添えられたファイル。新しい順に並べ、押すと開く。
 * 押したファイルとメモは、一覧の代わりに、この列いっぱいに出す。
 */
export function RoomAttachments({
  room,
  onOpen,
  width,
  onResize,
  onClose,
  viewing,
  onBack,
}: RoomAttachmentsProps) {
  const newestFirst = [...room.messages].reverse();
  const memos = newestFirst.flatMap((message) =>
    message.memos.map((memo) => ({ memo, sentAt: message.created_at })),
  );
  const files = newestFirst.flatMap((message) =>
    message.files.map((file) => ({ file, sentAt: message.created_at })),
  );

  return (
    <aside
      aria-label="メモとファイル"
      style={{ width }}
      className="relative flex min-h-0 shrink-0 flex-col border-line border-l text-sm max-xl:hidden"
    >
      <ColumnResizer width={width} onResize={onResize} />
      <div className={COLUMN_HEADER}>
        {viewing && (
          <>
            <button
              type="button"
              aria-label="メモとファイルの一覧に戻る"
              title="メモとファイルの一覧に戻る"
              onClick={onBack}
              // アイコンの左端を、一覧のときの付箋のアイコンにそろえる
              className="-ml-2 grid size-8 shrink-0 place-items-center rounded-lg hover:bg-foreground/10"
            >
              <ArrowLeft aria-hidden="true" className="size-4" />
            </button>
            <h2 className="min-w-0 flex-1 truncate">
              {nameAttachment(viewing)}
            </h2>
          </>
        )}
        {!viewing && (
          <>
            <StickyNote aria-hidden="true" className="size-4 shrink-0" />
            <h2 className="min-w-0 flex-1 truncate">メモとファイル</h2>
          </>
        )}
        <button
          type="button"
          aria-label="メモとファイルを閉じる"
          title="メモとファイルを閉じる"
          onClick={onClose}
          // ボタンの右端を、ほかの列の文字の余白にそろえる
          className="-mr-2 grid size-8 shrink-0 place-items-center rounded-lg hover:bg-foreground/10"
        >
          <X aria-hidden="true" className="size-[18px]" />
        </button>
      </div>
      {/* 見出しの下の地は、画面のいちばん後ろの背景と、やり取りの背景のあいだの明るさにする */}
      {viewing?.kind === "file" && (
        <div className="min-h-0 flex-1 bg-paper-mid">
          <FileView key={viewing.file.id} file={viewing.file} />
        </div>
      )}
      {viewing?.kind === "memo" && (
        <div className="min-h-0 flex-1 overflow-y-auto bg-paper-mid">
          <MemoView key={viewing.memo.id} memo={viewing.memo} />
        </div>
      )}
      <div
        hidden={viewing !== undefined}
        className="flex min-h-0 flex-1 flex-col gap-4 overflow-y-auto bg-paper-mid p-4"
      >
        {memos.length === 0 && files.length === 0 && (
          <p className="text-foreground/70">
            引用されたメモや、添えられたファイルはまだありません
          </p>
        )}
        {memos.length > 0 && (
          <section aria-label="引用されたメモ" className="grid gap-2">
            <h3 className="text-foreground/70">メモ</h3>
            <ul className="grid grid-cols-2 gap-2">
              {memos.map(({ memo, sentAt }) => (
                <li key={memo.id}>
                  <button
                    type="button"
                    onClick={() => onOpen({ kind: "memo", memo })}
                    className="grid w-full gap-1 overflow-hidden rounded-lg border border-line bg-panel text-left hover:border-accent"
                  >
                    <MemoThumbnail
                      memoId={memo.id}
                      className="aspect-4/3 w-full"
                    />
                    <span className="grid px-2 pb-1.5">
                      <span className="truncate">{nameMemo(memo.object)}</span>
                      <span className="text-foreground/70 text-xs">
                        {describeTime(sentAt)}
                      </span>
                    </span>
                  </button>
                </li>
              ))}
            </ul>
          </section>
        )}
        {files.length > 0 && (
          <section aria-label="添えられたファイル" className="grid gap-2">
            <h3 className="text-foreground/70">ファイル</h3>
            <ul className="grid gap-1">
              {files.map(({ file, sentAt }) => (
                <li key={file.id}>
                  <button
                    type="button"
                    onClick={() => onOpen({ kind: "file", file })}
                    className="flex w-full items-center gap-3 rounded-lg p-2 text-left hover:bg-field"
                  >
                    <FilePreview file={file} />
                    <span className="grid min-w-0">
                      <span className="truncate">{file.original_name}</span>
                      <span className="text-foreground/70 text-xs">
                        {describeTime(sentAt)}
                      </span>
                    </span>
                  </button>
                </li>
              ))}
            </ul>
          </section>
        )}
      </div>
    </aside>
  );
}

/** 画像は中身を小さく出し、PDF は印を出す。 */
function FilePreview({ file }: { file: InquiryFileDetail }) {
  if (file.content_type === "application/pdf") {
    return (
      <span className="grid size-12 shrink-0 place-items-center rounded bg-field">
        <FileIcon contentType={file.content_type} />
      </span>
    );
  }
  return <ImagePreview file={file} />;
}

function ImagePreview({ file }: { file: InquiryFileDetail }) {
  const { data } = useAttachmentSource().useFile(file.id);
  return (
    <BlobImage
      image={data}
      className="size-12 shrink-0 rounded bg-field object-cover"
    />
  );
}
