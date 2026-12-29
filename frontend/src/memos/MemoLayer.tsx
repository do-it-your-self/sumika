import type { CircledPlace } from "../api";
import type { SplatScene } from "../house-viewer/splat-scene";
import { MemoTags } from "./MemoTags";
import { MemoWriter } from "./MemoWriter";
import type { NotePanel } from "./note-panel";
import { OpenedMemo } from "./OpenedMemo";
import { useMemos } from "./use-memos";

interface MemoLayerProps {
  propertyId: number;
  scene: SplatScene;
  /** 渡すと、その囲みのメモを書き始める。書いていない間は無い */
  circled?: CircledPlace;
  /** 渡すと、そのメモを開いて書き足せる */
  openedId?: number;
  /** 札を押したとき */
  onOpen: (memoId: number) => void;
  /** ノートの「閉じる」を押したとき */
  onClose: () => void;
  /** ノートのメモを消し終えたとき */
  onDeleted: () => void;
  /** 残せていない分があるかが変わったとき */
  onUnsavedChange: (hasUnsaved: boolean) => void;
  panel: NotePanel;
}

/** 家の表示に重ねるメモ。右のノートに書くと自動で残り、書いた所に札が立つ。 */
export function MemoLayer({
  propertyId,
  scene,
  circled,
  openedId,
  onOpen,
  ...rest
}: MemoLayerProps) {
  const stored = useMemos(propertyId);
  const { memos, isLoadingError } = stored;
  const note = { propertyId, scene, memos: stored, ...rest };

  if (circled) return <MemoWriter {...note} circled={circled} />;
  const opened = memos.find(({ id }) => id === openedId);
  if (opened) return <OpenedMemo key={opened.id} {...note} memo={opened} />;
  return (
    <>
      <MemoTags scene={scene} memos={memos} onOpen={onOpen} />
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
