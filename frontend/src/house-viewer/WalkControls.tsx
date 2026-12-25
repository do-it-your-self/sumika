import { type RefObject, useEffect, useMemo, useRef, useState } from "react";
import { GroundMap } from "../ground/ground-map";
import { Walker } from "../ground/walker";
import type { KeepInside } from "../walk-area/keep-inside";
import { ControlsHint } from "./ControlsHint";
import type { Destination } from "./destination";
import { listenToDrag } from "./drag";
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
  destination,
  isHeld,
}: WalkControlsProps) {
  const isHeldRef = useRef(isHeld);
  isHeldRef.current = isHeld;
  const eyeHeightRef = useRef(eyeHeight);
  eyeHeightRef.current = eyeHeight;
  const walkerRef = useRef<Walker>(null);
  const stickRef = useRef(STANDING_STILL);
  const [hasWalked, setHasWalked] = useState(false);
  const [hasLooked, setHasLooked] = useState(false);
  const [isCaptured, setIsCaptured] = useState(false);
  const [hasReleased, setHasReleased] = useState(false);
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
      // つかんだ景色が、動かした方へ付いてくるように向きを変える
      listenToDrag(scene.canvas, isDragged, (movedX, movedY) => {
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
        const walked = walker.step(from, input, seconds, eyeHeightRef.current);
        if (walked.x !== from.x || walked.z !== from.z) setHasWalked(true);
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
    const stop = listenToMouseLook(scene.canvas, {
      onMove: (movedX, movedY) => {
        // マウスを動かした方へ、顔を向ける
        viewpointRef.current = look(
          viewpointRef.current,
          -movedX * MOUSE_LOOK_SPEED,
          -movedY * MOUSE_LOOK_SPEED,
        );
      },
      onCapturedChange: (isCaptured) => {
        setIsCaptured(isCaptured);
        if (!isCaptured) setHasReleased(true);
      },
    });
    return () => {
      stop();
      setIsCaptured(false);
    };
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
        <ControlsHint
          hasWalked={hasWalked}
          hasLooked={hasLooked}
          isCaptured={isCaptured}
          hasReleased={hasReleased}
        />
      </div>
    </div>
  );
}

/** ドラッグで向きを変える操作か。マウスは、捕まえられるなら、ドラッグでは使わない。 */
function isDragged({ pointerType }: PointerEvent): boolean {
  return pointerType !== "mouse" || !canCaptureMouse();
}
