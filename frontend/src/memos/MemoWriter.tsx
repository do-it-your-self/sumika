import { type ReactNode, useEffect, useReducer, useState } from "react";
import { createPortal } from "react-dom";
import type { CircledPlace, MemoDetail } from "../api";
import { Handwriting } from "../handwriting/Handwriting";
import type { SplatScene } from "../house-viewer/splat-scene";
import { takeThumbnail } from "./circled-thumbnail";
import { composeMemo, type Written } from "./compose-memo";
import { MemoNote } from "./MemoNote";
import { MemoPictures } from "./MemoPictures";
import { MemoThumbnail } from "./MemoThumbnail";
import type { NotePanel } from "./note-panel";
import { changePaper, type PastedImage } from "./note-paper";
import { SaveMark } from "./SaveMark";
import { useAutoSave } from "./use-auto-save";
import type { useMemos } from "./use-memos";

/** ノートの上に出す画像の大きさ。前に残したメモの画像は画面全体なので、切らずに出す */
const PICTURE_STYLE =
  "mx-auto mb-2 h-30 w-40 shrink-0 rounded-lg object-contain short:h-18 short:w-24";
/** 浮いたダイアログでは、囲んだ所を大きく出す */
const FLOATING_PICTURE_STYLE =
  "mb-2 h-56 w-full shrink-0 bg-black object-contain short:h-20";

/** 新しく書くなら囲み、書き足すなら残したメモと、貼ってある画像 */
type Subject =
  | { circled: CircledPlace; opened?: never }
  | {
      circled?: never;
      opened: { memo: MemoDetail; images: PastedImage[] };
    };

export type MemoWriterProps = {
  propertyId: number;
  scene: SplatScene;
  memos: ReturnType<typeof useMemos>;
  /** 残せていない分があるかが変わったとき */
  onUnsavedChange: (hasUnsaved: boolean) => void;
  /** 「閉じる」を押したとき */
  onClose: () => void;
  /** 「メモを消す」で消し終えたとき */
  onDeleted: () => void;
  panel: NotePanel;
};

/** 右のノートに書く。打つ手が止まるたびに、自動で残す。 */
export function MemoWriter({
  propertyId,
  scene,
  circled,
  opened,
  memos: { creation, rewriting, deletion },
  onUnsavedChange,
  onClose,
  onDeleted,
  panel,
}: MemoWriterProps & Subject) {
  // 開いたときの内容。書き直すときに、ここから変わった分を残す
  const [initial] = useState(() => {
    const content: Written = {
      text: opened?.memo.text ?? "",
      note_strokes: opened?.memo.note_strokes ?? [],
      images: opened?.images ?? [],
    };
    let kept: { id: number; content: Written } | undefined;
    if (opened) kept = { id: opened.memo.id, content };
    return { content, kept };
  });
  const [text, setText] = useState(initial.content.text);
  const [history, dispatch] = useReducer(changePaper, {
    past: [],
    present: {
      strokes: initial.content.note_strokes,
      images: initial.content.images,
    },
    future: [],
  });
  const written = {
    text,
    note_strokes: history.present.strokes,
    images: history.present.images,
  };
  const { state, save, discard } = useAutoSave({
    written,
    kept: initial.kept,
    create: async (content) => {
      if (!circled) return null;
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
  const [isDeleteFailed, setIsDeleteFailed] = useState(false);

  // 画面は囲んだときのまま止まっているので、残すときの画像と同じになる
  const [shot, setShot] = useState<string>();
  useEffect(() => {
    if (circled) setShot(takeThumbnail(scene, [circled.line]));
  }, [scene, circled]);

  const isStuck = state === "failed" || state === "outside";
  useEffect(() => onUnsavedChange(isStuck), [isStuck, onUnsavedChange]);

  async function deleteMemo() {
    if (!window.confirm("このメモを消します。元に戻せません。")) return;
    setIsDeleteFailed(false);
    try {
      await discard();
      onDeleted();
    } catch {
      setIsDeleteFailed(true);
    }
  }

  let pictureStyle = PICTURE_STYLE;
  let onEscape: (() => void) | undefined;
  if (panel.isFloating) {
    pictureStyle = FLOATING_PICTURE_STYLE;
    onEscape = onClose;
  }
  let picture: ReactNode = null;
  if (shot) {
    picture = (
      <img
        src={`data:image/jpeg;base64,${shot}`}
        alt="囲んだ所"
        className={pictureStyle}
      />
    );
  }
  if (opened) {
    picture = (
      <MemoThumbnail memoId={opened.memo.id} className={pictureStyle} />
    );
  }
  if (opened?.memo.has_edited_picture) {
    picture = <MemoPictures memoId={opened.memo.id} />;
  }
  // 書き始めたばかりの新しいメモは、消すものが無い
  const canDelete = opened !== undefined || state !== "untouched";

  return (
    <>
      {/* 囲んだ所は、どこのメモかが分かるように、家の上に残して見せる */}
      {circled && (
        <div className="pointer-events-none absolute inset-0 overflow-hidden">
          <svg
            aria-hidden="true"
            viewBox="-0.5 -0.5 1 1"
            className="absolute left-1/2 h-full -translate-x-1/2 overflow-visible"
          >
            <Handwriting strokes={[circled.line]} />
          </svg>
        </div>
      )}
      {panel.place &&
        createPortal(
          <MemoNote
            panel={panel}
            picture={picture}
            initialText={initial.content.text}
            onTextChange={setText}
            history={history}
            onAction={dispatch}
            saveMark={<SaveMark state={state} onSave={save} />}
            onEscape={onEscape}
          >
            {state === "outside" && (
              <p role="alert" className="p-3 text-alert">
                家が写っていない所です。家の方を向いてから書いてください
              </p>
            )}
            {isDeleteFailed && (
              <p role="alert" className="px-3 pt-2 text-alert">
                消せませんでした
              </p>
            )}
            <div className="flex justify-between p-1.5">
              <button
                type="button"
                onClick={onClose}
                className="rounded-full px-3 leading-8 hover:bg-foreground/10"
              >
                閉じる
              </button>
              {canDelete && (
                <button
                  type="button"
                  disabled={deletion.isPending}
                  onClick={deleteMemo}
                  className="px-3 text-alert leading-8 underline disabled:opacity-60"
                >
                  メモを消す
                </button>
              )}
            </div>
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
