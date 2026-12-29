import { useCallback, useEffect, useRef, useState } from "react";
import type { MemoDetail } from "../api";
import type { SplatScene } from "../house-viewer/splat-scene";
import { MemoThumbnail } from "./MemoThumbnail";
import { firstLineOf, nameMemo } from "./memo-name";

/** これより遠い札は出さない（m）。別の部屋の札で、画面が埋まらないようにする */
const VISIBLE_DISTANCE = 6;

interface MemoTagsProps {
  scene: SplatScene;
  memos: MemoDetail[];
  onOpen: (memoId: number) => void;
}

/**
 * メモを書いた所に立てる札。囲んだ所の画像と、ノートの最初の行を出し、押すとノートを開く。
 * マウスを使う端末では、画面の中央の点を札に重ねて押しても開く。
 */
export function MemoTags({ scene, memos, onOpen }: MemoTagsProps) {
  const [aimedId, setAimedId] = useState<number | null>(null);
  const aimedRef = useRef(aimedId);
  aimedRef.current = aimedId;
  const aim = useCallback(() => setAimedId(findAimed(scene.canvas)), [scene]);

  useEffect(() => {
    // 捕まえたマウスにはカーソルが無いので、押した所ではなく、中央の点が指す札を開く
    function openAimed(event: PointerEvent) {
      if (document.pointerLockElement !== scene.canvas) return;
      if (event.button !== 0 || aimedRef.current === null) return;
      onOpen(aimedRef.current);
    }
    window.addEventListener("pointerdown", openAimed);
    return () => window.removeEventListener("pointerdown", openAimed);
  }, [scene, onOpen]);

  return (
    <div className="pointer-events-none absolute inset-0 overflow-hidden">
      {memos.map((memo) => (
        <MemoTag
          key={memo.id}
          scene={scene}
          memo={memo}
          isAimed={memo.id === aimedId}
          onOpen={() => onOpen(memo.id)}
          onPlaced={aim}
        />
      ))}
      {/* 中央の点。指で操作する端末では、札を直接押すので出さない */}
      <span
        aria-hidden="true"
        className="-translate-1/2 absolute top-1/2 left-1/2 z-20 hidden size-1.5 rounded-full bg-white pointer-fine:block ring-1 ring-black/60"
      />
    </div>
  );
}

/** 画面の中央の点に重なる札のメモ。無ければ null */
function findAimed(canvas: HTMLCanvasElement): number | null {
  const box = canvas.getBoundingClientRect();
  const under = document.elementFromPoint(
    box.left + box.width / 2,
    box.top + box.height / 2,
  );
  const tag = under?.closest<HTMLElement>("[data-memo-id]");
  if (!tag) return null;
  return Number(tag.dataset.memoId);
}

interface MemoTagProps {
  scene: SplatScene;
  memo: MemoDetail;
  /** 中央の点が重なっている */
  isAimed: boolean;
  onOpen: () => void;
  /** 札の場所や、出すかどうかが変わったとき */
  onPlaced: () => void;
}

function MemoTag({ scene, memo, isAimed, onOpen, onPlaced }: MemoTagProps) {
  const tagRef = useRef<HTMLDivElement>(null);
  const title = firstLineOf(memo.text);

  // 歩くたびに動くので、React を通さずに、描き直しと同時に動かす
  useEffect(() => {
    // 調べ終えるまでは出さない
    let isInSight = false;
    const place = () => {
      const tag = tagRef.current;
      if (!tag) return;
      const seen = scene.locate(memo.anchor);
      if (!isInSight || !seen || seen.distance > VISIBLE_DISTANCE) {
        tag.hidden = true;
      } else {
        const { clientHeight } = scene.canvas;
        const [x, y] = seen.at;
        tag.hidden = false;
        tag.style.translate = `${x * clientHeight}px ${y * clientHeight}px`;
      }
      onPlaced();
    };
    const stopPlacing = scene.onDraw(place);
    const stopWatching = scene.watchSight(
      memo.anchor,
      VISIBLE_DISTANCE,
      (isVisible) => {
        isInSight = isVisible;
        place();
      },
    );
    return () => {
      stopPlacing();
      stopWatching();
    };
  }, [scene, memo.anchor, onPlaced]);

  let layer = "";
  let ring = "";
  if (isAimed) {
    layer = "z-10";
    ring = "pointer-fine:ring-2 pointer-fine:ring-accent";
  }

  return (
    <div
      ref={tagRef}
      hidden
      className={`absolute top-1/2 left-1/2 text-sm [&[hidden]]:hidden ${layer}`}
    >
      <div
        data-memo-id={memo.id}
        className="-translate-x-1/2 -translate-y-full absolute flex w-max flex-col items-center"
      >
        <button
          type="button"
          aria-label={nameMemo(memo.object)}
          onClick={onOpen}
          className={`pointer-events-auto grid justify-items-center gap-1 rounded-lg bg-panel p-1.5 shadow-md ${ring}`}
        >
          <MemoThumbnail
            memoId={memo.id}
            className="h-21 w-28 rounded object-cover"
          />
          {title && (
            <span className="block max-w-28 truncate leading-6">{title}</span>
          )}
        </button>
        {/* 札の下の、書いた所を指しても開けるように、棒の周りも当たるようにする */}
        <div className="pointer-events-auto flex h-4 w-6 justify-center">
          <div className="w-0.5 bg-panel" />
        </div>
      </div>
    </div>
  );
}
