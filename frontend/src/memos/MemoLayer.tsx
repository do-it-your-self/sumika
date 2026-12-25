import type { SplatScene } from "../house-viewer/splat-scene";
import { MemoTags } from "./MemoTags";
import { MemoWriter } from "./MemoWriter";
import { useMemos } from "./use-memos";

interface MemoLayerProps {
  propertyId: number;
  scene: SplatScene;
  isWriting: boolean;
  onWritingChange: (isWriting: boolean) => void;
}

/** 家の表示に重ねる、手書きのメモ。書いて残すと、書いた所に札が立つ。 */
export function MemoLayer({
  propertyId,
  scene,
  isWriting,
  onWritingChange,
}: MemoLayerProps) {
  const { memos, isLoadingError, creation, deletion } = useMemos(propertyId);

  if (isWriting) {
    return (
      <MemoWriter
        scene={scene}
        propertyId={propertyId}
        creation={creation}
        onClose={() => onWritingChange(false)}
      />
    );
  }
  return (
    <>
      <MemoTags scene={scene} memos={memos} deletion={deletion} />
      <div className="absolute top-16 left-4 grid justify-items-start gap-2 text-sm">
        <button
          type="button"
          onClick={() => {
            creation.reset();
            onWritingChange(true);
          }}
          className="rounded-full bg-panel px-4 py-2.5"
        >
          メモを書く
        </button>
        {isLoadingError && (
          <p role="alert" className="rounded-lg bg-panel px-4 py-2">
            残したメモを読み込めませんでした
          </p>
        )}
      </div>
    </>
  );
}
