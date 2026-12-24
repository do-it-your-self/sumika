import { useEffect, useMemo, useState } from "react";
import type { RoomInHouse } from "../api";
import type { SplatScene } from "../house-viewer/splat-scene";
import { findCurrentFloor, findCurrentRoom, floorsOf } from "./current-room";

/** 今いる部屋と、今いる階の床の高さ。どちらも、部屋を描いていない所にいれば undefined。 */
export function useCurrentPlace(scene: SplatScene, rooms: RoomInHouse[]) {
  const floors = useMemo(() => floorsOf(rooms), [rooms]);
  const [room, setRoom] = useState<RoomInHouse>();
  const [floor, setFloor] = useState<number>();

  useEffect(
    () =>
      scene.onDraw(() => {
        setRoom(findCurrentRoom(rooms, scene.viewpoint));
        setFloor(findCurrentFloor(floors, scene.viewpoint));
      }),
    [scene, rooms, floors],
  );
  return { floors, room, floor };
}
