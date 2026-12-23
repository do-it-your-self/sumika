import { lazy, Suspense, useState } from "react";
import { ErrorBoundary } from "../ErrorBoundary";
import { LoadFailure } from "../house-viewer/LoadFailure";
import { LoadProgress } from "../house-viewer/LoadProgress";
import { getHouseToView } from "../viewing/house-to-view";

// 3D を描く部品は大きいので、内見の画面を開くときに読み込む
const HouseViewer = lazy(() => import("../house-viewer/HouseViewer"));

export function ViewingPage() {
  return (
    <main className="relative h-dvh overflow-hidden text-white">
      <ErrorBoundary fallback={<LoadFailure />}>
        <Suspense fallback={<LoadProgress />}>
          <House />
        </Suspense>
      </ErrorBoundary>
    </main>
  );
}

function House() {
  // 開いている間は同じ値を渡し続ける。作り直した値を渡すと、家も読み直される
  const [{ splatUrl, start }] = useState(getHouseToView);
  return <HouseViewer splatUrl={splatUrl} start={start} />;
}
