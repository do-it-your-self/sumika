import type { FloorPlanPin, PlacedFloorPlan } from "../api";
import type { FloorPoint } from "../overhead-map/floor-outline";

/** 1 つの階の、重ねている途中の間取り図。印は、画像と床の、同じ番号どうしが組になる。 */
export interface FloorPlanDraft {
  floorHeight: number;
  fileId: number;
  /** PDF の何ページ目か。画像は 1 */
  pageNumber: number;
  onImage: FloorPoint[];
  onFloor: FloorPoint[];
}

export function startDraft(saved: PlacedFloorPlan): FloorPlanDraft {
  return {
    floorHeight: saved.floor_height_m,
    fileId: saved.file_id,
    pageNumber: saved.page_number,
    onImage: saved.pins.map((pin) => pin.on_image),
    onFloor: saved.pins.map((pin) => pin.on_floor),
  };
}

/** 画像と床の両方に、2 つの印がそろうまでは null。 */
export function pinsOf({
  onImage,
  onFloor,
}: FloorPlanDraft): [FloorPlanPin, FloorPlanPin] | null {
  if (onImage.length < 2 || onFloor.length < 2) return null;
  return [
    { on_image: onImage[0], on_floor: onFloor[0] },
    { on_image: onImage[1], on_floor: onFloor[1] },
  ];
}
