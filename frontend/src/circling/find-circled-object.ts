import type { ObjectSummary } from "../api";
import { type Bounds, boundsOf, type Stroke } from "../handwriting/strokes";
import type {
  HousePoint,
  ScreenPoint,
  SplatScene,
} from "../house-viewer/splat-scene";

/** 囲んだ四角と、物の見える四角が、これより重なっていなければ、その物を囲んだとはみなさない */
const MIN_OVERLAP = 0.3;
/** 囲みの中に見えている表面が、物の箱からこれより離れていれば、物は手前の物に隠れている（メートル） */
const BOX_MARGIN = 0.1;
/** 窓は、ガラスの奥が見えるので、手前がこれより遮られていなければ、見えているとみなす（メートル） */
const WINDOW_MARGIN = 0.3;

/** ペンで囲んだ物。壁の一部のように、名前の付いた物でなければ null。 */
export function findCircledObject(
  scene: SplatScene,
  line: Stroke,
  objects: ObjectSummary[],
): ObjectSummary | null {
  const circle = boundsOf([line]);
  const candidates = objects
    .map((object) => ({ object, overlap: overlapOf(circle, scene, object) }))
    .filter(({ overlap }) => overlap >= MIN_OVERLAP)
    .sort((a, b) => b.overlap - a.overlap);
  if (candidates.length === 0) return null;

  // 表面を探すには時間がかかるので、候補があるときだけ、1 度探す
  const center: ScreenPoint = [
    circle.left + circle.width / 2,
    circle.top + circle.height / 2,
  ];
  const surface = scene.findSurface([center]);
  const seen = candidates.find(({ object }) =>
    isInSight(scene, object, surface),
  );
  return seen?.object ?? null;
}

/** 囲んだ四角と、物の見える四角の重なり。ぴったり同じなら 1、離れていれば 0。 */
function overlapOf(
  circle: Bounds,
  scene: SplatScene,
  object: ObjectSummary,
): number {
  const corners: ScreenPoint[] = [];
  for (const corner of cornersOf(object)) {
    const seen = scene.locate(corner);
    // 後ろまで続く物は、見える四角が決まらない
    if (!seen) return 0;
    corners.push(seen.at);
  }
  const box = boundsOf([corners]);
  const width =
    Math.min(circle.left + circle.width, box.left + box.width) -
    Math.max(circle.left, box.left);
  const height =
    Math.min(circle.top + circle.height, box.top + box.height) -
    Math.max(circle.top, box.top);
  if (width <= 0 || height <= 0) return 0;
  const shared = width * height;
  return (
    shared / (circle.width * circle.height + box.width * box.height - shared)
  );
}

/** surface は、囲みの真ん中に見えている、家の表面。 */
function isInSight(
  scene: SplatScene,
  object: ObjectSummary,
  surface: HousePoint | null,
): boolean {
  if (object.opening?.kind === "window") {
    if (!surface) return true;
    return (
      distanceTo(scene, surface) >=
      distanceTo(scene, centerOf(object)) - WINDOW_MARGIN
    );
  }
  if (!surface) return false;
  const gaps = surface.map((value, axis) =>
    Math.max(object.box_min[axis] - value, value - object.box_max[axis], 0),
  );
  return Math.hypot(...gaps) <= BOX_MARGIN;
}

function distanceTo(scene: SplatScene, [x, y, z]: HousePoint): number {
  const from = scene.viewpoint;
  return Math.hypot(x - from.x, y - from.y, z - from.z);
}

function centerOf({ box_min, box_max }: ObjectSummary): HousePoint {
  return [
    (box_min[0] + box_max[0]) / 2,
    (box_min[1] + box_max[1]) / 2,
    (box_min[2] + box_max[2]) / 2,
  ];
}

function cornersOf({ box_min, box_max }: ObjectSummary): HousePoint[] {
  const ends = [box_min, box_max];
  return ends.flatMap(([x]) =>
    ends.flatMap(([, y]) => ends.map(([, , z]): HousePoint => [x, y, z])),
  );
}
