import { useEffect, useState } from "react";
import type { HouseMap, RoomInHouse } from "../api";
import type { SplatScene } from "../house-viewer/splat-scene";
import { findCurrentFloor, findCurrentRoom } from "./current-room";

/** 今いる部屋と、今いる階の床の高さ。どちらも、外にいれば undefined。 */
export function useCurrentPlace(
  scene: SplatScene,
  { floor_heights_m, rooms }: HouseMap,
) {
  const [room, setRoom] = useState<RoomInHouse>();
  const [floor, setFloor] = useState<number>();

  useEffect(
    () =>
      scene.onDraw(() => {
        const { viewpoint } = scene;
        const floor = findCurrentFloor(floor_heights_m, viewpoint);
        setFloor(floor);
        setRoom(findCurrentRoom(rooms, floor, viewpoint));
      }),
    [scene, floor_heights_m, rooms],
  );
  return { room, floor };
}
