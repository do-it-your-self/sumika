import { Check } from "lucide-react";
import { useState } from "react";
import type { MemoDetail } from "../api";
import { MemoDialog } from "../memos/MemoDialog";
import { nameMemo } from "../memos/memo-name";
import { MemoThumbnail } from "./Attachments";

interface MemoPickerProps {
  /** 選べるメモ。この物件に残したもの */
  memos: MemoDetail[];
  /** もう引用しているメモ */
  chosenIds: number[];
  /** 1 回に引用できる数 */
  limit: number;
  onChoose: (ids: number[]) => void;
  onClose: () => void;
}

/** 引用するメモを選ぶダイアログ。「引用する」を押すまでは、引用するメモは変わらない。 */
export function MemoPicker({
  memos,
  chosenIds,
  limit,
  onChoose,
  onClose,
}: MemoPickerProps) {
  const [picked, setPicked] = useState(chosenIds);
  const isFull = picked.length >= limit;

  function toggle(id: number) {
    if (picked.includes(id)) {
      setPicked(picked.filter((other) => other !== id));
      return;
    }
    setPicked([...picked, id]);
  }

  function choose() {
    onChoose(picked);
    onClose();
  }

  return (
    <MemoDialog
      title="引用するメモを選ぶ"
      onClose={onClose}
      footer={
        <>
          {/* 引用できる数に達したときだけ、ほかのメモを選べない理由を出す */}
          {isFull && (
            <p className="text-foreground/70 text-sm">
              メモは、1 回に {limit} つまで引用できます
            </p>
          )}
          <button
            type="button"
            onClick={choose}
            className="rounded-full bg-accent px-6 py-2.5 font-bold text-background"
          >
            引用する
          </button>
        </>
      }
    >
      <ul className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        {memos.map((memo) => {
          const isPicked = picked.includes(memo.id);
          return (
            <li key={memo.id}>
              <button
                type="button"
                aria-pressed={isPicked}
                disabled={isFull && !isPicked}
                onClick={() => toggle(memo.id)}
                className="relative block w-full overflow-hidden rounded-lg border border-line bg-panel text-left outline-accent hover:border-accent disabled:opacity-40 aria-pressed:outline-3"
              >
                <MemoThumbnail memoId={memo.id} className="aspect-4/3 w-full" />
                <span className="grid gap-1 px-4 py-3">
                  <span className="truncate">{nameMemo(memo.object)}</span>
                  {memo.text.trim() && (
                    <span className="line-clamp-2 whitespace-pre-line text-foreground/70 text-sm">
                      {memo.text}
                    </span>
                  )}
                </span>
                {isPicked && (
                  <span className="absolute top-2 right-2 grid size-8 place-items-center rounded-full bg-accent text-background">
                    <Check aria-hidden="true" className="size-5" />
                  </span>
                )}
              </button>
            </li>
          );
        })}
      </ul>
    </MemoDialog>
  );
}
