import type { CircledPlace } from "../api";
import type { Stroke } from "../handwriting/strokes";
import type { SplatScene } from "../house-viewer/splat-scene";
import { MemoTags } from "./MemoTags";
import { MemoWriter } from "./MemoWriter";
import type { NotePanel } from "./note-panel";
import { useMemos } from "./use-memos";

interface MemoLayerProps {
  propertyId: number;
  scene: SplatScene;
  /** 渡すと、その線から書き始める。書いていない間は無い */
  firstStrokes?: Stroke[];
  /** メモにする囲み。囲まずに書くときは無い */
  circled?: CircledPlace;
  /** 残せていない分があるかが変わったとき */
  onUnsavedChange: (hasUnsaved: boolean) => void;
  /** 書くのを閉じたとき。何も書かずに閉じたら false */
  onWritingEnd: (isWritten: boolean) => void;
  panel: NotePanel;
}

/** 家の表示に重ねるメモ。右のノートに書くと自動で残り、書いた所に札が立つ。 */
export function MemoLayer({
  propertyId,
  scene,
  firstStrokes,
  circled,
  onUnsavedChange,
  onWritingEnd,
  panel,
}: MemoLayerProps) {
  const stored = useMemos(propertyId);
  const { memos, isLoadingError, deletion } = stored;

  if (firstStrokes) {
    return (
      <MemoWriter
        scene={scene}
        propertyId={propertyId}
        firstStrokes={firstStrokes}
        circled={circled}
        memos={stored}
        onUnsavedChange={onUnsavedChange}
        onClose={onWritingEnd}
        panel={panel}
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
