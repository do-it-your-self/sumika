import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { lazy, Suspense, useCallback } from "react";
import { useParams } from "react-router";
import type { EditedFloor, PlacedFloorPlan, RoomShape } from "../api";
import {
  getFloorPlanDrawingOptions,
  getFloorPlanDrawingQueryKey,
  getFloorsOptions,
  getFloorsQueryKey,
  getHouseMapQueryKey,
  getRoomDrawingOptions,
  getRoomDrawingQueryKey,
  getViewingQueryKey,
  saveDrawnRoomsMutation,
  saveFloorPlansMutation,
  saveFloorsMutation,
} from "../api/@tanstack/react-query.gen";
import {
  readReason,
  retryUnlessExplained,
} from "../property-documents/explain-failure";
import { fetchSplat } from "../viewing/fetch-splat";

// 3DGS を読む部品は大きいので、この画面を開くときに読み込む
const FloorPlanFlow = lazy(() => import("../floor-plans/FloorPlanFlow"));

/** 不動産会社が、内見の地図に出す間取り図を家に重ね、部屋の区画を決める画面。 */
export function FloorPlansPage() {
  const propertyId = Number(useParams().propertyId);
  const path = { property_id: propertyId };
  const queryClient = useQueryClient();
  const drawing = useQuery({
    ...getFloorPlanDrawingOptions({ path }),
    retry: retryUnlessExplained,
    // 資料の画面でファイルを消してから戻ったときに、消したファイルを出さない
    gcTime: 0,
  });
  const rooms = useQuery({
    ...getRoomDrawingOptions({ path }),
    retry: retryUnlessExplained,
  });
  const floors = useQuery({
    ...getFloorsOptions({ path }),
    retry: retryUnlessExplained,
  });

  function refresh(queryKeys: (readonly unknown[])[]) {
    return Promise.all(
      queryKeys.map((queryKey) => queryClient.invalidateQueries({ queryKey })),
    );
  }
  const savingFloors = useMutation({
    ...saveFloorsMutation(),
    // 階の高さを直すと、間取り図と部屋の高さも、内見を始める目の高さも変わる
    onSuccess: () =>
      refresh([
        getFloorsQueryKey({ path }),
        getFloorPlanDrawingQueryKey({ path }),
        getRoomDrawingQueryKey({ path }),
        getHouseMapQueryKey({ path }),
        getViewingQueryKey({ path }),
      ]),
  });
  const savingPlans = useMutation({
    ...saveFloorPlansMutation(),
    onSuccess: () =>
      refresh([
        getFloorPlanDrawingQueryKey({ path }),
        getFloorsQueryKey({ path }),
        getHouseMapQueryKey({ path }),
      ]),
  });
  const savingRooms = useMutation({
    ...saveDrawnRoomsMutation(),
    onSuccess: () =>
      refresh([
        getRoomDrawingQueryKey({ path }),
        getFloorsQueryKey({ path }),
        getHouseMapQueryKey({ path }),
      ]),
  });
  // 開いている間は同じ関数を渡し続ける。作り直した関数を渡すと、家も読み直される
  const fetchHouse = useCallback(
    (signal: AbortSignal) => fetchSplat(propertyId, signal),
    [propertyId],
  );

  function saveFloors(body: EditedFloor[], onSaved?: () => void) {
    if (queryClient.isMutating()) return;
    savingFloors.mutate({ path, body }, { onSuccess: onSaved });
  }

  function savePlans(body: PlacedFloorPlan[], onSaved?: () => void) {
    // 押した直後は、まだボタンが押せる。続けて押しても、1 回だけ送る
    if (queryClient.isMutating()) return;
    savingPlans.mutate({ path, body }, { onSuccess: onSaved });
  }

  function saveRooms(body: RoomShape[]) {
    if (queryClient.isMutating()) return;
    savingRooms.mutate({ path, body });
  }

  const loadError = [drawing, rooms, floors].find(
    (query) => query.isLoadingError,
  );

  return (
    <div className="mx-auto grid max-w-5xl gap-6">
      <h3 className="sr-only">間取り図</h3>
      {loadError && (
        <p role="alert" className="text-alert">
          {readReason(loadError.error) ??
            "読み込めませんでした。時間をおいて、画面を読み込み直してください"}
        </p>
      )}
      {drawing.data && rooms.data && floors.data && (
        <Suspense>
          <FloorPlanFlow
            propertyId={propertyId}
            fetchSplat={fetchHouse}
            drawing={drawing.data}
            rooms={rooms.data.rooms}
            floors={floors.data}
            edits={{
              isSaving: savingFloors.isPending,
              notice: describeSaving(savingFloors),
              onSave: saveFloors,
              onChange: savingFloors.reset,
            }}
            plans={{
              isSaving: savingPlans.isPending,
              notice: describeSaving(savingPlans),
              onSave: savePlans,
              onChange: savingPlans.reset,
            }}
            drawn={{
              isSaving: savingRooms.isPending,
              notice: describeSaving(savingRooms),
              onSave: saveRooms,
              onChange: savingRooms.reset,
            }}
          />
        </Suspense>
      )}
    </div>
  );
}

function describeSaving(saving: {
  isSuccess: boolean;
  isError: boolean;
  error: unknown;
}) {
  if (saving.isSuccess) return "保存しました";
  if (saving.isError) {
    return (
      readReason(saving.error) ??
      "保存できませんでした。時間をおいて、もう一度保存してください"
    );
  }
  return null;
}
