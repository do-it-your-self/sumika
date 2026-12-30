import { MapPin } from "lucide-react";
import type { MouseEvent } from "react";
import { Link, type LinkProps } from "react-router";
import type { MemoScene, MemoSummary } from "../api";
import { describeTime } from "../describe-time";
import { StrokesPicture } from "../handwriting/StrokesPicture";
import type { Viewpoint } from "../house-viewer/viewpoint";
import { groupByProperty } from "../properties/group-by-property";
import { linkToViewpoint } from "../viewing/viewpoint-in-link";
import { MemoImage } from "./MemoImage";
import { MemoMarkdown } from "./MemoMarkdown";
import { MemoPictures } from "./MemoPictures";
import { MemoThumbnail } from "./MemoThumbnail";
import { nameMemo } from "./memo-name";

/** 前に残したメモの画像は画面全体なので、切らずに出す */
const THUMBNAIL_STYLE = "aspect-4/3 w-full bg-black object-contain";

/** 書いた場所へのリンクを押したとき。event.preventDefault() すると、リンク先へ移らない */
export type ShowPlace = (
  event: MouseEvent,
  propertyId: number,
  viewpoint: Viewpoint,
) => void;

interface MemoListProps {
  memos: MemoSummary[];
  onShowPlace?: ShowPlace;
}

/** 物件ごとのメモの一覧。押すと、書いたときの視点から内見を始める。 */
export function MemoList({ memos, onShowPlace }: MemoListProps) {
  if (memos.length === 0) return <p>メモはまだありません</p>;
  return (
    <div className="grid gap-10">
      {groupByProperty(memos).map((group) => (
        <section key={group.propertyId} className="grid gap-3">
          <h2 className="wrap-anywhere font-bold">{group.propertyName}</h2>
          <MemoGrid memos={group.items} onShowPlace={onShowPlace} />
        </section>
      ))}
    </div>
  );
}

interface MemoGridProps extends MemoListProps {
  /** 内見を開くリンクに持たせる state */
  linkState?: LinkProps["state"];
}

/** メモのカードを並べる。 */
export function MemoGrid({ memos, onShowPlace, linkState }: MemoGridProps) {
  return (
    <ul className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
      {memos.map((memo) => (
        <li key={memo.id}>
          <MemoCard
            memo={memo}
            onShowPlace={onShowPlace}
            linkState={linkState}
          />
        </li>
      ))}
    </ul>
  );
}

interface MemoCardProps {
  memo: MemoSummary;
  onShowPlace?: ShowPlace;
  linkState?: LinkProps["state"];
}

function MemoCard({ memo, onShowPlace, linkState }: MemoCardProps) {
  const { scene } = memo;
  if (!scene) {
    return (
      <div className="grid gap-1 px-4 py-3 text-sm text-foreground/70">
        <p>物件の掲載が終わったため、見られません</p>
        <p>{describeTime(memo.created_at)}</p>
      </div>
    );
  }
  if (!scene.viewpoint) {
    return (
      <div className="overflow-hidden rounded-lg border border-line bg-panel">
        {scene.has_edited_picture && <MemoPictures memoId={memo.id} />}
        {!scene.has_edited_picture && (
          <MemoThumbnail memoId={memo.id} className={THUMBNAIL_STYLE} />
        )}
        <MemoWriting memo={memo} scene={scene} />
        <p className="px-4 pb-3 text-sm text-foreground/70">
          内見で見せる家が替わったため、書いた場所へは戻れません
        </p>
      </div>
    );
  }
  const { viewpoint } = scene;
  const show = (event: MouseEvent) =>
    onShowPlace?.(event, memo.property_id, viewpoint);
  if (scene.has_edited_picture) {
    // 画像を切り替えるボタンは、リンクの中に置けない
    return (
      <div className="overflow-hidden rounded-lg border border-line bg-panel hover:border-accent">
        <MemoPictures memoId={memo.id} />
        <Link
          to={linkToViewpoint(memo.property_id, viewpoint)}
          state={linkState}
          onClick={show}
          className="block"
        >
          <MemoWriting memo={memo} scene={scene} />
          <PlaceLinkMark />
        </Link>
      </div>
    );
  }
  return (
    <Link
      to={linkToViewpoint(memo.property_id, viewpoint)}
      state={linkState}
      onClick={show}
      className="block overflow-hidden rounded-lg border border-line bg-panel hover:border-accent"
    >
      <MemoThumbnail memoId={memo.id} className={THUMBNAIL_STYLE} />
      <MemoWriting memo={memo} scene={scene} />
      <PlaceLinkMark />
    </Link>
  );
}

function PlaceLinkMark() {
  return (
    <span className="flex items-center gap-1 px-4 pb-3 text-accent text-sm">
      <MapPin aria-hidden="true" className="size-4 shrink-0" />
      書いた場所を 3D で見る
    </span>
  );
}

interface MemoWritingProps {
  memo: MemoSummary;
  scene: MemoScene;
}

function MemoWriting({ memo, scene }: MemoWritingProps) {
  return (
    <span className="grid gap-1 px-4 py-3">
      <span className="truncate">{nameMemo(scene.object)}</span>
      {scene.text.trim() && (
        // 長いメモは、はじめの数行だけを出す
        <span className="wrap-break-word block max-h-24 overflow-hidden text-sm">
          <MemoMarkdown text={scene.text} />
        </span>
      )}
      {scene.images.length > 0 && (
        <span className="flex gap-1">
          {scene.images.map(({ id }) => (
            <MemoImage
              key={id}
              memoId={memo.id}
              imageId={id}
              className="h-14 w-auto rounded"
            />
          ))}
        </span>
      )}
      {scene.note_strokes.length > 0 && (
        <StrokesPicture strokes={scene.note_strokes} className="h-20 w-full" />
      )}
      <span className="text-sm text-foreground/70">
        {describeTime(memo.created_at)}
      </span>
    </span>
  );
}
