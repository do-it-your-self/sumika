import { type RefObject, useEffect, useMemo, useRef, useState } from "react";
import { GroundMap } from "../ground/ground-map";
import { Walker } from "../ground/walker";
import type { KeepInside } from "../walk-area/keep-inside";
import type { Destination } from "./destination";
import { listenToDrag } from "./drag";
import { lookByDrag } from "./drag-look";
import { DEFAULT_EYE_HEIGHT, raise } from "./eye-height";
import { canCaptureMouse, listenToMouseLook } from "./mouse-look";
import type { SplatScene } from "./splat-scene";
import {
  combineInputs,
  look,
  STANDING_STILL,
  type Viewpoint,
} from "./viewpoint";
import { WalkStick } from "./WalkStick";
import { listenToWalkKeys } from "./walk-keys";

/** 物を光らせておく時間。過ぎたら元の色に戻し、実際の見た目を確かめられるようにする */
const HIGHLIGHT_MS = 3000;
/** 捕まえたマウスが 1 px 動いたときに、向きを変える角度（ラジアン） */
const MOUSE_LOOK_SPEED = 0.002;

interface WalkControlsProps {
  scene: SplatScene;
  start: Viewpoint;
  viewpointRef: RefObject<Viewpoint>;
  /** 歩ける範囲にとどめる。無ければ、どこでも歩ける */
  keepInside?: KeepInside;
  /** 床から目までの高さ（メートル） */
  eyeHeight: number;
  /** 向きを変える操作の効き方。1 がふつう。歩く速さは変えない */
  lookSensitivity: number;
  destination?: Destination;
  /** 今の視点で止める。止めている間に destination が替わったら、動けるようになってから移る */
  isHeld: boolean;
}

/**
 * キー、マウス、指、スティックの操作で、viewpointRef の視点から家の中を歩いて見回す。
 * destination が替わると、そこへ移り、物を光らせる。
 */
export function WalkControls({
  scene,
  start,
  viewpointRef,
  keepInside,
  eyeHeight,
  lookSensitivity,
  destination,
  isHeld,
}: WalkControlsProps) {
  const isHeldRef = useRef(isHeld);
  isHeldRef.current = isHeld;
  const eyeHeightRef = useRef(eyeHeight);
  eyeHeightRef.current = eyeHeight;
  const sensitivityRef = useRef(lookSensitivity);
  sensitivityRef.current = lookSensitivity;
  const walkerRef = useRef<Walker>(null);
  const stickRef = useRef(STANDING_STILL);
  const [hasVisited, setHasVisited] = useState(
    () => viewpointRef.current !== start,
  );

  const ground = useMemo(() => new GroundMap(scene.splats), [scene]);

  useEffect(() => {
    let keys = STANDING_STILL;
    const walker = new Walker({ ground, keepInside });
    walkerRef.current = walker;
    if (viewpointRef.current === start) {
      walker.stand(start, eyeHeightRef.current);
    }

    const stops = [
      listenToWalkKeys((input) => {
        keys = input;
      }),
      listenToDrag(scene.canvas, isDragged, (movedX, movedY, pointerType) => {
        viewpointRef.current = lookByDrag(
          viewpointRef.current,
          { movedX, movedY, pointerType },
          scene.radiansPerPixel * sensitivityRef.current,
        );
      }),
      scene.animate((seconds) => {
        if (isHeldRef.current) return scene.viewpoint;
        const input = combineInputs([keys, stickRef.current]);
        input.turn *= sensitivityRef.current;
        const from = viewpointRef.current;
        const walked = walker.step(from, input, seconds, eyeHeightRef.current);
        viewpointRef.current = walked;
        return walked;
      }),
    ];
    return () => {
      for (const stop of stops) stop();
    };
  }, [scene, viewpointRef, keepInside, ground, start]);

  useEffect(() => {
    // 書いたり囲んだりする間は、マウスを使えるようにする
    if (isHeld || !canCaptureMouse()) return;
    return listenToMouseLook(scene.canvas, (movedX, movedY) => {
      // マウスを動かした方へ、顔を向ける
      const speed = MOUSE_LOOK_SPEED * sensitivityRef.current;
      viewpointRef.current = look(
        viewpointRef.current,
        -movedX * speed,
        -movedY * speed,
      );
    });
  }, [scene, viewpointRef, isHeld]);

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
            const returned = raise(start, eyeHeight - DEFAULT_EYE_HEIGHT);
            viewpointRef.current = returned;
            walkerRef.current?.stand(returned, eyeHeight);
            setHasVisited(false);
          }}
          className="absolute top-16 right-4 portrait:top-28 rounded-full bg-panel shadow-md px-4 py-2.5 text-sm lg:landscape:top-4 lg:landscape:right-16"
        >
          最初の場所へ戻る
        </button>
      )}
      {/* 縦長の画面では、下に出したチャットの上に置く */}
      <div className="absolute bottom-[var(--stick-bottom,1.5rem)] left-6">
        <WalkStick
          onTilt={(input) => {
            stickRef.current = input;
          }}
        />
      </div>
    </div>
  );
}

/** ドラッグで向きを変える操作か。マウスは、捕まえられるなら、ドラッグでは使わない。 */
function isDragged({ pointerType }: PointerEvent): boolean {
  return pointerType !== "mouse" || !canCaptureMouse();
}
