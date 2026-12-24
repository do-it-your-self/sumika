import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { lazy, Suspense, useCallback } from "react";
import { Link, useParams } from "react-router";
import type { RoomShape } from "../api";
import {
  getHouseMapQueryKey,
  getRoomDrawingOptions,
  getRoomDrawingQueryKey,
  saveDrawnRoomsMutation,
} from "../api/@tanstack/react-query.gen";
import { SavedPlan } from "../floor-plans/SavedPlan";
import {
  readReason,
  retryUnlessExplained,
} from "../property-documents/explain-failure";
import { PropertyName } from "../property-documents/PropertyName";
import { fetchSplat } from "../viewing/fetch-splat";

// 3DGS を読む部品は大きいので、この画面を開くときに読み込む
const RoomsEditor = lazy(() => import("../rooms/RoomsEditor"));

/** 不動産会社が、内見の地図に出す部屋を描く画面。 */
export function RoomsPage() {
  const propertyId = Number(useParams().propertyId);
  const path = { property_id: propertyId };
  const queryClient = useQueryClient();
  const drawing = useQuery({
    ...getRoomDrawingOptions({ path }),
    retry: retryUnlessExplained,
  });
  const saving = useMutation({
    ...saveDrawnRoomsMutation(),
    onSuccess: () =>
      Promise.all(
        [getRoomDrawingQueryKey({ path }), getHouseMapQueryKey({ path })].map(
          (queryKey) => queryClient.invalidateQueries({ queryKey }),
        ),
      ),
  });
  // 開いている間は同じ関数を渡し続ける。作り直した関数を渡すと、家も読み直される
  const fetchHouse = useCallback(
    (signal: AbortSignal) => fetchSplat(propertyId, signal),
    [propertyId],
  );

  function save(body: RoomShape[]) {
    // 押した直後は、まだボタンが押せる。続けて押しても、1 回だけ送る
    if (queryClient.isMutating()) return;
    saving.mutate({ path, body });
  }

  let notice: string | null = null;
  if (saving.isSuccess) notice = "保存しました";
  if (saving.isError) {
    notice = "保存できませんでした。時間をおいて、もう一度保存してください";
  }

  if (drawing.isLoadingError) {
    return (
      <p role="alert" className="mx-auto max-w-5xl text-red-300">
        {readReason(drawing.error) ??
          "読み込めませんでした。時間をおいて、画面を読み込み直してください"}
      </p>
    );
  }
  return (
    <div className="mx-auto grid max-w-5xl gap-6">
      <div className="flex flex-wrap items-end justify-between gap-x-6 gap-y-2">
        <div className="grid gap-1">
          <h1 className="font-bold text-2xl">部屋</h1>
          <PropertyName propertyId={propertyId} />
        </div>
        <Link
          to={`/company/properties/${propertyId}/floor-plans`}
          className="underline"
        >
          間取り図を重ねる
        </Link>
      </div>
      {drawing.data?.floor_heights_m.length === 0 && (
        <p>この家は、床の高さがまだ測られていないので、部屋を描けません</p>
      )}
      {drawing.data && drawing.data.floor_heights_m.length > 0 && (
        <Suspense>
          <RoomsEditor
            fetchSplat={fetchHouse}
            floorHeights={drawing.data.floor_heights_m}
            saved={drawing.data.rooms}
            underlay={(floorHeight) => {
              const plan = drawing.data.floor_plans.find(
                (row) => row.floor_height_m === floorHeight,
              );
              return plan && <SavedPlan propertyId={propertyId} plan={plan} />;
            }}
            isSaving={saving.isPending}
            notice={notice}
            onSave={save}
            onChange={saving.reset}
          />
        </Suspense>
      )}
    </div>
  );
}
