import type { FloorPicture } from "../overhead-map/draw-floors";
import type { FloorPoint } from "../overhead-map/floor-outline";
import { OverheadMap } from "../overhead-map/OverheadMap";
import { type FloorPlanDraft, pinsOf } from "./draft";
import { Pins, SelectionBox } from "./Pins";
import { PlanLines } from "./PlacedPlan";
import { usePins } from "./use-pins";
import type { PlanImage } from "./use-plan-image";

interface PlanOnHouseProps {
  picture: FloorPicture;
  name: string;
  draft: FloorPlanDraft;
  /** 読み込めるまでは無い */
  image?: PlanImage;
  onChange: (points: FloorPoint[]) => void;
}

/** 上から見た家の図。ドラッグした範囲の角に印を置き、印がそろうと、間取り図を重ねる。 */
export function PlanOnHouse({
  picture,
  name,
  draft,
  image,
  onChange,
}: PlanOnHouseProps) {
  const { handlers, box } = usePins(draft.onFloor, onChange);
  const pins = pinsOf(draft);
  return (
    <OverheadMap
      picture={picture}
      role="img"
      aria-label={name}
      {...handlers}
      style={{ cursor: "crosshair" }}
    >
      {pins && image && <PlanLines image={image} pins={pins} />}
      <Pins points={draft.onFloor} area={picture.area} />
      <SelectionBox box={box} />
    </OverheadMap>
  );
}
