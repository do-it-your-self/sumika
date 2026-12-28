import { useQueryClient } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import type { CircledPlace } from "../api";
import type { Stroke } from "../handwriting/strokes";
import { WritingSurface } from "../handwriting/WritingSurface";
import type { SplatScene } from "../house-viewer/splat-scene";
import { composeMemo } from "./compose-memo";
import { CREATION_KEY, type useMemos } from "./use-memos";

interface MemoWriterProps {
  propertyId: number;
  scene: SplatScene;
  /** 書き始めから引いてある線。囲みをメモにするときの、囲んだ線 */
  firstStrokes: Stroke[];
  /** メモにする囲み。囲まずに書くときは無い */
  circled?: CircledPlace;
  creation: ReturnType<typeof useMemos>["creation"];
  onDraftChange: (hasDraft: boolean) => void;
  onClose: (isSaved: boolean) => void;
}

/** 止めた画面に手書きし、残すか、やめるかを選ぶ。 */
export function MemoWriter({
  propertyId,
  scene,
  firstStrokes,
  circled,
  creation,
  onDraftChange,
  onClose,
}: MemoWriterProps) {
  const queryClient = useQueryClient();
  const [strokes, setStrokes] = useState(firstStrokes);
  const [isOutsideHouse, setIsOutsideHouse] = useState(false);

  // 前に残せなかったことを、書き始めに出さない
  const { reset } = creation;
  useEffect(() => reset(), [reset]);

  function change(next: Stroke[]) {
    // 送っている間に書き足すと、残らない線ができる
    if (creation.isPending) return;
    setStrokes(next);
    onDraftChange(next.length > 0);
    setIsOutsideHouse(false);
  }

  function save() {
    // ボタンが押せなくなる前に、もう一度押されることがある
    if (queryClient.isMutating({ mutationKey: CREATION_KEY })) return;
    const memo = composeMemo(scene, strokes, circled);
    setIsOutsideHouse(!memo);
    if (!memo) return;
    creation.mutate(
      { path: { property_id: propertyId }, body: memo },
      { onSuccess: () => onClose(true) },
    );
  }

  let failure: string | undefined;
  if (isOutsideHouse) {
    failure = "家が写っていない所です。家に重ねて書いてください";
  } else if (creation.isError) {
    failure =
      "メモを残せませんでした。通信の状態を確かめて、もう一度試してください";
  }
  const isEmpty = strokes.length === 0;
  const isUntouchedCircle = !isEmpty && strokes === firstStrokes;

  return (
    <>
      <WritingSurface
        label="メモを書く所"
        strokes={strokes}
        onChange={change}
      />
      <div className="absolute top-28 left-4 grid max-w-[calc(100%-2rem)] justify-items-start gap-2 text-sm">
        <div className="flex gap-1 rounded-full bg-panel shadow-md p-1">
          <button
            type="button"
            disabled={isEmpty || creation.isPending}
            onClick={save}
            className="rounded-full bg-accent px-4 py-1.5 font-bold text-background disabled:opacity-60"
          >
            残す
          </button>
          <button
            type="button"
            disabled={isEmpty || creation.isPending}
            onClick={() => change(strokes.slice(0, -1))}
            className="px-3 disabled:opacity-60"
          >
            1 本消す
          </button>
          <button
            type="button"
            disabled={creation.isPending}
            onClick={() => onClose(false)}
            className="px-3 disabled:opacity-60"
          >
            やめる
          </button>
        </div>
        {isUntouchedCircle && !failure && (
          <p className="rounded-lg bg-panel shadow-md px-4 py-2">
            このまま残すことも、書き足すこともできます
          </p>
        )}
        {failure && (
          <p role="alert" className="rounded-lg bg-panel shadow-md px-4 py-2">
            {failure}
          </p>
        )}
      </div>
    </>
  );
}
