import { useEffect, useState } from "react";
import type { CircledPlace } from "../api";
import type { SplatScene } from "../house-viewer/splat-scene";
import type { Viewpoint } from "../house-viewer/viewpoint";
import { FlowingLight } from "./FlowingLight";
import { PlaceTags } from "./PlaceTags";

interface AskedPlacesProps {
  scene: SplatScene;
  /** 囲んだときの視点 */
  viewpoint: Viewpoint;
  places: CircledPlace[];
}

/** 前に質問したときの囲み。線は画面の上の位置なので、囲んだときの視点から見ている間だけ出す。 */
export function AskedPlaces({ scene, viewpoint, places }: AskedPlacesProps) {
  const [isThere, setIsThere] = useState(false);
  useEffect(
    () =>
      scene.onDraw(() => setIsThere(isSameView(scene.viewpoint, viewpoint))),
    [scene, viewpoint],
  );
  if (!isThere) return null;
  return (
    <div className="pointer-events-none absolute inset-0 overflow-hidden">
      <div role="img" aria-label="質問したときの囲み">
        <FlowingLight scene={scene} circles={places.map(({ line }) => line)} />
      </div>
      <PlaceTags places={places} />
    </div>
  );
}

function isSameView(a: Viewpoint, b: Viewpoint): boolean {
  return (
    a.x === b.x &&
    a.y === b.y &&
    a.z === b.z &&
    a.yaw === b.yaw &&
    a.pitch === b.pitch
  );
}
