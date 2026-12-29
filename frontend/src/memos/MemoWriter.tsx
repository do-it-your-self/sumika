import { useEffect, useReducer, useState } from "react";
import { createPortal } from "react-dom";
import type { CircledPlace } from "../api";
import { Handwriting } from "../handwriting/Handwriting";
import type { SplatScene } from "../house-viewer/splat-scene";
import { composeMemo } from "./compose-memo";
import { MemoNote } from "./MemoNote";
import type { NotePanel } from "./note-panel";
import { BLANK_PAPER, changePaper, type PastedImage } from "./note-paper";
import { SaveMark } from "./SaveMark";
import { useAutoSave } from "./use-auto-save";
import type { useMemos } from "./use-memos";

interface MemoWriterProps {
  propertyId: number;
  scene: SplatScene;
  /** メモにする囲み */
  circled: CircledPlace;
  memos: ReturnType<typeof useMemos>;
  /** 残せていない分があるかが変わったとき */
  onUnsavedChange: (hasUnsaved: boolean) => void;
  panel: NotePanel;
}

/** 止めた画面の右のノートに書く。打つ手が止まるたびに、自動で残す。 */
export function MemoWriter({
  propertyId,
  scene,
  circled,
  memos: { creation, rewriting, deletion },
  onUnsavedChange,
  panel,
}: MemoWriterProps) {
  const [text, setText] = useState("");
  const [history, dispatch] = useReducer(changePaper, BLANK_PAPER);
  const written = {
    text,
    note_strokes: history.present.strokes,
    images: history.present.images,
  };
  const { state, save } = useAutoSave({
    written,
    create: async (content) => {
      const memo = composeMemo(
        scene,
        {
          strokes: [circled.line],
          objectId: circled.object?.object_id ?? null,
        },
        content,
      );
      if (!memo) return null;
      const created = await creation.mutateAsync({
        path: { property_id: propertyId },
        body: memo,
      });
      return created.id;
    },
    rewrite: (id, { text, note_strokes, images }, saved) =>
      rewriting.mutateAsync({
        path: { memo_id: id },
        body: {
          text,
          note_strokes,
          images: withoutStored(images, saved?.images),
        },
      }),
    remove: (id) => deletion.mutateAsync({ path: { memo_id: id } }),
  });

  const isStuck = state === "failed" || state === "outside";
  useEffect(() => onUnsavedChange(isStuck), [isStuck, onUnsavedChange]);

  return (
    <>
      {/* 囲んだ所は、どこのメモかが分かるように、家の上に残して見せる */}
      <div className="pointer-events-none absolute inset-0 overflow-hidden">
        <svg
          aria-hidden="true"
          viewBox="-0.5 -0.5 1 1"
          className="absolute left-1/2 h-full -translate-x-1/2 overflow-visible"
        >
          <Handwriting strokes={[circled.line]} />
        </svg>
      </div>
      {panel.place &&
        createPortal(
          <MemoNote
            panel={panel}
            onTextChange={setText}
            history={history}
            onAction={dispatch}
            saveMark={<SaveMark state={state} onSave={save} />}
          >
            {state === "outside" && (
              <p role="alert" className="p-3 text-alert">
                家が写っていない所です。家の方を向いてから書いてください
              </p>
            )}
          </MemoNote>,
          panel.place,
        )}
    </>
  );
}

/** 前に残した画像は、中身を送り直さない。 */
function withoutStored(images: PastedImage[], stored: PastedImage[] = []) {
  const sent = new Set(stored.map(({ id }) => id));
  return images.map(({ data, ...place }) => {
    if (sent.has(place.id)) return place;
    return { ...place, data };
  });
}
