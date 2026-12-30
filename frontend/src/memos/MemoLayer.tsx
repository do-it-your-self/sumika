import { useState } from "react";
import type { CircledPlace, MemoDetail } from "../api";
import type { SplatScene } from "../house-viewer/splat-scene";
import { type ClosedMemo, MemoTags } from "./MemoTags";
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
  /** ノートの「閉じる」か、ノートの外の家の画面を押したとき */
  onClose: () => void;
  /** ノートのメモを消し終えたとき */
  onDeleted: () => void;
  /** 残せていない分があるかが変わったとき */
  onUnsavedChange: (hasUnsaved: boolean) => void;
  panel: NotePanel;
}

/**
 * 家の表示に重ねるメモ。ペンで囲んで書くと右のノートに、札から開くと札のある所に浮いたダイアログに出る。
 * 書くと自動で残り、書いた所に札が立つ。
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
  // 閉じたメモは、視点を動かすまで、大きくし直さない
  const [closed, setClosed] = useState<ClosedMemo>();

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
    const memoId = opened.id;
    const close = () => {
      setClosed({ memoId, viewpoint: scene.viewpoint });
      rest.onClose();
    };
    const floating = {
      ...rest.panel,
      place: floatingPlace,
      isFloating: true,
      isCollapsed: false,
      isWide: false,
    };
    return (
      <>
        <CloseArea onClose={close} />
        <div className="pointer-events-none absolute inset-x-4 top-4 bottom-24 z-20">
          <div
            ref={setFloatingPlace}
            className="absolute flex h-[min(40rem,100%)] w-[min(40rem,100%)] items-center justify-center"
            style={placeOnTag(scene, opened)}
          />
        </div>
        <OpenedMemo
          key={memoId}
          {...note}
          onClose={close}
          panel={floating}
          memo={opened}
        />
      </>
    );
  }

  return (
    <MemoTags scene={scene} memos={memos} onOpen={onOpen} closed={closed} />
  );
}

/**
 * 開いたメモの中心を、大きくしていたときと同じ、札の所に合わせる。はみ出すときは、画面の中に寄せる。
 * 置ける所は、下をツールバーの分だけ空けているので、画面の中央は、その中央より 2.5rem 下になる。
 */
function placeOnTag(scene: SplatScene, { anchor }: MemoDetail) {
  const { clientHeight } = scene.canvas;
  const [x, y] = scene.locate(anchor)?.at ?? [0, 0];
  return {
    left: `clamp(0px, 50% + ${x * clientHeight}px - min(20rem, 50%), 100% - min(40rem, 100%))`,
    top: `clamp(0px, 50% + 2.5rem + ${y * clientHeight}px - 4.5rem - min(20rem, 50%), 100% - min(40rem, 100%))`,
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
