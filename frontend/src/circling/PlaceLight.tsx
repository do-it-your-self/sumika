import { useQuery } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import type { CircledPlace } from "../api";
import type { SplatScene } from "../house-viewer/splat-scene";
import { fetchObjectSplats } from "../object-splats/fetch-object-splats";
import type { LightPicture } from "./light-picture";

/** 囲みの内側が光り始めてから、囲んだ物が光り始めるまでの秒数 */
const OBJECT_DELAY = 0.7;

interface PlaceLightProps {
  scene: SplatScene;
  picture: LightPicture;
  place: CircledPlace;
}

/** 囲んだ所の内側を光らせ、続けて、囲んだ物の見えている面を光らせる。 */
export function PlaceLight({ scene, picture, place }: PlaceLightProps) {
  const [startedAt] = useState(() => performance.now());
  const { line, object } = place;
  const { data: splats } = useQuery({
    queryKey: ["object-splats", object?.object_id],
    queryFn: () => fetchObjectSplats(object?.object_id ?? 0),
    enabled: object !== null,
  });

  useEffect(() => picture.lightInside(line), [picture, line]);

  useEffect(() => {
    if (!splats) return;
    let isLeft = false;
    let remove: (() => void) | undefined;
    const light = async () => {
      const shape = await scene.captureShape(splats);
      if (!shape || isLeft) return;
      const passed = (performance.now() - startedAt) / 1000;
      const delay = Math.max(OBJECT_DELAY - passed, 0);
      remove = picture.lightObject(shape, delay);
    };
    void light();
    return () => {
      isLeft = true;
      remove?.();
    };
  }, [scene, picture, splats, startedAt]);

  return null;
}
