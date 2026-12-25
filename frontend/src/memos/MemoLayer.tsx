import type { SplatScene } from "../house-viewer/splat-scene";
import { MemoTags } from "./MemoTags";
import { MemoWriter } from "./MemoWriter";
import { useMemos } from "./use-memos";

interface MemoLayerProps {
  propertyId: number;
  scene: SplatScene;
  isWriting: boolean;
  /** 書きかけの線があるかが変わったとき */
  onDraftChange: (hasDraft: boolean) => void;
  onWritingEnd: () => void;
}

/** 家の表示に重ねる、手書きのメモ。書いて残すと、書いた所に札が立つ。 */
export function MemoLayer({
  propertyId,
  scene,
  isWriting,
  onDraftChange,
  onWritingEnd,
}: MemoLayerProps) {
  const { memos, isLoadingError, creation, deletion } = useMemos(propertyId);

  if (isWriting) {
    return (
      <MemoWriter
        scene={scene}
        propertyId={propertyId}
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
