import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { lazy, Suspense, useCallback } from "react";
import { Link, useParams } from "react-router";
import type { FloorPlanDrawing, PlacedFloorPlan } from "../api";
import {
  getFloorPlanDrawingOptions,
  getHouseMapQueryKey,
  getRoomDrawingQueryKey,
  saveFloorPlansMutation,
} from "../api/@tanstack/react-query.gen";
import {
  readReason,
  retryUnlessExplained,
} from "../property-documents/explain-failure";
import { PropertyName } from "../property-documents/PropertyName";
import { fetchSplat } from "../viewing/fetch-splat";

// 3DGS を読む部品は大きいので、この画面を開くときに読み込む
const FloorPlansEditor = lazy(() => import("../floor-plans/FloorPlansEditor"));

/** 不動産会社が、内見の地図に出す間取り図を選んで、家に重ねる画面。 */
export function FloorPlansPage() {
  const propertyId = Number(useParams().propertyId);
  const drawing = useQuery({
    ...getFloorPlanDrawingOptions({ path: { property_id: propertyId } }),
    retry: retryUnlessExplained,
    // 資料の画面で画像を消してから戻ったときに、消した画像を出さない
    gcTime: 0,
  });

  return (
    <div className="mx-auto grid max-w-5xl gap-6">
      <div className="flex flex-wrap items-end justify-between gap-x-6 gap-y-2">
        <div className="grid gap-1">
          <h1 className="font-bold text-2xl">間取り図</h1>
          <PropertyName propertyId={propertyId} />
        </div>
        <Link
          to={`/company/properties/${propertyId}/rooms`}
          className="underline"
        >
          部屋を描く
        </Link>
      </div>
      {drawing.isLoadingError && (
        <p role="alert" className="text-red-300">
          {readReason(drawing.error) ??
            "読み込めませんでした。時間をおいて、画面を読み込み直してください"}
        </p>
      )}
      {drawing.data && (
        <FloorPlans propertyId={propertyId} drawing={drawing.data} />
      )}
    </div>
  );
}

interface FloorPlansProps {
  propertyId: number;
  drawing: FloorPlanDrawing;
}

function FloorPlans({ propertyId, drawing }: FloorPlansProps) {
  const path = { property_id: propertyId };
  const queryClient = useQueryClient();
  const saving = useMutation({
    ...saveFloorPlansMutation(),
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

  function save(body: PlacedFloorPlan[]) {
    // 押した直後は、まだボタンが押せる。続けて押しても、1 回だけ送る
    if (queryClient.isMutating()) return;
    saving.mutate({ path, body });
  }

  let notice: string | null = null;
  if (saving.isSuccess) notice = "保存しました";
  if (saving.isError) {
    notice =
      readReason(saving.error) ??
      "保存できませんでした。時間をおいて、もう一度保存してください";
  }

  if (drawing.floor_heights_m.length === 0) {
    return (
      <p>
        この家は、床の高さがまだ測られていないので、間取り図を重ねられません
      </p>
    );
  }
  if (drawing.candidates.length === 0) {
    return (
      <p>
        物件の資料に、画像がありません。
        <Link
          to={`/company/properties/${propertyId}/documents`}
          className="underline"
        >
          資料に間取り図の画像を足す
        </Link>
      </p>
    );
  }
  return (
    <Suspense>
      <FloorPlansEditor
        propertyId={propertyId}
        fetchSplat={fetchHouse}
        drawing={drawing}
        isSaving={saving.isPending}
        notice={notice}
        onSave={save}
        onChange={saving.reset}
      />
    </Suspense>
  );
}
