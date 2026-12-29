import { X } from "lucide-react";
import { useEffect, useId, useRef } from "react";
import type { ShowPlace } from "./MemoList";
import { OwnMemoList } from "./OwnMemoList";

interface MemoListDialogProps {
  onClose: () => void;
  onShowPlace: ShowPlace;
}

/** 内見を離れずに、残したメモを見返すダイアログ。中身は、ホームの「メモ一覧」と同じ。 */
export function MemoListDialog({ onClose, onShowPlace }: MemoListDialogProps) {
  const dialogRef = useRef<HTMLDialogElement>(null);
  // 中で押してから外で離したときに、閉じないようにする
  const isPressedOutside = useRef(false);
  const titleId = useId();

  useEffect(() => dialogRef.current?.showModal(), []);

  return (
    // 読み込みの前後で大きさが変わらないように、高さを決めておく。
    // 中身が全面を覆うので、dialog そのものを押せるのは、外の暗い所だけになる
    // biome-ignore lint/a11y/useKeyWithClickEvents: キーボードでは、Esc か「閉じる」で閉じる
    <dialog
      ref={dialogRef}
      aria-labelledby={titleId}
      onClose={onClose}
      onPointerDown={(event) => {
        isPressedOutside.current = event.target === event.currentTarget;
      }}
      onClick={(event) => {
        if (event.target !== event.currentTarget) return;
        if (isPressedOutside.current) dialogRef.current?.close();
      }}
      className="m-auto h-[min(48rem,calc(100dvh-2rem))] max-h-none w-[min(72rem,calc(100%-2rem))] max-w-none overflow-hidden rounded-2xl bg-background text-foreground backdrop:bg-black/40"
    >
      <div className="flex h-full flex-col">
        <div className="flex items-center justify-between border-foreground/15 border-b px-6 py-4">
          <h2 id={titleId} className="font-bold text-2xl">
            メモ一覧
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
        <div className="min-h-0 flex-1 overflow-y-auto p-6">
          <OwnMemoList onShowPlace={onShowPlace} />
        </div>
      </div>
    </dialog>
  );
}
