import type { RoomDetail } from "../api";
import type { Viewpoint } from "../house-viewer/viewpoint";
import { isInside } from "./floor-outline";

/** 床から目までが、これより離れていたら、その階にはいない（メートル） */
const MAX_EYE_HEIGHT = 2.2;

/** 部屋のある階の床の高さ。下の階から並べる。 */
export function floorsOf(rooms: RoomDetail[]): number[] {
  const heights = new Set(rooms.map((room) => room.floor_height_m));
  return [...heights].sort((a, b) => a - b);
}

/** 今いる階の床の高さ。部屋の無い階にいれば undefined。 */
export function findCurrentFloor(
  floors: number[],
  { y }: Viewpoint,
): number | undefined {
  return floors.findLast((floor) => floor <= y && y - floor <= MAX_EYE_HEIGHT);
}

/** 今いる部屋。部屋の外にいれば undefined。 */
export function findCurrentRoom<Room extends RoomDetail>(
  rooms: Room[],
  viewpoint: Viewpoint,
): Room | undefined {
  const floor = findCurrentFloor(floorsOf(rooms), viewpoint);
  return rooms.find(
    (room) =>
      room.floor_height_m === floor &&
      isInside(room.outline, [viewpoint.x, viewpoint.z]),
  );
}
