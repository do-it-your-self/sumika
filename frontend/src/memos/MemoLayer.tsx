import type { CircledPlace } from "../api";
import type { Stroke } from "../handwriting/strokes";
import type { SplatScene } from "../house-viewer/splat-scene";
import { MemoTags } from "./MemoTags";
import { MemoWriter } from "./MemoWriter";
import { useMemos } from "./use-memos";

interface MemoLayerProps {
  propertyId: number;
  scene: SplatScene;
  /** 渡すと、その線から書き始める。書いていない間は無い */
  firstStrokes?: Stroke[];
  /** メモにする囲み。囲まずに書くときは無い */
  circled?: CircledPlace;
  /** 書きかけの線があるかが変わったとき */
  onDraftChange: (hasDraft: boolean) => void;
  onWritingEnd: (isSaved: boolean) => void;
}

/** 家の表示に重ねる、手書きのメモ。書いて残すと、書いた所に札が立つ。 */
export function MemoLayer({
  propertyId,
  scene,
  firstStrokes,
  circled,
  onDraftChange,
  onWritingEnd,
}: MemoLayerProps) {
  const { memos, isLoadingError, creation, deletion } = useMemos(propertyId);

  if (firstStrokes) {
    return (
      <MemoWriter
        scene={scene}
        propertyId={propertyId}
        firstStrokes={firstStrokes}
        circled={circled}
        creation={creation}
        onDraftChange={onDraftChange}
        onClose={onWritingEnd}
      />
    );
  }
  return (
    <>
      <MemoTags scene={scene} memos={memos} deletion={deletion} />
      {isLoadingError && (
        <p
          role="alert"
          className="absolute top-28 portrait:top-56 left-4 rounded-lg bg-panel shadow-md px-4 py-2 text-sm"
        >
          残したメモを読み込めませんでした
        </p>
      )}
    </>
  );
}
