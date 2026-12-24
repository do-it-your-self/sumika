import { useQuery } from "@tanstack/react-query";
import type { FloorPlanInHouse } from "../api";
import { getFloorPlanImageOptions } from "../api/@tanstack/react-query.gen";
import { PlacedPlan } from "../floor-plans/PlacedPlan";
import { usePlanImage } from "../floor-plans/use-plan-image";
import { retryUnlessAnswered } from "../query-client";

interface PlanOnMapProps {
  propertyId: number;
  plan: FloorPlanInHouse;
  /** 地図に入る床の範囲 */
  viewBox: string;
}

/** 内見の地図に敷く、会社が選んだ間取り図。 */
export function PlanOnMap({ propertyId, plan, viewBox }: PlanOnMapProps) {
  const file = useQuery({
    ...getFloorPlanImageOptions({
      path: { property_id: propertyId, floor_plan_id: plan.id },
    }),
    retry: retryUnlessAnswered,
    // 会社が重ね直すと、別の番号になる
    staleTime: Infinity,
  });
  const image = usePlanImage(file.data);
  if (!image) return null;
  return (
    <svg
      aria-hidden="true"
      viewBox={viewBox}
      className="absolute inset-0 size-full bg-white"
    >
      <PlacedPlan image={image} pins={plan.pins} />
    </svg>
  );
}
