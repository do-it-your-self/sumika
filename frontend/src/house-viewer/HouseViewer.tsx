import { useRef } from "react";
import { LoadFailure } from "./LoadFailure";
import { LoadProgress } from "./LoadProgress";
import { type SplatSceneState, useSplatScene } from "./use-splat-scene";
import type { Viewpoint } from "./viewpoint";
import { WalkControls } from "./WalkControls";

interface HouseViewerProps {
  splatUrl: string;
  /** 最初に立つ位置と向き */
  start: Viewpoint;
}

/** 家の Splat を枠いっぱいに表示し、その中を歩いて見回せるようにする。 */
export default function HouseViewer({ splatUrl, start }: HouseViewerProps) {
  const containerRef = useRef<HTMLDivElement>(null);
  const house = useSplatScene(containerRef, splatUrl, start);

  return (
    <div className="relative size-full select-none">
      <div
        ref={containerRef}
        className="size-full cursor-grab touch-none bg-background active:cursor-grabbing"
      />
      <Overlay house={house} start={start} />
    </div>
  );
}

interface OverlayProps {
  house: SplatSceneState;
  start: Viewpoint;
}

function Overlay({ house, start }: OverlayProps) {
  if (house.status === "loading") {
    return <LoadProgress percent={house.percent} />;
  }
  if (house.status === "failed") return <LoadFailure />;
  return <WalkControls scene={house.scene} start={start} />;
}
