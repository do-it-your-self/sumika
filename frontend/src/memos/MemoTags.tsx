import { useCallback, useEffect, useRef, useState } from "react";
import type { MemoDetail } from "../api";
import type { HousePoint, SplatScene } from "../house-viewer/splat-scene";
import { STICKY_HEIGHT, STICKY_WIDTH } from "../house-viewer/sticky-size";
import { nameMemo } from "./memo-name";

/** これより遠い付箋は開けない（m）。別の部屋の付箋を、壁越しに指さないようにする */
const REACHABLE_DISTANCE = 6;

interface MemoTagsProps {
  scene: SplatScene;
  memos: MemoDetail[];
  /** 付箋の真ん中の位置。メモの番号ごと */
  spots: Map<number, HousePoint>;
  onOpen: (memoId: number) => void;
}

/**
 * 家に貼ったメモの付箋を指すと、縁を黒く強調し、押すと、メモの全体を開く。
 * 指すのは、画面の中央の点か、捕まえていないマウスのカーソル。
 */
export function MemoTags({ scene, memos, spots, onOpen }: MemoTagsProps) {
  const [aimedId, setAimedId] = useState<number | null>(null);
  const [hoveredId, setHoveredId] = useState<number | null>(null);
  const aimedRef = useRef(aimedId);
  aimedRef.current = aimedId;
  const aim = useCallback(() => {
    // 指で操作する端末には、中央の点が無い
    if (window.matchMedia?.("(pointer: fine)").matches !== true) return;
    setAimedId(findAimed(scene.canvas));
  }, [scene]);
  const pointedId = hoveredId ?? aimedId;

  useEffect(() => {
    scene.outlineNote(pointedId);
    return () => scene.outlineNote(null);
  }, [scene, pointedId]);

  useEffect(() => {
    // 捕まえたマウスにはカーソルが無いので、押した所ではなく、中央の点が指す付箋を開く
    function openAimed(event: PointerEvent) {
      if (document.pointerLockElement !== scene.canvas) return;
      if (event.button !== 0 || aimedRef.current === null) return;
      onOpen(aimedRef.current);
    }
    // 捕まえると、カーソルが付箋から離れたことは知らされない
    const forgetCursor = () => setHoveredId(null);
    window.addEventListener("pointerdown", openAimed);
    document.addEventListener("pointerlockchange", forgetCursor);
    return () => {
      window.removeEventListener("pointerdown", openAimed);
      document.removeEventListener("pointerlockchange", forgetCursor);
    };
  }, [scene, onOpen]);

  return (
    <div className="pointer-events-none absolute inset-0 overflow-hidden">
      {memos.map((memo) => {
        const spot = spots.get(memo.id);
        if (!spot) return null;
        return (
          <MemoTag
            key={memo.id}
            scene={scene}
            memo={memo}
            spot={spot}
            onOpen={() => onOpen(memo.id)}
            onPlaced={aim}
            onHover={(isHovered) => {
              if (isHovered) setHoveredId(memo.id);
              else setHoveredId(null);
            }}
          />
        );
      })}
      {/* 中央の点。指で操作する端末では、付箋を直接押すので出さない */}
      <span
        aria-hidden="true"
        className="-translate-1/2 absolute top-1/2 left-1/2 hidden size-1.5 rounded-full bg-white pointer-fine:block ring-1 ring-black/60"
      />
    </div>
  );
}

/** 画面の中央の点に重なる付箋のメモ。無ければ null */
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
  /** 付箋の真ん中の位置 */
  spot: HousePoint;
  onOpen: () => void;
  /** 付箋の見える場所や、見えるかどうかが変わったとき */
  onPlaced: () => void;
  /** マウスのカーソルが乗ったか、離れたとき */
  onHover: (isHovered: boolean) => void;
}

/** 3D の付箋に重ねる、見えないボタン。付箋そのものは、家と一緒に描く。 */
function MemoTag({
  scene,
  memo,
  spot,
  onOpen,
  onPlaced,
  onHover,
}: MemoTagProps) {
  const tagRef = useRef<HTMLButtonElement>(null);

  // 歩くたびに動くので、React を通さずに、描き直しと同時に動かす
  useEffect(() => {
    // 調べ終えるまでは出さない
    let isInSight = false;
    const place = () => {
      const tag = tagRef.current;
      if (!tag) return;
      const seen = scene.locate(spot);
      if (!isInSight || !seen || seen.distance > REACHABLE_DISTANCE) {
        tag.hidden = true;
      } else {
        const { clientHeight } = scene.canvas;
        const [x, y] = seen.at;
        const pixelsPerMeter = 1 / (seen.distance * scene.radiansPerPixel);
        tag.hidden = false;
        tag.style.translate = `calc(${x * clientHeight}px - 50%) calc(${y * clientHeight}px - 50%)`;
        tag.style.width = `${STICKY_WIDTH * pixelsPerMeter}px`;
        tag.style.height = `${STICKY_HEIGHT * pixelsPerMeter}px`;
      }
      onPlaced();
    };
    const stopPlacing = scene.onDraw(place);
    const stopWatching = scene.watchSight(
      spot,
      REACHABLE_DISTANCE,
      (isVisible) => {
        isInSight = isVisible;
        place();
      },
    );
    return () => {
      stopPlacing();
      stopWatching();
    };
  }, [scene, spot, onPlaced]);

  return (
    <button
      ref={tagRef}
      type="button"
      hidden
      data-memo-id={memo.id}
      aria-label={nameMemo(memo.object)}
      onClick={onOpen}
      onPointerEnter={({ pointerType }) => onHover(pointerType === "mouse")}
      onPointerLeave={() => onHover(false)}
      // 遠くて付箋が小さく見えるときも、指しやすい大きさを保つ
      className="pointer-events-auto absolute top-1/2 left-1/2 min-h-11 min-w-11 cursor-pointer [&[hidden]]:hidden"
    />
  );
}
