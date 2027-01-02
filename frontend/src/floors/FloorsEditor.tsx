import { useMemo, useState } from "react";
import type { EditedFloor, Floor } from "../api";
import { StepButtons } from "../floor-plans/StepButtons";
import { HouseLoading } from "../house-viewer/HouseLoading";
import { LoadFailure } from "../house-viewer/LoadFailure";
import { OverheadMap } from "../overhead-map/OverheadMap";
import { SmallButton } from "../overhead-map/SmallButton";
import {
  addFloor,
  findRemoved,
  findTooClose,
  isEdited,
  moveFloor,
  startEdits,
} from "./floor-edits";
import { HeightSlider } from "./HeightSlider";
import type { HouseSlices } from "./slice-house";
import type { HouseSlicesState } from "./use-house-slices";

interface FloorsEditorProps {
  slicing: HouseSlicesState;
  saved: Floor[];
  /** ウィザードで決めた、家の階数 */
  floorCount: number;
  isSaving: boolean;
  /** 保存できなかった理由 */
  notice: string | null;
  onSave: (floors: EditedFloor[]) => void;
  /** 階を直した */
  onChange: () => void;
  onBack: () => void;
  /** 階を直さずに進む */
  onNext: () => void;
}

/** 家を水平に切った断面を見ながら、スキャンから判定した階を直す。 */
export function FloorsEditor({
  slicing,
  saved,
  floorCount,
  isSaving,
  notice,
  onSave,
  onChange,
  onBack,
  onNext,
}: FloorsEditorProps) {
  const [floors, setFloors] = useState(() => startEdits(saved));
  const [chosenHeight, setChosenHeight] = useState(saved[0]?.height_m);
  const [problem, setProblem] = useState<string | null>(null);

  const lost = findRemoved(floors, saved).filter(
    (floor) => floor.has_floor_plan || floor.room_count > 0,
  );

  function change(next: EditedFloor[]) {
    setFloors(next);
    setProblem(null);
    onChange();
  }

  /** 高さが近すぎる階があれば、知らせて true を返す。 */
  function isTooClose(height: number, moving?: EditedFloor) {
    const close = findTooClose(floors, height, moving);
    if (close === -1) return false;
    setProblem(`${close + 1} 階の床に近すぎます。もっと離してください`);
    return true;
  }

  function goNext() {
    if (floors.length === 0) setProblem("階を 1 つ以上足してください");
    else if (isEdited(floors, saved)) onSave(floors);
    else onNext();
  }

  let slices: HouseSlices | undefined;
  if (slicing.status === "ready") slices = slicing.slices;
  const height = chosenHeight ?? slices?.lowest ?? 0;

  return (
    <div className="grid gap-4">
      <p>
        高さを動かして床が見える所を探し、階の床の高さが違っていたら直してください
      </p>
      <div className="grid grid-cols-[1fr_auto] gap-4 md:grid-cols-[1fr_auto_18rem]">
        <div
          data-house-picture
          className="relative h-72 overflow-hidden rounded-lg bg-panel text-foreground md:h-[calc(100dvh-24rem)] md:min-h-80"
        >
          {slicing.status === "loading" && <HouseLoading />}
          {slicing.status === "failed" && <LoadFailure />}
          {slices && <Slice slices={slices} height={height} />}
        </div>
        {slices && (
          <HeightSlider
            lowest={Math.min(
              slices.lowest,
              ...floors.map((floor) => floor.height_m),
            )}
            highest={Math.max(
              slices.highest,
              ...floors.map((floor) => floor.height_m),
            )}
            height={height}
            onChange={setChosenHeight}
            floors={floors}
          />
        )}
        {slices && (
          <div className="col-span-full grid content-start gap-4 md:col-span-1">
            <ul aria-label="階" className="grid gap-3">
              {floors.map((floor, index) => (
                <li
                  key={floor.height_m}
                  className="flex items-center justify-between gap-2"
                >
                  <span className="font-bold">{index + 1} 階</span>
                  <span className="flex gap-2">
                    <SmallButton
                      label={`${index + 1} 階を今の高さにする`}
                      disabled={isSaving || floor.height_m === height}
                      onClick={() => {
                        if (isTooClose(height, floor)) return;
                        change(moveFloor(floors, floor, height));
                      }}
                    >
                      今の高さにする
                    </SmallButton>
                    <SmallButton
                      label={`${index + 1} 階を消す`}
                      disabled={isSaving}
                      onClick={() =>
                        change(floors.filter((row) => row !== floor))
                      }
                    >
                      消す
                    </SmallButton>
                  </span>
                </li>
              ))}
            </ul>
            <div>
              <SmallButton
                disabled={isSaving}
                onClick={() => {
                  if (isTooClose(height)) return;
                  change(addFloor(floors, saved, height));
                }}
              >
                今の高さに階を足す
              </SmallButton>
            </div>
            {floors.length !== floorCount && (
              <p className="text-alert text-sm">
                家の階数は {floorCount} ですが、床は {floors.length} つあります
              </p>
            )}
            {lost.map((floor) => (
              <p key={floor.height_m} className="text-alert text-sm">
                {describeLost(floor, saved)}
              </p>
            ))}
          </div>
        )}
      </div>
      <StepButtons
        onBack={onBack}
        next="次へ"
        onNext={goNext}
        isNextDisabled={!slices}
        isSaving={isSaving}
        notice={problem ?? notice}
      />
    </div>
  );
}

function Slice({ slices, height }: { slices: HouseSlices; height: number }) {
  const picture = useMemo(() => slices.draw(height), [slices, height]);
  return (
    <OverheadMap
      picture={picture}
      role="img"
      aria-label="選んだ高さで切った家の断面"
    />
  );
}

/** 消した階と一緒に消えるもの。階の名前は、消す前に数えたもの。 */
function describeLost(floor: Floor, saved: Floor[]) {
  const contents: string[] = [];
  if (floor.has_floor_plan) contents.push("間取り図");
  if (floor.room_count > 0) contents.push(`${floor.room_count} つの部屋`);
  return `次へ進むと、元の ${saved.indexOf(floor) + 1} 階の${contents.join("と、")}も消えます`;
}
