import { useQuery } from "@tanstack/react-query";
import type { CSSProperties } from "react";
import type { MemoDetail } from "../api";
import { getMemoPictureOptions } from "../api/@tanstack/react-query.gen";
import { StrokesPicture } from "../handwriting/StrokesPicture";
import { BlobImage } from "../photos/BlobImage";
import { MemoImage } from "./MemoImage";
import { MemoMarkdown } from "./MemoMarkdown";
import { MemoThumbnail } from "./MemoThumbnail";
import { nameMemo } from "./memo-name";

/** 札の中心が、画面の中央に出すメモの中心から、どれだけ離れているか（px） */
export interface GrowFrom {
  x: number;
  y: number;
}

const PICTURE_STYLE = "h-80 w-full shrink-0 bg-black object-contain short:h-24";

interface MemoPreviewProps {
  memo: MemoDetail;
  from: GrowFrom;
}

/**
 * 中央の点を札に合わせている間に、そのメモを大きく出す。読むだけで、書き足すのは札を押して開く。
 * 下の札を中央の点で指したままにするので、押す操作は受けない。
 */
export function MemoPreview({ memo, from }: MemoPreviewProps) {
  const style = {
    "--grow-x": `${from.x}px`,
    "--grow-y": `${from.y}px`,
  } as CSSProperties;

  return (
    <section
      aria-label="メモのプレビュー"
      style={style}
      className="pointer-events-none flex max-h-full w-[min(40rem,100%)] flex-col overflow-hidden rounded-3xl bg-panel shadow-2xl motion-safe:animate-grow"
    >
      {memo.has_edited_picture && <EditedPicture memoId={memo.id} />}
      {!memo.has_edited_picture && (
        <MemoThumbnail memoId={memo.id} className={PICTURE_STYLE} />
      )}
      <div className="grid min-h-0 content-start gap-3 overflow-hidden px-5 py-4 text-base leading-7">
        <h2 className="font-bold">{nameMemo(memo.object)}</h2>
        {memo.text.trim() && (
          <p className="wrap-break-word">
            <MemoMarkdown text={memo.text} />
          </p>
        )}
        {memo.images.length > 0 && (
          <div className="flex flex-wrap gap-2">
            {memo.images.map(({ id }) => (
              <MemoImage
                key={id}
                memoId={memo.id}
                imageId={id}
                className="h-32 w-auto rounded-lg"
              />
            ))}
          </div>
        )}
        {memo.note_strokes.length > 0 && (
          <StrokesPicture strokes={memo.note_strokes} className="h-40 w-full" />
        )}
      </div>
      <p className="shrink-0 px-5 pb-4 text-foreground/70 text-sm">
        クリックで編集
      </p>
    </section>
  );
}

/** AI が作った画像を残したメモは、作った方を出す。 */
function EditedPicture({ memoId }: { memoId: number }) {
  const { data } = useQuery(
    getMemoPictureOptions({ path: { memo_id: memoId, version: "edited" } }),
  );
  return (
    <BlobImage
      image={data}
      label="AI が作ったイメージ"
      className={PICTURE_STYLE}
    />
  );
}
