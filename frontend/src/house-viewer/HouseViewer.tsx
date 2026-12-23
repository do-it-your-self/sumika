import { useRef } from "react";
import { type SplatSceneState, useSplatScene } from "./use-splat-scene";
import type { Viewpoint } from "./viewpoint";
import { WalkControls } from "./WalkControls";

interface HouseViewerProps {
  splatUrl: string;
  /** 最初に立つ位置と向き */
  start: Viewpoint;
}

/** 家の Splat を枠いっぱいに表示し、その中を歩いて見回せるようにする。 */
export function HouseViewer({ splatUrl, start }: HouseViewerProps) {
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
    return <LoadProgress percent={Math.round(house.progress * 100)} />;
  }
  if (house.status === "failed") return <LoadFailure />;
  return <WalkControls scene={house.scene} start={start} />;
}

function LoadProgress({ percent }: { percent: number }) {
  return (
    <div className="absolute inset-0 grid place-content-center gap-4 bg-background">
      <p id="load-progress">家を読み込んでいます</p>
      <div
        role="progressbar"
        aria-labelledby="load-progress"
        aria-valuenow={percent}
        className="h-1 w-60 rounded-full bg-field"
      >
        <div
          className="h-full rounded-full bg-accent"
          style={{ width: `${percent}%` }}
        />
      </div>
    </div>
  );
}

function LoadFailure() {
  return (
    <div
      role="alert"
      className="absolute inset-0 grid place-content-center justify-items-center gap-4 bg-background"
    >
      <p>家を読み込めませんでした</p>
      <button
        type="button"
        className="rounded-full bg-accent px-5 py-2.5 font-bold text-background"
        onClick={() => window.location.reload()}
      >
        もう一度読み込む
      </button>
    </div>
  );
}
