import { useQueryClient } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import { createPortal } from "react-dom";
import type { CircledPlace } from "../api";
import { Handwriting } from "../handwriting/Handwriting";
import type { Stroke } from "../handwriting/strokes";
import type { SplatScene } from "../house-viewer/splat-scene";
import { composeMemo } from "./compose-memo";
import { MemoNote } from "./MemoNote";
import { CREATION_KEY, type useMemos } from "./use-memos";

interface MemoWriterProps {
  propertyId: number;
  scene: SplatScene;
  /** 家の画面の上の線。囲みをメモにするときの、囲んだ線。囲まずに書くときは空 */
  firstStrokes: Stroke[];
  /** メモにする囲み。囲まずに書くときは無い */
  circled?: CircledPlace;
  creation: ReturnType<typeof useMemos>["creation"];
  onDraftChange: (hasDraft: boolean) => void;
  onClose: (isSaved: boolean) => void;
  /** ノートを置く所（右の列） */
  notePlace: HTMLElement | null;
  /** ノートを見出しだけにしている */
  isNoteCollapsed: boolean;
  onExpandNote: () => void;
}

/** 止めた画面の右のノートに書き、残すか、やめるかを選ぶ。 */
export function MemoWriter({
  propertyId,
  scene,
  firstStrokes,
  circled,
  creation,
  onDraftChange,
  onClose,
  notePlace,
  isNoteCollapsed,
  onExpandNote,
}: MemoWriterProps) {
  const queryClient = useQueryClient();
  const [text, setText] = useState("");
  const [noteStrokes, setNoteStrokes] = useState<Stroke[]>([]);
  const [isOutsideHouse, setIsOutsideHouse] = useState(false);

  // 前に残せなかったことを、書き始めに出さない
  const { reset } = creation;
  useEffect(() => reset(), [reset]);

  function write(nextText: string, nextStrokes: Stroke[]) {
    // 送っている間に書き足すと、残らない所ができる
    if (creation.isPending) return;
    setText(nextText);
    setNoteStrokes(nextStrokes);
    onDraftChange(nextText.trim() !== "" || nextStrokes.length > 0);
    setIsOutsideHouse(false);
  }

  function save() {
    // ボタンが押せなくなる前に、もう一度押されることがある
    if (queryClient.isMutating({ mutationKey: CREATION_KEY })) return;
    const memo = composeMemo(
      scene,
      { strokes: firstStrokes, text, note_strokes: noteStrokes },
      circled,
    );
    setIsOutsideHouse(!memo);
    if (!memo) return;
    creation.mutate(
      { path: { property_id: propertyId }, body: memo },
      { onSuccess: () => onClose(true) },
    );
  }

  let failure: string | undefined;
  if (isOutsideHouse) {
    failure = "家が写っていない所です。家の方を向いてから書いてください";
  } else if (creation.isError) {
    failure =
      "メモを残せませんでした。通信の状態を確かめて、もう一度試してください";
  }
  const isEmpty =
    firstStrokes.length === 0 && text.trim() === "" && noteStrokes.length === 0;

  return (
    <>
      {/* 囲んだ所は、どこのメモかが分かるように、家の上に残して見せる */}
      <div className="pointer-events-none absolute inset-0 overflow-hidden">
        <svg
          aria-hidden="true"
          viewBox="-0.5 -0.5 1 1"
          className="absolute left-1/2 h-full -translate-x-1/2 overflow-visible"
        >
          <Handwriting strokes={firstStrokes} />
        </svg>
      </div>
      {notePlace &&
        createPortal(
          <MemoNote
            isCollapsed={isNoteCollapsed}
            onExpand={onExpandNote}
            onTextChange={(next) => write(next, noteStrokes)}
            strokes={noteStrokes}
            onStrokesChange={(next) => write(text, next)}
            isSaving={creation.isPending}
          >
            {failure && (
              <p role="alert" className="text-alert">
                {failure}
              </p>
            )}
            <div className="flex gap-2">
              <button
                type="button"
                disabled={isEmpty || creation.isPending}
                onClick={save}
                className="flex-1 rounded-full bg-accent font-bold text-background leading-11 disabled:opacity-60"
              >
                残す
              </button>
              <button
                type="button"
                disabled={creation.isPending}
                onClick={() => onClose(false)}
                className="rounded-full bg-field px-5 leading-11 disabled:opacity-60"
              >
                やめる
              </button>
            </div>
          </MemoNote>,
          notePlace,
        )}
    </>
  );
}
