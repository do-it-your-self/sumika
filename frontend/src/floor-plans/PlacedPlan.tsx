import { useId } from "react";
import type { FloorPlanPin } from "../api";
import { placeOnFloor } from "./place-on-floor";
import type { PlanImage } from "./use-plan-image";

interface PlacedPlanProps {
  image: PlanImage;
  pins: [FloorPlanPin, FloorPlanPin];
}

/** 床の上に重ねた間取り図。家の座標の x と z で描く SVG の中に置く。 */
export function PlacedPlan({ image, pins }: PlacedPlanProps) {
  return (
    <image
      href={image.url}
      width={1}
      height={image.height}
      transform={placeOnFloor(pins)}
    />
  );
}

/** 上から見た家の図に重ねる間取り図。紙の白い所を透かし、線だけを白く出して、家の図も見えるようにする。 */
export function PlanLines(props: PlacedPlanProps) {
  const filterId = useId();
  return (
    <>
      <filter id={filterId} colorInterpolationFilters="sRGB">
        {/* 色はすべて白にし、暗い所ほど濃くする */}
        <feColorMatrix values="0 0 0 0 1  0 0 0 0 1  0 0 0 0 1  -0.33 -0.33 -0.33 1 0" />
      </filter>
      <g filter={`url(#${filterId})`}>
        <PlacedPlan {...props} />
      </g>
    </>
  );
}
