import type { StandingPlace, WalkArea } from "../api";
import { type FloorPoint, isInside, surfacesOf } from "./surfaces";

/** 描きかけの範囲。最初に立つ位置は、まだ置いていないことがある。 */
export interface Drawing extends Pick<WalkArea, "floors" | "stairs"> {
  start: StandingPlace | null;
}

/** 描いたものの 1 つ。床の上の範囲か、階段。 */
export interface Shape {
  kind: "floors" | "stairs";
  index: number;
}

/** 描いたものの、角の 1 つ。 */
export interface Corner extends Shape {
  corner: number;
}

export function startDrawing(saved: WalkArea | null): Drawing {
  return saved ?? { floors: [], stairs: [], start: null };
}

/** 形の角を、順に並べたもの。 */
export function cornersOf(drawing: Drawing, { kind, index }: Shape) {
  if (kind === "floors") return drawing.floors[index].outline;
  return drawing.stairs[index].path;
}

/** その階の図に出すもの。階段は、下の階と上の階の両方に出す。 */
export function shapesOn(drawing: Drawing, floorHeight: number): Shape[] {
  const shapes: Shape[] = [];
  drawing.floors.forEach(({ floor_height_m }, index) => {
    if (floor_height_m === floorHeight) shapes.push({ kind: "floors", index });
  });
  drawing.stairs.forEach((stairs, index) => {
    const ends = [stairs.lower_floor_height_m, stairs.upper_floor_height_m];
    if (ends.includes(floorHeight)) shapes.push({ kind: "stairs", index });
  });
  return shapes;
}

/** point から reach m までにある、一番近い角。 */
export function findCorner(
  drawing: Drawing,
  floorHeight: number,
  point: FloorPoint,
  reach: number,
): Corner | null {
  let nearest: Corner | null = null;
  let nearestDistance = reach;
  for (const shape of shapesOn(drawing, floorHeight)) {
    cornersOf(drawing, shape).forEach((at, corner) => {
      const distance = distanceBetween(at, point);
      if (distance > nearestDistance) return;
      nearest = { ...shape, corner };
      nearestDistance = distance;
    });
  }
  return nearest;
}

/** point にあるもの。重なっていれば、上に描かれている階段が先。 */
export function findShape(
  drawing: Drawing,
  floorHeight: number,
  point: FloorPoint,
): Shape | null {
  const found = shapesOn(drawing, floorHeight).findLast(({ kind, index }) => {
    if (kind === "floors")
      return isInside(drawing.floors[index].outline, point);
    const surfaces = surfacesOf({
      floors: [],
      stairs: [drawing.stairs[index]],
    });
    return surfaces.some((surface) => surface(point).distance === 0);
  });
  return found ?? null;
}

export function moveCorner(
  drawing: Drawing,
  { kind, index, corner }: Corner,
  to: FloorPoint,
): Drawing {
  if (kind === "floors") {
    const { outline, ...floor } = drawing.floors[index];
    const moved = { ...floor, outline: outline.with(corner, to) };
    return { ...drawing, floors: drawing.floors.with(index, moved) };
  }
  const { path, ...stairs } = drawing.stairs[index];
  const moved = { ...stairs, path: path.with(corner, to) };
  return { ...drawing, stairs: drawing.stairs.with(index, moved) };
}

export function removeShape(drawing: Drawing, { kind, index }: Shape): Drawing {
  if (kind === "floors") {
    return { ...drawing, floors: drawing.floors.toSpliced(index, 1) };
  }
  return { ...drawing, stairs: drawing.stairs.toSpliced(index, 1) };
}

export function distanceBetween(a: FloorPoint, b: FloorPoint): number {
  return Math.hypot(a[0] - b[0], a[1] - b[1]);
}

/** 階の名前。家の中の床を、低い順に 1 階、2 階と数える。 */
export function nameFloor(floorHeights: number[], floorHeight: number): string {
  return `${floorHeights.indexOf(floorHeight) + 1} 階`;
}

/** このまま保存できない理由。保存できれば null。 */
export function findProblem(
  { floors, stairs, start }: Drawing,
  floorHeights: number[],
): string | null {
  if (floors.length === 0) return "歩ける範囲を囲んでください";
  if (!start) return "最初に立つ位置を置いてください";
  const isOnFloor = (floorHeight: number, point: FloorPoint, reach: number) =>
    surfacesOf({
      floors: floors.filter((row) => row.floor_height_m === floorHeight),
      stairs: [],
    }).some((surface) => surface(point).distance <= reach);

  if (!isOnFloor(start.floor_height_m, [start.x, start.z], 0)) {
    return "最初に立つ位置を、歩ける範囲の中に置いてください";
  }
  for (const { path, width_m, ...row } of stairs) {
    const ends = [
      { floorHeight: row.lower_floor_height_m, end: path[0] },
      { floorHeight: row.upper_floor_height_m, end: path[path.length - 1] },
    ];
    for (const { floorHeight, end } of ends) {
      // 階段は、端から幅の半分だけ先まで歩ける
      if (isOnFloor(floorHeight, end, width_m / 2)) continue;
      const name = nameFloor(floorHeights, floorHeight);
      return `階段の端を、${name}の歩ける範囲につなげてください`;
    }
  }
  return null;
}
