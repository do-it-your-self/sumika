import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { lazy, Suspense, useCallback, useState } from "react";
import { useParams } from "react-router";
import type { PlacedFloorPlan, RoomShape } from "../api";
import {
  getFloorPlanDrawingOptions,
  getFloorPlanDrawingQueryKey,
  getHouseMapQueryKey,
  getRoomDrawingOptions,
  getRoomDrawingQueryKey,
  saveDrawnRoomsMutation,
  saveFloorPlansMutation,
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
  const [isPlanChanged, setIsPlanChanged] = useState(false);

  function refresh(queryKeys: (readonly unknown[])[]) {
    return Promise.all(
      queryKeys.map((queryKey) => queryClient.invalidateQueries({ queryKey })),
    );
  }
  const savingPlans = useMutation({
    ...saveFloorPlansMutation(),
    onSuccess: () => {
      setIsPlanChanged(false);
      return refresh([
        getFloorPlanDrawingQueryKey({ path }),
        getHouseMapQueryKey({ path }),
      ]);
    },
  });
  const savingRooms = useMutation({
    ...saveDrawnRoomsMutation(),
    onSuccess: () =>
      refresh([
        getRoomDrawingQueryKey({ path }),
        getHouseMapQueryKey({ path }),
      ]),
  });
  // 開いている間は同じ関数を渡し続ける。作り直した関数を渡すと、家も読み直される
  const fetchHouse = useCallback(
    (signal: AbortSignal) => fetchSplat(propertyId, signal),
    [propertyId],
  );

  function savePlans(body: PlacedFloorPlan[], onSaved?: () => void) {
    // 押した直後は、まだボタンが押せる。続けて押しても、1 回だけ送る
    if (queryClient.isMutating()) return;
    savingPlans.mutate({ path, body }, { onSuccess: onSaved });
  }

  function saveRooms(body: RoomShape[]) {
    if (queryClient.isMutating()) return;
    savingRooms.mutate({ path, body });
  }

  const loadError = [drawing, rooms].find((query) => query.isLoadingError);

  return (
    <div className="mx-auto grid max-w-5xl gap-6">
      <h3 className="sr-only">間取り図</h3>
      {loadError && (
        <p role="alert" className="text-alert">
          {readReason(loadError.error) ??
            "読み込めませんでした。時間をおいて、画面を読み込み直してください"}
        </p>
      )}
      {drawing.data?.floor_heights_m.length === 0 && (
        <p>
          この家は、床の高さがまだ測られていないので、間取り図を重ねたり、区画を決めたりできません
        </p>
      )}
      {drawing.data &&
        drawing.data.floor_heights_m.length > 0 &&
        rooms.data && (
          <Suspense>
            <FloorPlanFlow
              propertyId={propertyId}
              fetchSplat={fetchHouse}
              drawing={drawing.data}
              rooms={rooms.data.rooms}
              plans={{
                isSaving: savingPlans.isPending,
                notice: describeSaving(savingPlans),
                onSave: savePlans,
                onChange: () => {
                  setIsPlanChanged(true);
                  savingPlans.reset();
                },
              }}
              isPlanChanged={isPlanChanged}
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
