import { type RefObject, useEffect, useRef, useState } from "react";
import type { KeepInside } from "../walk-area/keep-inside";
import type { Destination } from "./destination";
import { listenToDrag } from "./drag";
import { DEFAULT_EYE_HEIGHT, raise } from "./eye-height";
import type { SplatScene } from "./splat-scene";
import {
  combineInputs,
  look,
  STANDING_STILL,
  type Viewpoint,
  walk,
} from "./viewpoint";
import { WalkStick } from "./WalkStick";
import { listenToWalkKeys } from "./walk-keys";

/** 物を光らせておく時間。過ぎたら元の色に戻し、実際の見た目を確かめられるようにする */
const HIGHLIGHT_MS = 3000;

interface WalkControlsProps {
  scene: SplatScene;
  start: Viewpoint;
  viewpointRef: RefObject<Viewpoint>;
  /** 歩ける範囲にとどめる。無ければ、どこでも歩ける */
  keepInside?: KeepInside;
  /** 床から目までの高さ（メートル） */
  eyeHeight: number;
  destination?: Destination;
  /** 今の視点で止める。止めている間に destination が替わったら、動けるようになってから移る */
  isHeld: boolean;
}

/**
 * キー、ドラッグ、スティックの操作で、viewpointRef の視点から家の中を歩いて見回す。
 * destination が替わると、そこへ移り、物を光らせる。
 */
export function WalkControls({
  scene,
  start,
  viewpointRef,
  keepInside,
  eyeHeight,
  destination,
  isHeld,
}: WalkControlsProps) {
  const isHeldRef = useRef(isHeld);
  isHeldRef.current = isHeld;
  const eyeHeightRef = useRef(eyeHeight);
  eyeHeightRef.current = eyeHeight;
  const stickRef = useRef(STANDING_STILL);
  const [hasWalked, setHasWalked] = useState(false);
  const [hasLooked, setHasLooked] = useState(false);
  const [hasVisited, setHasVisited] = useState(
    () => viewpointRef.current !== start,
  );

  useEffect(() => {
    let keys = STANDING_STILL;

    const stops = [
      listenToWalkKeys((input) => {
        keys = input;
      }),
      // つかんだ景色が、動かした方へ付いてくるように向きを変える
      listenToDrag(scene.canvas, (movedX, movedY) => {
        const { radiansPerPixel } = scene;
        viewpointRef.current = look(
          viewpointRef.current,
          movedX * radiansPerPixel,
          movedY * radiansPerPixel,
        );
        setHasLooked(true);
      }),
      scene.animate((seconds) => {
        if (isHeldRef.current) return scene.viewpoint;
        const input = combineInputs([keys, stickRef.current]);
        const from = viewpointRef.current;
        let walked = walk(from, input, seconds);
        if (keepInside) {
          walked = keepInside(from, walked, eyeHeightRef.current);
        }
        if (walked.x !== from.x || walked.z !== from.z) setHasWalked(true);
        viewpointRef.current = walked;
        return walked;
      }),
    ];
    return () => {
      for (const stop of stops) stop();
    };
  }, [scene, viewpointRef, keepInside]);

  useEffect(() => {
    if (!destination) return;
    viewpointRef.current = destination.viewpoint;
    setHasVisited(true);

    const stopHighlight = scene.highlight(destination.splats);
    const timer = setTimeout(stopHighlight, HIGHLIGHT_MS);
    return () => {
      clearTimeout(timer);
      stopHighlight();
    };
  }, [scene, viewpointRef, destination]);

  return (
    <div hidden={isHeld}>
      {/* 別の階へ移ると、歩いては戻れない */}
      {hasVisited && (
        <button
          type="button"
          onClick={() => {
            viewpointRef.current = raise(start, eyeHeight - DEFAULT_EYE_HEIGHT);
            setHasVisited(false);
          }}
          className="absolute top-16 right-4 rounded-full bg-panel px-4 py-2.5 text-sm"
        >
          最初の場所へ戻る
        </button>
      )}
      <div className="pointer-events-none absolute inset-x-0 bottom-0 grid grid-cols-[1fr_auto_1fr] items-end gap-4 p-6">
        <WalkStick
          onTilt={(input) => {
            stickRef.current = input;
          }}
        />
        <ControlsHint learned={hasWalked && hasLooked} />
      </div>
    </div>
  );
}

/** 操作の案内。歩くことと見回すことを両方試したら消す。 */
function ControlsHint({ learned }: { learned: boolean }) {
  if (learned) return null;
  return (
    <div className="col-start-2 flex gap-6 rounded-full bg-panel px-5 py-2.5 text-sm">
      <span className="pointer-coarse:hidden">矢印キーで歩く</span>
      <span className="pointer-coarse:hidden">Shift を押すと速く進む</span>
      <span>ドラッグで見回す</span>
    </div>
  );
}
