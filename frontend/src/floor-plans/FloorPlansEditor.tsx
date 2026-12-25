import { useQuery } from "@tanstack/react-query";
import { type ReactNode, useState } from "react";
import type { FloorPlanDrawing, PlacedFloorPlan } from "../api";
import { getPlanCandidateImageOptions } from "../api/@tanstack/react-query.gen";
import type { FetchFile } from "../house-viewer/download";
import { LoadFailure } from "../house-viewer/LoadFailure";
import { LoadProgress } from "../house-viewer/LoadProgress";
import { ChoiceButtons } from "../overhead-map/ChoiceButtons";
import { nameFloor } from "../overhead-map/name-floor";
import { OverheadMap } from "../overhead-map/OverheadMap";
import { useFloorPictures } from "../overhead-map/use-floor-pictures";
import { readReason } from "../property-documents/explain-failure";
import { retryUnlessAnswered } from "../query-client";
import { type FloorPlanDraft, pinsOf, startDraft } from "./draft";
import { PlanOnHouse } from "./PlanOnHouse";
import { PlanSheet } from "./PlanSheet";
import { usePlanImage } from "./use-plan-image";

const HINT =
  "家の図と間取り図で、同じ角を 2 か所ずつ押してください。離れた角を選ぶと、ずれにくくなります";

interface FloorPlansEditorProps {
  propertyId: number;
  fetchSplat: FetchFile;
  drawing: FloorPlanDrawing;
  isSaving: boolean;
  /** 保存できなかった理由か、保存したことの知らせ */
  notice: string | null;
  onSave: (plans: PlacedFloorPlan[]) => void;
  /** 重ね方が変わった */
  onChange: () => void;
}

/** 資料の画像から間取り図を選び、上から見た家の図に重ねる。 */
export default function FloorPlansEditor({
  propertyId,
  fetchSplat,
  drawing: { floor_heights_m: floorHeights, candidates, floor_plans },
  isSaving,
  notice,
  onSave,
  onChange,
}: FloorPlansEditorProps) {
  const map = useFloorPictures(fetchSplat, floorHeights);
  const [drafts, setDrafts] = useState(() => floor_plans.map(startDraft));
  const [floorHeight, setFloorHeight] = useState(floorHeights[0]);
  const [problem, setProblem] = useState<string | null>(null);

  const draft = drafts.find((row) => row.floorHeight === floorHeight);
  const file = useQuery({
    ...getPlanCandidateImageOptions({
      path: { property_id: propertyId, file_id: draft?.fileId ?? 0 },
    }),
    enabled: draft !== undefined,
    retry: retryUnlessAnswered,
  });
  const image = usePlanImage(file.data);

  function change(next: FloorPlanDraft[]) {
    if (isSaving) return;
    setDrafts(next);
    setProblem(null);
    onChange();
  }

  function chooseImage(fileId: number | null) {
    const others = drafts.filter((row) => row !== draft);
    if (fileId === null) change(others);
    else change([...others, { floorHeight, fileId, onImage: [], onFloor: [] }]);
  }

  function movePins(moved: Partial<FloorPlanDraft>) {
    change(
      drafts.map((row) => {
        if (row !== draft) return row;
        return { ...row, ...moved };
      }),
    );
  }

  function save() {
    const plans: PlacedFloorPlan[] = [];
    for (const row of drafts) {
      const pins = pinsOf(row);
      if (!pins) {
        setFloorHeight(row.floorHeight);
        setProblem("印が足りません。同じ角を 2 か所ずつ押してください");
        return;
      }
      const { floorHeight: floor_height_m, fileId: file_id } = row;
      plans.push({ floor_height_m, file_id, pins });
    }
    onSave(plans);
  }

  const picture =
    map.status === "ready" &&
    map.pictures.find((row) => row.floorHeight === floorHeight);
  const pictureName = `上から見た ${nameFloor(floorHeights, floorHeight)}`;

  return (
    <div className="grid gap-4">
      <div className="flex flex-wrap items-center gap-x-8 gap-y-3">
        <ChoiceButtons
          label="階"
          choices={floorHeights.map((height) => ({
            value: height,
            name: nameFloor(floorHeights, height),
          }))}
          chosen={floorHeight}
          onChoose={setFloorHeight}
        />
        <label className="flex min-w-0 items-center gap-3 text-sm">
          <span className="shrink-0">間取り図</span>
          <select
            value={draft?.fileId ?? ""}
            onChange={({ target }) => {
              if (target.value) chooseImage(Number(target.value));
              else chooseImage(null);
            }}
            className="min-w-0 max-w-72 rounded-lg bg-field px-4 py-2 text-base"
          >
            <option value="">使わない</option>
            {candidates.map(({ file_id, original_name }) => (
              <option key={file_id} value={file_id}>
                {original_name}
              </option>
            ))}
          </select>
        </label>
        <p className="text-sm text-foreground/70">
          選んだ画像は、内見する人にも見えます
        </p>
      </div>
      {draft && <p className="text-sm text-foreground/70">{HINT}</p>}
      <div className="grid gap-4 md:grid-cols-2">
        <Frame>
          {map.status === "loading" && <LoadProgress percent={map.percent} />}
          {map.status === "failed" && <LoadFailure />}
          {picture && draft && (
            <PlanOnHouse
              picture={picture}
              name={pictureName}
              draft={draft}
              image={image}
              onChange={(onFloor) => movePins({ onFloor })}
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
                onChange={(onImage) => movePins({ onImage })}
              />
            )}
          </Frame>
        )}
      </div>
      <div className="flex flex-wrap items-center gap-4">
        <button
          type="button"
          disabled={isSaving || map.status !== "ready"}
          onClick={save}
          className="rounded-lg bg-accent px-5 py-3 font-bold text-background disabled:opacity-50"
        >
          間取り図を保存する
        </button>
        <p role="status">{problem ?? notice}</p>
      </div>
    </div>
  );
}

function Frame({ children }: { children: ReactNode }) {
  return (
    // 縦に並べる狭い画面では、2 つの図を見比べられる高さにする
    <div
      data-house-picture
      className="relative h-72 overflow-hidden rounded-lg bg-panel text-foreground md:h-[calc(100dvh-27rem)] md:min-h-80"
    >
      {children}
    </div>
  );
}
