import { useState } from "react";
import type { CircledPlace } from "../api";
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
  /** 中央の点を合わせたメモと、札から開いたメモを、浮かせて出す所 */
  floatingPlace: HTMLElement | null;
}

/**
 * 家の表示に重ねるメモ。ペンで囲んで書くと右のノートに、札から開くと画面の中央に浮いたダイアログに出る。
 * 書くと自動で残り、書いた所に札が立つ。
 */
export function MemoLayer({
  propertyId,
  scene,
  circled,
  openedId,
  onOpen,
  floatingPlace,
  ...rest
}: MemoLayerProps) {
  const stored = useMemos(propertyId);
  const { memos } = stored;
  const note = { propertyId, scene, memos: stored, ...rest };
  // 閉じたメモは、視点を動かすまで、大きく出し直さない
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
        {/* 後ろの家を少し暗くして、メモが浮いて見えるようにする */}
        <CloseArea onClose={close} className="bg-black/40" />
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
    <MemoTags
      scene={scene}
      memos={memos}
      onOpen={onOpen}
      previewPlace={floatingPlace}
      closed={closed}
    />
  );
}

/** ノートの外の家の画面。押すと閉じる。 */
function CloseArea({
  onClose,
  className = "",
}: {
  onClose: () => void;
  className?: string;
}) {
  return (
    <button
      type="button"
      aria-label="メモの外を押して閉じる"
      tabIndex={-1}
      onClick={onClose}
      className={`absolute inset-0 cursor-pointer ${className}`}
    />
  );
}
