import { useRef } from "react";
import type { Destination } from "./destination";
import type { FetchFile } from "./download";
import { LoadFailure } from "./LoadFailure";
import { LoadProgress } from "./LoadProgress";
import { type SplatSceneState, useSplatScene } from "./use-splat-scene";
import type { Viewpoint } from "./viewpoint";
import { WalkControls } from "./WalkControls";

interface HouseViewerProps {
  /** 家の Splat を受け取り始める。別の関数に替わると、家を読み直す */
  fetchSplat: FetchFile;
  /** 最初に立つ位置と向き */
  start: Viewpoint;
  /** 替わると、その視点へ移り、物を光らせる */
  destination?: Destination;
}

/** 家の Splat を枠いっぱいに表示し、その中を歩いて見回せるようにする。 */
export default function HouseViewer({
  fetchSplat,
  start,
  destination,
}: HouseViewerProps) {
  const containerRef = useRef<HTMLDivElement>(null);
  const house = useSplatScene(containerRef, fetchSplat, start);

  return (
    <div className="relative size-full select-none">
      <div
        ref={containerRef}
        className="size-full cursor-grab touch-none bg-background active:cursor-grabbing"
      />
      <Overlay house={house} start={start} destination={destination} />
    </div>
  );
}

interface OverlayProps {
  house: SplatSceneState;
  start: Viewpoint;
  destination?: Destination;
}

function Overlay({ house, start, destination }: OverlayProps) {
  if (house.status === "loading") {
    return <LoadProgress percent={house.percent} />;
  }
  if (house.status === "failed") return <LoadFailure />;
  return (
    <WalkControls scene={house.scene} start={start} destination={destination} />
  );
}
