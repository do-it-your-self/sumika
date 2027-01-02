import { useState } from "react";
import type {
  EditedFloor,
  Floor,
  FloorPlanDrawing,
  PlacedFloorPlan,
  RoomShape,
} from "../api";
import { FloorsEditor } from "../floors/FloorsEditor";
import { followFloors } from "../floors/floor-edits";
import { useHouseSlices } from "../floors/use-house-slices";
import type { FetchFile } from "../house-viewer/download";
import { ChoiceButtons } from "../overhead-map/ChoiceButtons";
import { nameFloor } from "../overhead-map/name-floor";
import { useFloorPictures } from "../overhead-map/use-floor-pictures";
import { useHouseSplats } from "../overhead-map/use-house-splats";
import { RoomsEditor } from "../rooms/RoomsEditor";
import { ChoosePlansStep } from "./ChoosePlansStep";
import { type FloorPlanDraft, startDraft } from "./draft";
import { FloorCountStep } from "./FloorCountStep";
import { FloorPlansEditor } from "./FloorPlansEditor";
import { draftPlans, moveChoice, startChoice } from "./plan-choice";
import { SavedPlan } from "./SavedPlan";
import { StepList } from "./StepList";

/** 進む順に並べる。手順を足すときは、ここに足し、下で中身を出す。 */
const STEPS = [
  { id: "count", name: "階数を決める" },
  { id: "floors", name: "階の高さを確かめる" },
  { id: "choose", name: "間取り図を選ぶ" },
  { id: "place", name: "図を重ねる" },
  { id: "rooms", name: "区画を決める" },
] as const;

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
  floors: Floor[];
  edits: Saving<EditedFloor[]>;
  plans: Saving<PlacedFloorPlan[]>;
  drawn: Saving<RoomShape[]>;
}

/** 階ごとの間取り図を選んで家に重ね、部屋の区画を決めるまでのウィザード。 */
export default function FloorPlanFlow({
  propertyId,
  fetchSplat,
  drawing,
  rooms,
  floors,
  edits,
  plans,
  drawn,
}: FloorPlanFlowProps) {
  const floorHeights = drawing.floor_heights_m;
  // 読み込みに時間がかかるので、階数や間取り図を選んでいる間に済ませる
  const house = useHouseSplats(fetchSplat);
  const slicing = useHouseSlices(house);
  const map = useFloorPictures(house, floorHeights);
  const [stepIndex, setStepIndex] = useState(0);
  const [chosen, setChosen] = useState(() =>
    startChoice(floorHeights, drawing.floor_plans),
  );
  const [floorCount, setFloorCount] = useState(() =>
    Math.max(drawing.building_floors ?? floorHeights.length, chosen.length, 1),
  );
  /** これまでに重ねたもの。選び直しても、同じ階に同じ図を選べば、また使う */
  const [placed, setPlaced] = useState(() =>
    drawing.floor_plans.map(startDraft),
  );
  /** 描いている途中のものを含む、すべての階の部屋 */
  const [drawnRooms, setDrawnRooms] = useState(rooms);
  const [floorHeight, setFloorHeight] = useState(floorHeights[0]);

  const step = STEPS[stepIndex].id;
  const goBack = () => setStepIndex(stepIndex - 1);
  const goNext = () => setStepIndex(stepIndex + 1);

  function place(moved: FloorPlanDraft) {
    const others = placed.filter(
      (row) =>
        row.floorHeight !== moved.floorHeight ||
        row.fileId !== moved.fileId ||
        row.pageNumber !== moved.pageNumber,
    );
    setPlaced([...others, moved]);
    plans.onChange();
  }

  function saveFloors(edited: EditedFloor[]) {
    edits.onSave(edited, () => {
      setChosen(moveChoice(chosen, floorHeights, edited));
      setPlaced(
        followFloors(
          placed,
          floorHeights,
          edited,
          (plan) => plan.floorHeight,
          (plan, height) => ({ ...plan, floorHeight: height }),
        ),
      );
      setDrawnRooms(
        followFloors(
          drawnRooms,
          floorHeights,
          edited,
          (room) => room.floor_height_m,
          (room, height) => ({ ...room, floor_height_m: height }),
        ),
      );
      setFloorHeight(edited[0].height_m);
      goNext();
    });
  }

  return (
    <div className="grid gap-6">
      <StepList names={STEPS.map(({ name }) => name)} current={stepIndex} />
      {step === "count" && (
        <FloorCountStep
          floorCount={floorCount}
          onDecide={(count) => {
            setFloorCount(count);
            setChosen(chosen.slice(0, count));
            goNext();
          }}
        />
      )}
      {/* 前の手順に戻っても、直している途中の階が残るように、隠すだけにする */}
      <div hidden={step !== "floors"}>
        <FloorsEditor
          key={nameFloors(floors)}
          slicing={slicing}
          saved={floors}
          floorCount={floorCount}
          {...edits}
          onSave={saveFloors}
          onBack={goBack}
          onNext={goNext}
        />
      </div>
      {step === "choose" && (
        <ChoosePlansStep
          propertyId={propertyId}
          candidates={drawing.candidates}
          floorCount={floorCount}
          chosen={chosen}
          onChange={(next) => {
            setChosen(next);
            plans.onChange();
          }}
          onBack={goBack}
          onNext={() => {
            setFloorHeight(floorHeights[0]);
            goNext();
          }}
        />
      )}
      {(step === "place" || step === "rooms") && (
        <div className="flex">
          <ChoiceButtons
            label="階"
            choices={floorHeights.map((height) => ({
              value: height,
              name: nameFloor(floorHeights, height),
            }))}
            chosen={floorHeight}
            onChoose={setFloorHeight}
          />
        </div>
      )}
      {step === "place" && (
        <FloorPlansEditor
          propertyId={propertyId}
          map={map}
          floorHeights={floorHeights}
          floorHeight={floorHeight}
          onChooseFloor={setFloorHeight}
          drafts={draftPlans(floorHeights, chosen, placed)}
          chosenCount={chosen.length}
          isSaving={plans.isSaving}
          notice={plans.notice}
          onSave={(body) => plans.onSave(body, goNext)}
          onChange={place}
          onBack={goBack}
        />
      )}
      {/* 前の手順に戻っても、描いている途中の部屋が残るように、隠すだけにする */}
      <div hidden={step !== "rooms"}>
        <RoomsEditor
          key={nameFloors(floors)}
          map={map}
          floorHeights={floorHeights}
          floorHeight={floorHeight}
          onChooseFloor={setFloorHeight}
          rooms={drawnRooms}
          underlay={(height) => {
            const plan = drawing.floor_plans.find(
              (row) => row.floor_height_m === height,
            );
            return plan && <SavedPlan propertyId={propertyId} plan={plan} />;
          }}
          onBack={goBack}
          {...drawn}
          onChange={(next) => {
            setDrawnRooms(next);
            drawn.onChange();
          }}
        />
      </div>
    </div>
  );
}

/** 保存してある階が変わったときに、前の階で直していた途中のものを残さないための key。 */
function nameFloors(floors: Floor[]) {
  return floors.map((floor) => floor.height_m).join();
}
