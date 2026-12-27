import { useQuery } from "@tanstack/react-query";
import { type ReactNode, useState } from "react";
import { Link } from "react-router";
import type { FloorPlanDrawing, PlacedFloorPlan } from "../api";
import {
  getPlanCandidateImageOptions,
  getPlanCandidatePagesOptions,
} from "../api/@tanstack/react-query.gen";
import { LoadFailure } from "../house-viewer/LoadFailure";
import { LoadProgress } from "../house-viewer/LoadProgress";
import { nameFloor } from "../overhead-map/name-floor";
import { OverheadMap } from "../overhead-map/OverheadMap";
import { SmallButton } from "../overhead-map/SmallButton";
import type { FloorPicturesState } from "../overhead-map/use-floor-pictures";
import { readReason } from "../property-documents/explain-failure";
import { retryUnlessAnswered } from "../query-client";
import { type FloorPlanDraft, pinsOf, startDraft } from "./draft";
import { PlanOnHouse } from "./PlanOnHouse";
import { PlanSheet } from "./PlanSheet";
import { usePlanImage } from "./use-plan-image";

interface FloorPlansEditorProps {
  propertyId: number;
  map: FloorPicturesState;
  drawing: FloorPlanDrawing;
  floorHeight: number;
  onChooseFloor: (floorHeight: number) => void;
  isSaving: boolean;
  /** 保存できなかった理由か、保存したことの知らせ */
  notice: string | null;
  onSave: (plans: PlacedFloorPlan[]) => void;
  /** 重ね方が変わった */
  onChange: () => void;
}

/** 資料の画像か PDF の 1 ページを間取り図に選び、上から見た家の図に重ねる。 */
export function FloorPlansEditor({
  propertyId,
  map,
  drawing: { floor_heights_m: floorHeights, candidates, floor_plans },
  floorHeight,
  onChooseFloor,
  isSaving,
  notice,
  onSave,
  onChange,
}: FloorPlansEditorProps) {
  const [drafts, setDrafts] = useState(() => floor_plans.map(startDraft));
  const [problem, setProblem] = useState<string | null>(null);

  const draft = drafts.find((row) => row.floorHeight === floorHeight);
  const candidate = candidates.find((row) => row.file_id === draft?.fileId);
  const path = { property_id: propertyId, file_id: draft?.fileId ?? 0 };
  const file = useQuery({
    ...getPlanCandidateImageOptions({
      path,
      query: { page: draft?.pageNumber ?? 1 },
    }),
    enabled: draft !== undefined,
    retry: retryUnlessAnswered,
  });
  const pages = useQuery({
    ...getPlanCandidatePagesOptions({ path }),
    enabled: candidate?.content_type === "application/pdf",
    retry: retryUnlessAnswered,
  });
  const image = usePlanImage(file.data);

  function change(next: FloorPlanDraft[]) {
    if (isSaving) return;
    setDrafts(next);
    setProblem(null);
    onChange();
  }

  function chooseFile(fileId: number | null) {
    const others = drafts.filter((row) => row !== draft);
    if (fileId === null) change(others);
    else {
      const chosen = { floorHeight, fileId, pageNumber: 1 };
      change([...others, { ...chosen, onImage: [], onFloor: [] }]);
    }
  }

  function update(moved: Partial<FloorPlanDraft>) {
    change(
      drafts.map((row) => {
        if (row !== draft) return row;
        return { ...row, ...moved };
      }),
    );
  }

  /** ページが変わると、前のページに置いた印は使えない */
  function choosePage(pageNumber: number) {
    update({ pageNumber, onImage: [], onFloor: [] });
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

  if (candidates.length === 0) {
    return (
      <p>
        物件の資料に、画像も PDF もありません。
        <Link
          to={`/company/properties/${propertyId}/documents`}
          className="underline"
        >
          資料に間取り図を足す
        </Link>
      </p>
    );
  }

  const picture =
    map.status === "ready" &&
    map.pictures.find((row) => row.floorHeight === floorHeight);
  const pictureName = `上から見た ${nameFloor(floorHeights, floorHeight)}`;
  const pageCount = pages.data?.page_count ?? 1;

  return (
    <div className="grid gap-4">
      <div className="flex flex-wrap items-center gap-x-8 gap-y-3">
        <label className="flex min-w-0 items-center gap-3 text-sm">
          <span className="shrink-0">間取り図</span>
          <select
            value={draft?.fileId ?? ""}
            onChange={({ target }) => {
              if (target.value) chooseFile(Number(target.value));
              else chooseFile(null);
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
        {draft && pageCount > 1 && (
          <div className="flex items-center gap-3 text-sm">
            {draft.pageNumber > 1 && (
              <SmallButton onClick={() => choosePage(draft.pageNumber - 1)}>
                前のページ
              </SmallButton>
            )}
            <span>
              {draft.pageNumber} / {pageCount} ページ
            </span>
            {draft.pageNumber < pageCount && (
              <SmallButton onClick={() => choosePage(draft.pageNumber + 1)}>
                次のページ
              </SmallButton>
            )}
          </div>
        )}
        <p className="text-sm text-foreground/70">
          選んだ図は、内見する人にも見えます
        </p>
      </div>
      {draft && (
        <p aria-live="polite" className="font-bold">
          {nextAction(draft)}
        </p>
      )}
      <div className="grid gap-4 md:grid-cols-2">
        {draft && (
          <Frame>
            {(file.isError || pages.isError) && (
              <p role="alert" className="p-4 text-alert">
                {readReason(file.error ?? pages.error) ??
                  "画像を読み込めませんでした"}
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
          {map.status === "loading" && <LoadProgress percent={map.percent} />}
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
      <div className="flex flex-wrap items-center gap-4">
        <button
          type="button"
          disabled={isSaving || map.status !== "ready"}
          onClick={save}
          className="rounded-lg bg-accent px-5 py-3 font-bold text-background disabled:opacity-50"
        >
          保存して区画へ進む
        </button>
        <p role="status">{problem ?? notice}</p>
      </div>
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
