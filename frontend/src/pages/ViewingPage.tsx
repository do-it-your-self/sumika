import { lazy, Suspense, useState } from "react";
import { ErrorBoundary } from "../ErrorBoundary";
import { HouseChat } from "../house-chat/HouseChat";
import { LoadFailure } from "../house-viewer/LoadFailure";
import { LoadProgress } from "../house-viewer/LoadProgress";
import { getHouseToView } from "../viewing/house-to-view";

// 3D を描く部品は大きいので、内見の画面を開くときに読み込む
const HouseViewer = lazy(() => import("../house-viewer/HouseViewer"));

export function ViewingPage() {
  return (
    <main className="h-dvh overflow-hidden text-white">
      <ErrorBoundary fallback={<LoadFailure />}>
        <House />
      </ErrorBoundary>
    </main>
  );
}

function House() {
  // 開いている間は同じ値を渡し続ける。作り直した値を渡すと、家も読み直される
  const [{ scanKey, splatUrl, start }] = useState(getHouseToView);
  return (
    <div className="relative flex h-full flex-col landscape:flex-row">
      <div className="relative min-h-0 min-w-0 flex-1">
        <ErrorBoundary fallback={<LoadFailure />}>
          <Suspense fallback={<LoadProgress />}>
            <HouseViewer splatUrl={splatUrl} start={start} />
          </Suspense>
        </ErrorBoundary>
      </div>
      <HouseChat scanKey={scanKey} />
    </div>
  );
}
