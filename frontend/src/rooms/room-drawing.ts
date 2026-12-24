import type { RoomShape } from "../api";
import {
  distanceBetween,
  type FloorPoint,
  isInside,
} from "../overhead-map/floor-outline";

/** 描いた部屋の、角の 1 つ。 */
export interface RoomCorner {
  /** 部屋が、何番目に描いたものか */
  room: number;
  corner: number;
}

/** point から reach m までにある、一番近い角。except の角は除く。 */
export function findCorner(
  rooms: RoomShape[],
  floorHeight: number,
  point: FloorPoint,
  reach: number,
  except?: RoomCorner | null,
): RoomCorner | null {
  let nearest: RoomCorner | null = null;
  let nearestDistance = reach;
  rooms.forEach(({ floor_height_m, outline }, room) => {
    if (floor_height_m !== floorHeight) return;
    outline.forEach((at, corner) => {
      if (except?.room === room && except.corner === corner) return;
      const distance = distanceBetween(at, point);
      if (distance > nearestDistance) return;
      nearest = { room, corner };
      nearestDistance = distance;
    });
  });
  return nearest;
}

/** point にある部屋の番号。重なっていれば、あとに描いたもの。 */
export function findRoomAt(
  rooms: RoomShape[],
  floorHeight: number,
  point: FloorPoint,
): number | null {
  const found = rooms.findLastIndex(
    (room) =>
      room.floor_height_m === floorHeight && isInside(room.outline, point),
  );
  if (found === -1) return null;
  return found;
}

/** point の近くに、ほかの部屋の角があれば、そこにそろえる。隣の部屋との間に、すき間を作らないため。 */
export function alignToRooms(
  rooms: RoomShape[],
  floorHeight: number,
  point: FloorPoint,
  reach: number,
  moving?: RoomCorner | null,
): FloorPoint {
  const near = findCorner(rooms, floorHeight, point, reach, moving);
  if (!near) return point;
  return rooms[near.room].outline[near.corner];
}

export function moveCorner(
  rooms: RoomShape[],
  { room, corner }: RoomCorner,
  to: FloorPoint,
): RoomShape[] {
  const outline = rooms[room].outline.with(corner, to);
  return rooms.with(room, { ...rooms[room], outline });
}
