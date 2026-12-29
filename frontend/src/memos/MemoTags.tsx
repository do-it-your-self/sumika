import { useEffect, useRef, useState } from "react";
import type { MemoDetail } from "../api";
import { inDefaultPen } from "../handwriting/pen";
import { StrokesPicture } from "../handwriting/StrokesPicture";
import type { SplatScene } from "../house-viewer/splat-scene";
import { MemoImage } from "./MemoImage";
import { MemoMarkdown } from "./MemoMarkdown";
import { MemoPictures } from "./MemoPictures";
import { firstLineOf, nameMemo } from "./memo-name";
import type { useMemos } from "./use-memos";

/** これより遠い札は出さない（m）。別の部屋の札で、画面が埋まらないようにする */
const VISIBLE_DISTANCE = 6;

interface MemoTagsProps {
  scene: SplatScene;
  memos: MemoDetail[];
  deletion: ReturnType<typeof useMemos>["deletion"];
}

/** メモを書いた所に立てる札。押すと、メモを大きく見て、消せる。 */
export function MemoTags({ scene, memos, deletion }: MemoTagsProps) {
  const [openId, setOpenId] = useState<number | null>(null);

  return (
    <div className="pointer-events-none absolute inset-0 overflow-hidden">
      {memos.map((memo) => (
        <MemoTag
          key={memo.id}
          scene={scene}
          memo={memo}
          isOpen={memo.id === openId}
          onToggle={() => {
            deletion.reset();
            if (memo.id === openId) setOpenId(null);
            else setOpenId(memo.id);
          }}
          deletion={deletion}
        />
      ))}
    </div>
  );
}

interface MemoTagProps {
  scene: SplatScene;
  memo: MemoDetail;
  isOpen: boolean;
  onToggle: () => void;
  deletion: MemoTagsProps["deletion"];
}

function MemoTag({ scene, memo, isOpen, onToggle, deletion }: MemoTagProps) {
  const tagRef = useRef<HTMLDivElement>(null);
  const name = nameMemo(memo.object);

  // 歩くたびに動くので、React を通さずに、描き直しと同時に動かす
  useEffect(() => {
    // 調べ終えるまでは出さない
    let isInSight = false;
    const place = () => {
      const tag = tagRef.current;
      if (!tag) return;
      const seen = scene.locate(memo.anchor);
      if (!isInSight || !seen || seen.distance > VISIBLE_DISTANCE) {
        tag.hidden = true;
        return;
      }
      const { clientHeight } = scene.canvas;
      const [x, y] = seen.at;
      tag.hidden = false;
      tag.style.translate = `${x * clientHeight}px ${y * clientHeight}px`;
    };
    const stopPlacing = scene.onDraw(place);
    const stopWatching = scene.watchSight(
      memo.anchor,
      VISIBLE_DISTANCE,
      (isVisible) => {
        isInSight = isVisible;
        place();
      },
    );
    return () => {
      stopPlacing();
      stopWatching();
    };
  }, [scene, memo.anchor]);

  return (
    <div
      ref={tagRef}
      hidden
      className="absolute top-1/2 left-1/2 text-sm data-open:z-10 [&[hidden]]:hidden"
      data-open={isOpen || undefined}
    >
      <div className="-translate-x-1/2 -translate-y-full absolute flex w-max flex-col items-center">
        <div className="pointer-events-auto grid justify-items-center gap-2 rounded-lg bg-panel shadow-md p-1.5">
          <button
            type="button"
            aria-label={name}
            aria-expanded={isOpen}
            onClick={onToggle}
          >
            <MemoFace memo={memo} isOpen={isOpen} />
          </button>
          {isOpen && memo.has_edited_picture && (
            <div className="w-64">
              <MemoPictures memoId={memo.id} />
            </div>
          )}
          {isOpen && <DeleteMemoButton memo={memo} deletion={deletion} />}
        </div>
        <div className="h-4 w-0.5 bg-panel" />
      </div>
    </div>
  );
}

/**
 * 札の中身。閉じている間は、ノートの最初の行を出し、文字が無ければ手書きの絵か、貼った画像を出す。
 * 開くと、書いたものを全部出す。
 */
function MemoFace({ memo, isOpen }: { memo: MemoDetail; isOpen: boolean }) {
  const title = firstLineOf(memo.text);
  if (!isOpen) {
    if (title) {
      return (
        <span className="block max-w-40 truncate px-1 leading-8">{title}</span>
      );
    }
    let strokes = memo.note_strokes;
    const [image] = memo.images;
    if (strokes.length === 0 && image) {
      return (
        <MemoImage
          memoId={memo.id}
          imageId={image.id}
          className="h-10 w-16 object-cover"
        />
      );
    }
    if (strokes.length === 0) strokes = inDefaultPen(memo.strokes);
    return <StrokesPicture strokes={strokes} className="h-10 w-16" />;
  }
  return (
    <span className="grid max-h-80 w-64 justify-items-center gap-2 overflow-y-auto p-1">
      {title && (
        <span className="wrap-break-word w-full">
          <MemoMarkdown text={memo.text} />
        </span>
      )}
      {memo.images.map(({ id }) => (
        <MemoImage
          key={id}
          memoId={memo.id}
          imageId={id}
          className="w-52 rounded"
        />
      ))}
      {memo.note_strokes.length > 0 && (
        <StrokesPicture strokes={memo.note_strokes} className="h-32 w-52" />
      )}
      {memo.strokes.length > 0 && (
        <StrokesPicture
          strokes={inDefaultPen(memo.strokes)}
          className="h-32 w-52"
        />
      )}
    </span>
  );
}

interface DeleteMemoButtonProps {
  memo: MemoDetail;
  deletion: MemoTagsProps["deletion"];
}

function DeleteMemoButton({ memo, deletion }: DeleteMemoButtonProps) {
  function confirmAndDelete() {
    if (!window.confirm("このメモを消します。元に戻せません。")) return;
    deletion.mutate({ path: { memo_id: memo.id } });
  }

  return (
    <>
      <button
        type="button"
        disabled={deletion.isPending}
        onClick={confirmAndDelete}
        className="px-3 text-alert leading-8 underline disabled:opacity-60"
      >
        メモを消す
      </button>
      {deletion.isError && (
        <p role="alert" className="text-alert">
          消せませんでした
        </p>
      )}
    </>
  );
}
