import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { lazy, Suspense, useCallback } from "react";
import { useParams } from "react-router";
import type { WalkArea } from "../api";
import {
  getViewingQueryKey,
  getWalkAreaDrawingOptions,
  getWalkAreaDrawingQueryKey,
  saveWalkAreaMutation,
} from "../api/@tanstack/react-query.gen";
import { retryUnlessAnswered } from "../query-client";
import { fetchSplat } from "../viewing/fetch-splat";

// 3DGS を読む部品は大きいので、この画面を開くときに読み込む
const WalkAreaEditor = lazy(() => import("../walk-area/WalkAreaEditor"));

/** 不動産会社が、内見で歩ける範囲と、最初に立つ位置を決める画面。 */
export function WalkAreaPage() {
  const propertyId = Number(useParams().propertyId);
  const path = { property_id: propertyId };
  const queryClient = useQueryClient();
  const drawing = useQuery({
    ...getWalkAreaDrawingOptions({ path }),
    retry: retryUnlessAnswered,
  });
  const saving = useMutation({
    ...saveWalkAreaMutation(),
    onSuccess: () =>
      Promise.all(
        [
          getWalkAreaDrawingQueryKey({ path }),
          getViewingQueryKey({ path }),
        ].map((queryKey) => queryClient.invalidateQueries({ queryKey })),
      ),
  });
  // 開いている間は同じ関数を渡し続ける。作り直した関数を渡すと、家も読み直される
  const fetchHouse = useCallback(
    (signal: AbortSignal) => fetchSplat(propertyId, signal),
    [propertyId],
  );

  function save(body: WalkArea) {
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
    return <Failure reason={drawing.error.detail} />;
  }
  return (
    <div className="mx-auto grid max-w-5xl gap-6">
      <div className="grid gap-1">
        <h1 className="font-bold text-2xl">歩ける範囲</h1>
        {/* 名前が出たときに下が動かないように、いつも 1 行分の場所を取る */}
        <p className="wrap-anywhere min-h-6 text-foreground/70">
          {drawing.data?.property_name}
        </p>
      </div>
      {drawing.data?.floor_heights_m.length === 0 && (
        <p>この家は、床の高さがまだ測られていないので、範囲を描けません</p>
      )}
      {drawing.data && drawing.data.floor_heights_m.length > 0 && (
        <Suspense>
          <WalkAreaEditor
            fetchSplat={fetchHouse}
            floorHeights={drawing.data.floor_heights_m}
            saved={drawing.data.walk_area}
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

/** reason は、API が返した理由。つながらなかったときは、文ではない。 */
function Failure({ reason }: { reason: unknown }) {
  let text = "読み込めませんでした。時間をおいて、画面を読み込み直してください";
  if (typeof reason === "string") text = reason;
  return (
    <p role="alert" className="mx-auto max-w-5xl text-alert">
      {text}
    </p>
  );
}
