import { useState } from "react";
import type { FloorPlanDrawing, PlacedFloorPlan, RoomShape } from "../api";
import type { FetchFile } from "../house-viewer/download";
import { ChoiceButtons } from "../overhead-map/ChoiceButtons";
import { nameFloor } from "../overhead-map/name-floor";
import { useFloorPictures } from "../overhead-map/use-floor-pictures";
import { RoomsEditor } from "../rooms/RoomsEditor";
import { FloorPlansEditor } from "./FloorPlansEditor";
import { SavedPlan } from "./SavedPlan";

const STEPS = [
  { value: "plans", name: "1. 図を重ねる" },
  { value: "rooms", name: "2. 区画を決める" },
] as const;
type Step = (typeof STEPS)[number]["value"];

interface Saving<Body> {
  isSaving: boolean;
  /** 保存できなかった理由か、保存したことの知らせ */
  notice: string | null;
  onSave: (body: Body, onSaved?: () => void) => void;
  /** 描いたものが変わった */
  onChange: () => void;
}

interface FloorPlanFlowProps {
  propertyId: number;
  fetchSplat: FetchFile;
  drawing: FloorPlanDrawing;
  rooms: RoomShape[];
  plans: Saving<PlacedFloorPlan[]>;
  /** 重ね方を、保存せずに変えてある */
  isPlanChanged: boolean;
  drawn: Saving<RoomShape[]>;
}

/** 間取り図を家に重ねてから、部屋の区画を決める。2 つの段階は、階と家の図を分け合う。 */
export default function FloorPlanFlow({
  propertyId,
  fetchSplat,
  drawing,
  rooms,
  plans,
  isPlanChanged,
  drawn,
}: FloorPlanFlowProps) {
  const floorHeights = drawing.floor_heights_m;
  const map = useFloorPictures(fetchSplat, floorHeights);
  const [step, setStep] = useState<Step>("plans");
  const [floorHeight, setFloorHeight] = useState(floorHeights[0]);

  return (
    <div className="grid gap-4">
      <div className="flex flex-wrap items-center gap-x-8 gap-y-3">
        <ChoiceButtons<Step>
          label="段階"
          choices={[...STEPS]}
          chosen={step}
          onChoose={setStep}
        />
        <ChoiceButtons
          label="階"
          choices={floorHeights.map((height) => ({
            value: height,
            name: nameFloor(floorHeights, height),
          }))}
          chosen={floorHeight}
          onChoose={setFloorHeight}
        />
        {step === "rooms" && isPlanChanged && (
          <p className="text-sm text-alert">
            間取り図の重ね方は、保存していません
          </p>
        )}
      </div>
      {/* 段階を行き来しても、途中のものが残るように、隠すだけにする */}
      <div hidden={step !== "plans"}>
        <FloorPlansEditor
          propertyId={propertyId}
          map={map}
          drawing={drawing}
          floorHeight={floorHeight}
          onChooseFloor={setFloorHeight}
          {...plans}
          onSave={(body) => plans.onSave(body, () => setStep("rooms"))}
        />
      </div>
      <div hidden={step !== "rooms"}>
        <RoomsEditor
          map={map}
          floorHeights={floorHeights}
          floorHeight={floorHeight}
          onChooseFloor={setFloorHeight}
          saved={rooms}
          underlay={(height) => {
            const plan = drawing.floor_plans.find(
              (row) => row.floor_height_m === height,
            );
            return plan && <SavedPlan propertyId={propertyId} plan={plan} />;
          }}
          {...drawn}
        />
      </div>
    </div>
  );
}
