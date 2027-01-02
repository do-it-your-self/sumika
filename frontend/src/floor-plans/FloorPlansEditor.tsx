import { useQuery } from "@tanstack/react-query";
import { type ReactNode, useState } from "react";
import type { PlacedFloorPlan } from "../api";
import { getPlanCandidateImageOptions } from "../api/@tanstack/react-query.gen";
import { HouseLoading } from "../house-viewer/HouseLoading";
import { LoadFailure } from "../house-viewer/LoadFailure";
import { nameFloor } from "../overhead-map/name-floor";
import { OverheadMap } from "../overhead-map/OverheadMap";
import type { FloorPicturesState } from "../overhead-map/use-floor-pictures";
import { readReason } from "../property-documents/explain-failure";
import { retryUnlessAnswered } from "../query-client";
import { type FloorPlanDraft, pinsOf } from "./draft";
import { PlanOnHouse } from "./PlanOnHouse";
import { PlanSheet } from "./PlanSheet";
import { StepButtons } from "./StepButtons";
import { usePlanImage } from "./use-plan-image";

interface FloorPlansEditorProps {
  propertyId: number;
  map: FloorPicturesState;
  /** 低い順 */
  floorHeights: number[];
  floorHeight: number;
  onChooseFloor: (floorHeight: number) => void;
  /** 階ごとに 1 つまで。間取り図を選んでいない階は無い */
  drafts: FloorPlanDraft[];
  /** 選んだ間取り図の数。スキャンで測れた階より多いことがある */
  chosenCount: number;
  isSaving: boolean;
  /** 保存できなかった理由か、保存したことの知らせ */
  notice: string | null;
  onSave: (plans: PlacedFloorPlan[]) => void;
  /** 1 つの階の、重ね方が変わった */
  onChange: (moved: FloorPlanDraft) => void;
  onBack: () => void;
}

/** 選んだ間取り図を、階ごとに、上から見た家の図に重ねる。 */
export function FloorPlansEditor({
  propertyId,
  map,
  floorHeights,
  floorHeight,
  onChooseFloor,
  drafts,
  chosenCount,
  isSaving,
  notice,
  onSave,
  onChange,
  onBack,
}: FloorPlansEditorProps) {
  const [problem, setProblem] = useState<string | null>(null);

  const draft = drafts.find((row) => row.floorHeight === floorHeight);
  const file = useQuery({
    ...getPlanCandidateImageOptions({
      path: { property_id: propertyId, file_id: draft?.fileId ?? 0 },
      query: { page: draft?.pageNumber ?? 1 },
    }),
    enabled: draft !== undefined,
    retry: retryUnlessAnswered,
  });
  const image = usePlanImage(file.data);

  function update(moved: Partial<FloorPlanDraft>) {
    if (isSaving || !draft) return;
    setProblem(null);
    onChange({ ...draft, ...moved });
  }

  function save() {
    const plans: PlacedFloorPlan[] = [];
    for (const row of drafts) {
      const pins = pinsOf(row);
      if (!pins) {
        onChooseFloor(row.floorHeight);
        setProblem(
          "間取り図と家の図の両方で、角から反対の角へドラッグしてください",
        );
        return;
      }
      plans.push({
        floor_height_m: row.floorHeight,
        file_id: row.fileId,
        page_number: row.pageNumber,
        pins,
      });
    }
    onSave(plans);
  }

  const picture =
    map.status === "ready" &&
    map.pictures.find((row) => row.floorHeight === floorHeight);
  const pictureName = `上から見た ${nameFloor(floorHeights, floorHeight)}`;

  return (
    <div className="grid gap-4">
      {chosenCount > floorHeights.length && (
        <p className="text-alert">
          スキャンで床の高さを測れた階は {floorHeights.length}{" "}
          つなので、それより上の階の間取り図は重ねられません
        </p>
      )}
      {!draft && <p>この階の間取り図は、選んでいません</p>}
      {draft && (
        <p aria-live="polite" className="font-bold">
          {nextAction(draft)}
        </p>
      )}
      <div className="grid gap-4 md:grid-cols-2">
        {draft && (
          <Frame>
            {file.isError && (
              <p role="alert" className="p-4 text-alert">
                {readReason(file.error) ?? "画像を読み込めませんでした"}
              </p>
            )}
            {image && (
              <PlanSheet
                image={image}
                points={draft.onImage}
                onChange={(onImage) => update({ onImage })}
              />
            )}
          </Frame>
        )}
        <Frame>
          {map.status === "loading" && <HouseLoading />}
          {map.status === "failed" && <LoadFailure />}
          {picture && draft && (
            <PlanOnHouse
              picture={picture}
              name={pictureName}
              draft={draft}
              image={image}
              onChange={(onFloor) => update({ onFloor })}
            />
          )}
          {picture && !draft && (
            <OverheadMap
              picture={picture}
              role="img"
              aria-label={pictureName}
            />
          )}
        </Frame>
      </div>
      <StepButtons
        onBack={onBack}
        next="保存して区画へ進む"
        onNext={save}
        isNextDisabled={map.status !== "ready"}
        isSaving={isSaving}
        notice={problem ?? notice}
      />
    </div>
  );
}

/** 2 つの図で、次にすること。 */
function nextAction({ onImage, onFloor }: FloorPlanDraft) {
  if (onImage.length < 2) {
    return "1. 間取り図の上で、角から反対の角へドラッグしてください";
  }
  if (onFloor.length < 2) {
    return "2. 上から見た家の図で、同じ角から反対の角へドラッグしてください";
  }
  return "重なりを確かめてください。丸を動かすか、ドラッグし直すと直せます";
}

function Frame({ children }: { children: ReactNode }) {
  return (
    // 縦に並べる狭い画面では、2 つの図を見比べられる高さにする
    <div
      data-house-picture
      className="relative h-72 overflow-hidden rounded-lg bg-panel text-foreground md:h-[calc(100dvh-24rem)] md:min-h-80"
    >
      {children}
    </div>
  );
}
