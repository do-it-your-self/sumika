import { useQuery } from "@tanstack/react-query";
import type { PlacedFloorPlan } from "../api";
import { getPlanCandidateImageOptions } from "../api/@tanstack/react-query.gen";
import { PlanLines } from "./PlacedPlan";
import { usePlanImage } from "./use-plan-image";

interface SavedPlanProps {
  propertyId: number;
  plan: PlacedFloorPlan;
}

/** 会社が部屋を描くときの下敷き。 */
export function SavedPlan({ propertyId, plan }: SavedPlanProps) {
  const file = useQuery(
    getPlanCandidateImageOptions({
      path: { property_id: propertyId, file_id: plan.file_id },
      query: { page: plan.page_number },
    }),
  );
  const image = usePlanImage(file.data);
  if (!image) return null;
  return <PlanLines image={image} pins={plan.pins} />;
}
