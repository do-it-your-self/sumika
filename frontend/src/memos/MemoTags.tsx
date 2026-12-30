import { useCallback, useEffect, useRef, useState } from "react";
import type { MemoDetail } from "../api";
import type { SplatScene } from "../house-viewer/splat-scene";
import type { Viewpoint } from "../house-viewer/viewpoint";
import { MemoPreview } from "./MemoPreview";
import { MemoThumbnail } from "./MemoThumbnail";
import { firstLineOf, nameMemo } from "./memo-name";

/** これより遠い札は出さない（m）。別の部屋の札で、画面が埋まらないようにする */
const VISIBLE_DISTANCE = 6;
/** 中央の点が札に重なってから、大きくするまで（ミリ秒）。通り過ぎただけでは大きくしない */
const EXPAND_DELAY = 250;
/** 中央の点が外れてから、札に戻すまで（ミリ秒）。手ぶれでは戻さない */
const SHRINK_DELAY = 300;
/** 大きくしたメモを、等倍で出す距離（m）。家の中の物と同じように、近づくと大きく、離れると小さく見える */
const FULL_SIZE_DISTANCE = 2;
/** 離れても文字を読め、近づいても画面に収まる倍率 */
const MIN_SCALE = 0.7;
const MAX_SCALE = 1.5;

/** 閉じたメモと、閉じたときの視点 */
export interface ClosedMemo {
  memoId: number;
  viewpoint: Viewpoint;
}

interface MemoTagsProps {
  scene: SplatScene;
  memos: MemoDetail[];
  onOpen: (memoId: number) => void;
  /** 閉じたばかりのメモ。視点が変わるまでは、大きくし直さない */
  closed?: ClosedMemo;
}

/**
 * メモを書いた所に立てる札。囲んだ所の画像と、ノートの最初の行を出し、押すとノートを開く。
 * マウスを使う端末では、画面の中央の点を札に重ねると、その場所で大きくなり、押すと開く。
 */
export function MemoTags({ scene, memos, onOpen, closed }: MemoTagsProps) {
  const [aimedId, setAimedId] = useState<number | null>(null);
  const aimedRef = useRef(aimedId);
  aimedRef.current = aimedId;
  const aim = useCallback(() => setAimedId(findAimed(scene.canvas)), [scene]);
  const expandedId = useExpanded(scene, aimedId, closed);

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
          isExpanded={memo.id === expandedId}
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

/** 中央の点を合わせ続けて、大きくしたメモ。指で操作する端末には中央の点が無いので、大きくしない */
function useExpanded(
  scene: SplatScene,
  aimedId: number | null,
  closed?: ClosedMemo,
): number | null {
  const [expandedId, setExpandedId] = useState<number | null>(null);

  useEffect(() => {
    if (window.matchMedia?.("(pointer: fine)").matches !== true) return;
    if (
      aimedId !== null &&
      aimedId === closed?.memoId &&
      isSameView(scene.viewpoint, closed.viewpoint)
    ) {
      return;
    }
    let delay = EXPAND_DELAY;
    if (aimedId === null) delay = SHRINK_DELAY;
    const timer = setTimeout(() => setExpandedId(aimedId), delay);
    return () => clearTimeout(timer);
  }, [scene, aimedId, closed]);

  return expandedId;
}

function isSameView(one: Viewpoint, other: Viewpoint): boolean {
  const keys = ["x", "y", "z", "yaw", "pitch"] as const;
  return keys.every((key) => Math.abs(one[key] - other[key]) < 0.01);
}

/** 離れた所のメモを、大きくしたときの倍率。 */
function scaleAt(distance: number): number {
  const scale = FULL_SIZE_DISTANCE / distance;
  return Math.min(MAX_SCALE, Math.max(MIN_SCALE, scale));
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
  /** その場所で大きくしている */
  isExpanded: boolean;
  onOpen: () => void;
  /** 札の場所や、出すかどうかが変わったとき */
  onPlaced: () => void;
}

function MemoTag({
  scene,
  memo,
  isAimed,
  isExpanded,
  onOpen,
  onPlaced,
}: MemoTagProps) {
  const tagRef = useRef<HTMLDivElement>(null);
  const title = firstLineOf(memo.text);
  // 縮んで戻る動きを見せるため、1 度大きくしたら、部品を残しておく
  const [wasExpanded, setWasExpanded] = useState(false);
  if (isExpanded && !wasExpanded) setWasExpanded(true);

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
        tag.style.setProperty("--memo-scale", `${scaleAt(seen.distance)}`);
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
  if (isAimed || isExpanded) layer = "z-10";
  let ring = "";
  if (isAimed) ring = "pointer-fine:ring-2 pointer-fine:ring-accent";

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
      {/* 札の真ん中から広がるように、中心を札に合わせる */}
      {wasExpanded && (
        <div className="-top-18 -translate-1/2 absolute left-0 scale-(--memo-scale)">
          <MemoPreview memo={memo} isShown={isExpanded} onOpen={onOpen} />
        </div>
      )}
    </div>
  );
}
