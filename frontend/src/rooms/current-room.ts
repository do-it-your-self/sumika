import type { RoomDetail } from "../api";
import type { Viewpoint } from "../house-viewer/viewpoint";
import { isInside } from "../overhead-map/floor-outline";

/** 床から目までが、これより離れていたら、その階にはいない（メートル） */
const MAX_EYE_HEIGHT = 2.2;

/** 今いる階の床の高さ。floors は低い順。どの階にもいなければ undefined。 */
export function findCurrentFloor(
  floors: number[],
  { y }: Viewpoint,
): number | undefined {
  return floors.findLast((floor) => floor <= y && y - floor <= MAX_EYE_HEIGHT);
}

/** 今いる部屋。floor は今いる階。部屋の外にいれば undefined。 */
export function findCurrentRoom<Room extends RoomDetail>(
  rooms: Room[],
  floor: number | undefined,
  { x, z }: Viewpoint,
): Room | undefined {
  return rooms.find(
    (room) => room.floor_height_m === floor && isInside(room.outline, [x, z]),
  );
}
