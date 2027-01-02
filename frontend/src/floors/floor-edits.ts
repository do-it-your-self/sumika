import type { EditedFloor, Floor } from "../api";

/** 床の高さの差がこれ（メートル）より小さければ、同じ階とみなす。API の SAME_FLOOR_RANGE にそろえる */
const SAME_FLOOR_RANGE = 0.5;

export function startEdits(saved: Floor[]): EditedFloor[] {
  return saved.map(({ height_m }) => ({
    height_m,
    previous_height_m: height_m,
  }));
}

/** 階を足し、低い順に並べる。消した階と同じ高さなら、その階に戻す。 */
export function addFloor(
  floors: EditedFloor[],
  saved: Floor[],
  height: number,
): EditedFloor[] {
  const restored = findRemoved(floors, saved).find((floor) =>
    isSameFloor(floor.height_m, height),
  );
  const added = {
    height_m: height,
    previous_height_m: restored?.height_m ?? null,
  };
  return sortFloors([...floors, added]);
}

export function moveFloor(
  floors: EditedFloor[],
  moved: EditedFloor,
  height: number,
): EditedFloor[] {
  return sortFloors(
    floors.with(floors.indexOf(moved), { ...moved, height_m: height }),
  );
}

/** height に床を置くと、高さが近すぎて見分けられなくなる階の番号。無ければ -1。 */
export function findTooClose(
  floors: EditedFloor[],
  height: number,
  moving?: EditedFloor,
): number {
  return floors.findIndex(
    (floor) => floor !== moving && isSameFloor(floor.height_m, height),
  );
}

/** 保存してある階のうち、消したもの。 */
export function findRemoved(floors: EditedFloor[], saved: Floor[]): Floor[] {
  return saved.filter(
    ({ height_m }) =>
      !floors.some((floor) => floor.previous_height_m === height_m),
  );
}

export function isEdited(floors: EditedFloor[], saved: Floor[]): boolean {
  return (
    floors.length !== saved.length ||
    floors.some((floor) => floor.height_m !== floor.previous_height_m)
  );
}

function isSameFloor(height: number, other: number) {
  return Math.abs(height - other) < SAME_FLOOR_RANGE;
}

function sortFloors(floors: EditedFloor[]) {
  return floors.toSorted((a, b) => a.height_m - b.height_m);
}

/** 階ごとに描いたものを、直した階に付け替える。消した階のものは外す。floorHeights は直す前の階。 */
export function followFloors<Row>(
  rows: Row[],
  floorHeights: number[],
  edited: EditedFloor[],
  heightOf: (row: Row) => number,
  moveTo: (row: Row, height: number) => Row,
): Row[] {
  return rows.flatMap((row) => {
    const before = heightOf(row);
    if (!floorHeights.includes(before)) return [row];
    const floor = edited.find((edit) => edit.previous_height_m === before);
    if (!floor) return [];
    return [moveTo(row, floor.height_m)];
  });
}
