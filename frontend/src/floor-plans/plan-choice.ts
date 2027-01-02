import type { EditedFloor, PlacedFloorPlan } from "../api";
import type { FloorPlanDraft } from "./draft";

/** 間取り図に選べる 1 枚。資料の画像か、PDF の 1 ページ。 */
export interface PlanPage {
  fileId: number;
  /** PDF の何ページ目か。画像は 1 */
  pageNumber: number;
}

export function isSamePage(one: PlanPage, other: PlanPage) {
  return one.fileId === other.fileId && one.pageNumber === other.pageNumber;
}

/**
 * 保存してある間取り図を、1 階から順に、選んだ状態にする。
 * 選んだ順が階になるので、間取り図の無い階があれば、その下の階までにする。
 */
export function startChoice(
  floorHeights: number[],
  saved: PlacedFloorPlan[],
): PlanPage[] {
  const chosen: PlanPage[] = [];
  for (const height of floorHeights) {
    const plan = saved.find((row) => row.floor_height_m === height);
    if (!plan) break;
    chosen.push({ fileId: plan.file_id, pageNumber: plan.page_number });
  }
  return chosen;
}

/**
 * 階を直したあとも、選んだ間取り図を、選んだときと同じ階に当てる。floorHeights は直す前の階。
 * まだ階の無かった間取り図は、足した階に当てる。間取り図の無い階があれば、その下の階までにする。
 */
export function moveChoice(
  chosen: PlanPage[],
  floorHeights: number[],
  edited: EditedFloor[],
): PlanPage[] {
  const waiting = chosen.slice(floorHeights.length);
  const moved: PlanPage[] = [];
  for (const { previous_height_m } of edited) {
    let page: PlanPage | undefined;
    if (previous_height_m === null) page = waiting.shift();
    else page = chosen[floorHeights.indexOf(previous_height_m)];
    if (!page) return moved;
    moved.push(page);
  }
  return [...moved, ...waiting];
}

/** 選んでいなければ最後に足し、選んであれば外して、後ろの番号を詰める。 */
export function togglePage(chosen: PlanPage[], page: PlanPage): PlanPage[] {
  const others = chosen.filter((row) => !isSamePage(row, page));
  if (others.length < chosen.length) return others;
  return [...chosen, page];
}

/** 選んだ順に、低い階から 1 枚ずつ当てる。前に同じ階に重ねたものは、印も使う。 */
export function draftPlans(
  floorHeights: number[],
  chosen: PlanPage[],
  placed: FloorPlanDraft[],
): FloorPlanDraft[] {
  return chosen.slice(0, floorHeights.length).map((page, index) => {
    const floorHeight = floorHeights[index];
    const before = placed.find(
      (row) => row.floorHeight === floorHeight && isSamePage(row, page),
    );
    return before ?? { ...page, floorHeight, onImage: [], onFloor: [] };
  });
}
