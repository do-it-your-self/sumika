import { X } from "lucide-react";
import { useEffect, useId, useRef } from "react";
import type { ShowPlace } from "./MemoList";
import { OwnMemoList } from "./OwnMemoList";

interface MemoListDialogProps {
  onClose: () => void;
  onShowPlace: ShowPlace;
}

/** 内見を離れずに、残したメモを見返すダイアログ。中身は、ホームの「メモの一覧」と同じ。 */
export function MemoListDialog({ onClose, onShowPlace }: MemoListDialogProps) {
  const dialogRef = useRef<HTMLDialogElement>(null);
  const titleId = useId();

  useEffect(() => dialogRef.current?.showModal(), []);

  return (
    // 読み込みの前後で大きさが変わらないように、高さを決めておく
    <dialog
      ref={dialogRef}
      aria-labelledby={titleId}
      onClose={onClose}
      className="m-auto h-[min(48rem,calc(100dvh-2rem))] max-h-none w-[min(72rem,calc(100%-2rem))] max-w-none rounded-2xl bg-background text-foreground backdrop:bg-black/40"
    >
      <div className="sticky top-0 z-10 flex items-center justify-between bg-background px-6 py-4">
        <h2 id={titleId} className="font-bold text-2xl">
          メモの一覧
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
      <div className="px-6 pb-6">
        <OwnMemoList onShowPlace={onShowPlace} />
      </div>
    </dialog>
  );
}
