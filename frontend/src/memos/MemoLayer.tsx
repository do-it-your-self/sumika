import { useState } from "react";
import type { CircledPlace } from "../api";
import type { HousePoint, SplatScene } from "../house-viewer/splat-scene";
import { MemoTags } from "./MemoTags";
import { MemoWriter } from "./MemoWriter";
import type { NotePanel } from "./note-panel";
import { OpenedMemo } from "./OpenedMemo";
import { useMemos } from "./use-memos";
import { useStickyNotes } from "./use-sticky-notes";

interface MemoLayerProps {
  propertyId: number;
  scene: SplatScene;
  /** 渡すと、その囲みのメモを書き始める。書いていない間は無い */
  circled?: CircledPlace;
  /** 渡すと、そのメモを開いて書き足せる */
  openedId?: number;
  /** 付箋を押したとき */
  onOpen: (memoId: number) => void;
  /** ノートの「閉じる」か、ノートの外の家の画面を押したとき */
  onClose: () => void;
  /** ノートのメモを消し終えたとき */
  onDeleted: () => void;
  /** 残せていない分があるかが変わったとき */
  onUnsavedChange: (hasUnsaved: boolean) => void;
  panel: NotePanel;
}

/**
 * 家の表示に重ねるメモ。ペンで囲んで書くと右のノートに、付箋から開くと付箋のある所に浮いたダイアログに出る。
 * 書くと自動で残り、書いた所に付箋が貼られる。
 */
export function MemoLayer({
  propertyId,
  scene,
  circled,
  openedId,
  onOpen,
  ...rest
}: MemoLayerProps) {
  const stored = useMemos(propertyId);
  const { memos } = stored;
  const note = { propertyId, scene, memos: stored, ...rest };
  const [floatingPlace, setFloatingPlace] = useState<HTMLElement | null>(null);
  const spots = useStickyNotes(scene, memos, circled === undefined);

  if (circled) {
    return (
      <>
        {/* ノートを横に広げていない間は、家の画面を押すと閉じる。キーボードでは、ノートの「閉じる」を使う */}
        {!rest.panel.isWide && <CloseArea onClose={rest.onClose} />}
        <MemoWriter {...note} circled={circled} />
      </>
    );
  }

  const opened = memos.find(({ id }) => id === openedId);
  if (opened) {
    const floating = {
      ...rest.panel,
      place: floatingPlace,
      isFloating: true,
      isCollapsed: false,
      isWide: false,
    };
    return (
      <>
        <CloseArea onClose={rest.onClose} />
        <div className="pointer-events-none absolute inset-x-4 top-4 bottom-24 z-20">
          <div
            ref={setFloatingPlace}
            className="absolute flex h-[min(36rem,100%)] w-[min(30rem,100%)] items-center justify-center"
            style={placeOnNote(scene, spots.get(opened.id) ?? opened.anchor)}
          />
        </div>
        <OpenedMemo key={opened.id} {...note} panel={floating} memo={opened} />
      </>
    );
  }

  return <MemoTags scene={scene} memos={memos} spots={spots} onOpen={onOpen} />;
}

/**
 * 開いたメモの中心を、付箋の所に合わせる。はみ出すときは、画面の中に寄せる。
 * 置ける所は、下をツールバーの分だけ空けているので、画面の中央は、その中央より 2.5rem 下になる。
 */
function placeOnNote(scene: SplatScene, spot: HousePoint) {
  const { clientHeight } = scene.canvas;
  const [x, y] = scene.locate(spot)?.at ?? [0, 0];
  return {
    left: `clamp(0px, 50% + ${x * clientHeight}px - min(15rem, 50%), 100% - min(30rem, 100%))`,
    top: `clamp(0px, 50% + 2.5rem + ${y * clientHeight}px - min(18rem, 50%), 100% - min(36rem, 100%))`,
  };
}

/** ノートの外の家の画面。押すと閉じる。 */
function CloseArea({ onClose }: { onClose: () => void }) {
  return (
    <button
      type="button"
      aria-label="メモの外を押して閉じる"
      tabIndex={-1}
      onClick={onClose}
      className="absolute inset-0 cursor-pointer"
    />
  );
}
