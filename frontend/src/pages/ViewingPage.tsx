import { HouseViewer } from "../house-viewer/HouseViewer";
import { getHouseToView } from "../viewing/house-to-view";

export default function ViewingPage() {
  const { splatUrl, start } = getHouseToView();

  return (
    <main className="relative h-dvh overflow-hidden text-white">
      <HouseViewer splatUrl={splatUrl} start={start} />
      <h1 className="pointer-events-none absolute top-6 left-6 rounded-2xl bg-panel px-4 py-2 font-bold text-lg">
        sumika
      </h1>
    </main>
  );
}
