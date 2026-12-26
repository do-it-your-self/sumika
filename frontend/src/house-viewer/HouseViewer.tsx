import { type ReactNode, type RefObject, useRef } from "react";
import type { KeepInside } from "../walk-area/keep-inside";
import type { Destination } from "./destination";
import type { FetchFile } from "./download";
import { LoadFailure } from "./LoadFailure";
import { LoadProgress } from "./LoadProgress";
import type { SplatScene } from "./splat-scene";
import { type SplatSceneState, useSplatScene } from "./use-splat-scene";
import type { Viewpoint } from "./viewpoint";
import { WalkControls } from "./WalkControls";

interface HouseViewerProps {
  /** 家の Splat を受け取り始める。別の関数に替わると、家を読み直す */
  fetchSplat: FetchFile;
  /** 家の最初の場所。目は DEFAULT_EYE_HEIGHT の高さ。別の所へ移ったあと、ここへ戻れる */
  start: Viewpoint;
  /** 描く粒の数の上限。替わると、読み込んだ家から粒を選び直す */
  maxSplats: number;
  /** 今の視点。はじめの値から歩き始め、歩いたり見回したりすると替わる */
  viewpointRef: RefObject<Viewpoint>;
  /** 歩ける範囲にとどめる。無ければ、どこでも歩ける */
  keepInside?: KeepInside;
  /** 床から目までの高さ（メートル） */
  eyeHeight: number;
  /** 視点の感度。1 がふつう */
  lookSensitivity: number;
  /** 替わると、その視点へ移り、物を光らせる */
  destination?: Destination;
  /** 歩いたり見回したりせずに、今の視点で止める */
  isHeld?: boolean;
  /** 読み込んだ家に重ねるもの。isSwitching は、描く粒を選び直している間 */
  children?: (scene: SplatScene, isSwitching: boolean) => ReactNode;
}

/** 家の Splat を枠いっぱいに表示し、その中を歩いて見回せるようにする。 */
export default function HouseViewer({
  fetchSplat,
  start,
  maxSplats,
  viewpointRef,
  keepInside,
  eyeHeight,
  lookSensitivity,
  destination,
  isHeld = false,
  children,
}: HouseViewerProps) {
  const containerRef = useRef<HTMLDivElement>(null);
  const house = useSplatScene(containerRef, fetchSplat, start, maxSplats);

  return (
    <div className="relative size-full select-none">
      <div
        ref={containerRef}
        className="size-full cursor-pointer touch-none bg-behind-house"
      />
      <Overlay
        house={house}
        start={start}
        viewpointRef={viewpointRef}
        keepInside={keepInside}
        eyeHeight={eyeHeight}
        lookSensitivity={lookSensitivity}
        destination={destination}
        isHeld={isHeld}
      >
        {children}
      </Overlay>
    </div>
  );
}

interface OverlayProps
  extends Omit<HouseViewerProps, "fetchSplat" | "maxSplats"> {
  house: SplatSceneState;
}

function Overlay({
  house,
  start,
  viewpointRef,
  keepInside,
  eyeHeight,
  lookSensitivity,
  destination,
  isHeld = false,
  children,
}: OverlayProps) {
  if (house.status === "loading") {
    return <LoadProgress percent={house.percent} />;
  }
  if (house.status === "failed") return <LoadFailure />;
  return (
    <>
      <WalkControls
        scene={house.scene}
        start={start}
        viewpointRef={viewpointRef}
        keepInside={keepInside}
        eyeHeight={eyeHeight}
        lookSensitivity={lookSensitivity}
        destination={destination}
        isHeld={isHeld}
      />
      {children?.(house.scene, house.isSwitching)}
    </>
  );
}
