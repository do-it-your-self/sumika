import { useEffect, useRef, useState } from "react";
import { listenToDrag } from "./drag";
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

interface WalkControlsProps {
  scene: SplatScene;
  start: Viewpoint;
  destination?: Viewpoint;
}

/**
 * キー、ドラッグ、スティックの操作で、start から家の中を歩いて見回す。
 * destination が替わると、そこへ移る。
 */
export function WalkControls({ scene, start, destination }: WalkControlsProps) {
  const viewpointRef = useRef(start);
  const stickRef = useRef(STANDING_STILL);
  const [hasWalked, setHasWalked] = useState(false);
  const [hasLooked, setHasLooked] = useState(false);
  const [hasVisited, setHasVisited] = useState(false);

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
        const input = combineInputs([keys, stickRef.current]);
        const from = viewpointRef.current;
        const walked = walk(from, input, seconds);
        if (walked.x !== from.x || walked.z !== from.z) setHasWalked(true);
        viewpointRef.current = walked;
        return walked;
      }),
    ];
    return () => {
      for (const stop of stops) stop();
    };
  }, [scene]);

  useEffect(() => {
    if (!destination) return;
    viewpointRef.current = destination;
    setHasVisited(true);
  }, [destination]);

  return (
    <>
      {/* 別の階へ移ると、歩いては戻れない */}
      {hasVisited && (
        <button
          type="button"
          onClick={() => {
            viewpointRef.current = start;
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
    </>
  );
}

/** 操作の案内。歩くことと見回すことを両方試したら消す。 */
function ControlsHint({ learned }: { learned: boolean }) {
  if (learned) return null;
  return (
    <div className="col-start-2 flex gap-6 rounded-full bg-panel px-5 py-2.5 text-sm">
      <span className="pointer-coarse:hidden">矢印キーで歩く</span>
      <span>ドラッグで見回す</span>
    </div>
  );
}
