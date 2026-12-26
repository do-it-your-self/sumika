import { Folder, X } from "lucide-react";
import { Link } from "react-router";
import type { DocumentDetail } from "../api";
import type { FolderUpload } from "./use-folder-uploads";

const TILE_STYLE =
  "grid h-full content-start justify-items-center gap-1 rounded-2xl p-3 text-center text-sm";

interface DocumentFoldersProps {
  documents: DocumentDetail[];
  uploads: FolderUpload[];
  onDismiss: (uploadId: number) => void;
}

/** 資料 1 件を 1 つのフォルダとして並べる。押すと、その資料を開く。送っているフォルダは、最後に並べる。 */
export function DocumentFolders({
  documents,
  uploads,
  onDismiss,
}: DocumentFoldersProps) {
  const sending = uploads.filter(({ isSending }) => isSending);
  const sent = documents.filter(
    ({ id }) => !sending.some(({ documentId }) => documentId === id),
  );

  return (
    <div className="grid gap-4">
      {uploads
        .filter(({ isSending }) => !isSending)
        .map((upload) => (
          <UploadProblems
            key={upload.id}
            upload={upload}
            onDismiss={() => onDismiss(upload.id)}
          />
        ))}
      {sent.length === 0 && sending.length === 0 && <p>資料はまだありません</p>}
      <ul className="grid grid-cols-2 gap-2 sm:grid-cols-3">
        {sent.map((document) => (
          <li key={document.id}>
            <Link
              to={String(document.id)}
              className={`${TILE_STYLE} hover:bg-panel`}
            >
              <FolderPicture />
              <span className="wrap-anywhere">{document.title}</span>
            </Link>
          </li>
        ))}
        {sending.map(({ id, name }) => (
          <li key={id} ref={showInView} className={TILE_STYLE}>
            <FolderPicture />
            <span className="wrap-anywhere">{name}</span>
            <span className="h-1 w-full overflow-hidden rounded-full bg-line/60">
              <span className="block h-full w-1/3 animate-sweep rounded-full bg-accent motion-reduce:w-full motion-reduce:animate-none" />
            </span>
            <span
              role="status"
              className="break-keep text-foreground/70 text-xs"
            >
              フォルダを
              <wbr />
              アップロード中
            </span>
          </li>
        ))}
      </ul>
    </div>
  );
}

/** 資料が多いと、送っているフォルダや知らせが画面の外に出るので、見える所まで動かす。 */
function showInView(element: HTMLElement | null) {
  element?.scrollIntoView({ block: "nearest" });
}

function FolderPicture() {
  return (
    <Folder
      aria-hidden="true"
      strokeWidth={1}
      className="size-16 fill-accent/20 text-accent"
    />
  );
}

/** 送れなかったものがあったフォルダの知らせ。閉じるまで残す。 */
function UploadProblems({
  upload: { name, problems },
  onDismiss,
}: {
  upload: FolderUpload;
  onDismiss: () => void;
}) {
  return (
    <div
      ref={showInView}
      role="alert"
      className="wrap-anywhere flex items-start gap-2 rounded-2xl bg-panel p-4 text-sm"
    >
      <div className="grid min-w-0 flex-1 gap-1">
        <p className="font-bold">「{name}」に、送れなかったものがあります</p>
        <ul className="max-h-40 overflow-y-auto text-alert">
          {problems.map((problem) => (
            <li key={problem}>{problem}</li>
          ))}
        </ul>
      </div>
      <button
        type="button"
        aria-label={`「${name}」の知らせを閉じる`}
        onClick={onDismiss}
        className="-mt-2 -mr-2 grid size-10 shrink-0 place-items-center rounded-full hover:bg-field"
      >
        <X aria-hidden="true" className="size-5" />
      </button>
    </div>
  );
}
