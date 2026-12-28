import { useEffect, useState } from "react";
import { createPortal } from "react-dom";
import type { CircledPlace } from "../api";
import { Handwriting } from "../handwriting/Handwriting";
import type { Stroke } from "../handwriting/strokes";
import type { SplatScene } from "../house-viewer/splat-scene";
import { composeMemo } from "./compose-memo";
import { MemoNote } from "./MemoNote";
import type { NotePanel } from "./note-panel";
import { SaveMark } from "./SaveMark";
import { useAutoSave } from "./use-auto-save";
import type { useMemos } from "./use-memos";

interface MemoWriterProps {
  propertyId: number;
  scene: SplatScene;
  /** 家の画面の上の線。囲みをメモにするときの、囲んだ線。囲まずに書くときは空 */
  firstStrokes: Stroke[];
  /** メモにする囲み。囲まずに書くときは無い */
  circled?: CircledPlace;
  memos: ReturnType<typeof useMemos>;
  /** 残せていない分があるかが変わったとき */
  onUnsavedChange: (hasUnsaved: boolean) => void;
  /** 閉じたとき。何も書かずに閉じたら false */
  onClose: (isWritten: boolean) => void;
  panel: NotePanel;
}

/** 止めた画面の右のノートに書く。打つ手が止まるたびに、自動で残す。 */
export function MemoWriter({
  propertyId,
  scene,
  firstStrokes,
  circled,
  memos: { creation, rewriting, deletion },
  onUnsavedChange,
  onClose,
  panel,
}: MemoWriterProps) {
  const [text, setText] = useState("");
  const [noteStrokes, setNoteStrokes] = useState<Stroke[]>([]);
  const written = {
    strokes: firstStrokes,
    text,
    note_strokes: noteStrokes,
  };
  const { state, save, giveUp } = useAutoSave({
    written,
    create: async (content) => {
      const memo = composeMemo(scene, content, circled);
      if (!memo) return null;
      const created = await creation.mutateAsync({
        path: { property_id: propertyId },
        body: memo,
      });
      return created.id;
    },
    rewrite: (id, { text, note_strokes }) =>
      rewriting.mutateAsync({
        path: { memo_id: id },
        body: { text, note_strokes },
      }),
    remove: (id) => deletion.mutateAsync({ path: { memo_id: id } }),
  });

  const isStuck = state === "failed" || state === "outside";
  useEffect(() => onUnsavedChange(isStuck), [isStuck, onUnsavedChange]);

  async function close() {
    if (isStuck) {
      if (!window.confirm("残せていない分は消えます。")) return;
      giveUp();
      onClose(false);
      return;
    }
    // 待っている途中なら、ここで残してから閉じる
    if (!(await save())) return;
    onClose(
      firstStrokes.length > 0 || text.trim() !== "" || noteStrokes.length > 0,
    );
  }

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
      {panel.place &&
        createPortal(
          <MemoNote
            panel={panel}
            onTextChange={setText}
            strokes={noteStrokes}
            onStrokesChange={setNoteStrokes}
          >
            {state === "outside" && (
              <p role="alert" className="text-alert">
                家が写っていない所です。家の方を向いてから書いてください
              </p>
            )}
            <div className="flex items-center justify-between gap-2">
              <SaveMark state={state} onSave={save} />
              <button
                type="button"
                onClick={close}
                className="rounded-full bg-field px-5 leading-11"
              >
                閉じる
              </button>
            </div>
          </MemoNote>,
          panel.place,
        )}
    </>
  );
}
