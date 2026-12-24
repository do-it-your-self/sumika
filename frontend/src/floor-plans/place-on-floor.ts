import type { FloorPlanPin } from "../api";

/** 間取り図の画像の点を、2 組の点が重なるように、床の上へ移す。SVG の transform に渡す。 */
export function placeOnFloor([first, second]: [
  FloorPlanPin,
  FloorPlanPin,
]): string {
  const [imageX, imageY] = subtract(second.on_image, first.on_image);
  const [floorX, floorZ] = subtract(second.on_floor, first.on_floor);
  const lengthSquared = imageX * imageX + imageY * imageY;
  // 大きさと回転。画像を裏返したり、縦と横を別々に伸ばしたりはしない
  const along = (floorX * imageX + floorZ * imageY) / lengthSquared;
  const across = (floorZ * imageX - floorX * imageY) / lengthSquared;

  const [x, y] = first.on_image;
  const left = first.on_floor[0] - along * x + across * y;
  const top = first.on_floor[1] - across * x - along * y;
  return `matrix(${[along, across, -across, along, left, top].join(" ")})`;
}

type Point = [number, number];

function subtract([x1, y1]: Point, [x2, y2]: Point): Point {
  return [x1 - x2, y1 - y2];
}
