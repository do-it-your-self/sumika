import { useQuery } from "@tanstack/react-query";
import { Map as MapIcon } from "lucide-react";
import { useState } from "react";
import type { HouseMap as HouseMapDetail } from "../api";
import { getHouseMapOptions } from "../api/@tanstack/react-query.gen";
import type { SplatScene } from "../house-viewer/splat-scene";
import type { Viewpoint } from "../house-viewer/viewpoint";
import { drawFloors } from "../overhead-map/draw-floors";
import { FloorMap } from "./FloorMap";
import { useCurrentPlace } from "./use-current-place";

interface HouseMapProps {
  propertyId: number;
  scene: SplatScene;
  /** 地図で部屋を選んだとき */
  onEnterRoom: (viewpoint: Viewpoint) => void;
}

/** 家の表示に重ねる、今いる部屋の名前と、部屋へ移れる地図。床の高さを測っていない家では、出さない。 */
export function HouseMap({ propertyId, scene, onEnterRoom }: HouseMapProps) {
  const map = useQuery(
    getHouseMapOptions({ path: { property_id: propertyId } }),
  );
  if (map.isLoadingError) {
    return (
      <p
        role="alert"
        className="absolute top-28 right-4 portrait:top-40 rounded-lg bg-panel px-4 py-2 text-sm"
      >
        地図を読み込めませんでした
      </p>
    );
  }
  if (!map.data?.floor_heights_m.length) return null;
  return (
    <MapPanel
      propertyId={propertyId}
      map={map.data}
      scene={scene}
      onEnterRoom={onEnterRoom}
    />
  );
}

interface MapPanelProps extends HouseMapProps {
  map: HouseMapDetail;
}

function MapPanel({ propertyId, map, scene, onEnterRoom }: MapPanelProps) {
  const [isOpen, setIsOpen] = useState(hasRoomForMap);
  const { room, floor } = useCurrentPlace(scene, map);
  const { floor_heights_m, floor_plans, rooms } = map;
  const pictures = useQuery({
    queryKey: ["floor-pictures", propertyId, floor_heights_m],
    queryFn: () => drawFloors(scene.splats, floor_heights_m),
    // すべての階に間取り図があれば、要らない。部屋も無ければ、地図の範囲を決めるのに使う
    enabled:
      isOpen &&
      (rooms.length === 0 || floor_plans.length < floor_heights_m.length),
    // 描くのに 1 秒ほどかかるので、地図を閉じても、内見の間は持っておく
    staleTime: Infinity,
    gcTime: 0,
    // 手元の粒から描くので、通信が切れていてもよい
    networkMode: "always",
  });

  return (
    // 縦長の画面では、左上のボタンと、左下の歩く操作に重ならない所に収める
    <section
      aria-label="家の地図"
      className="absolute top-28 right-4 portrait:top-40 grid max-h-[calc(100%-8rem)] portrait:max-h-[calc(100%-19rem)] gap-2 overflow-y-auto overflow-x-hidden rounded-lg bg-panel p-2 text-sm"
    >
      <div className="flex items-center gap-2">
        <p aria-live="polite" className="max-w-48 flex-1 truncate font-bold">
          {room?.name}
        </p>
        <button
          type="button"
          aria-label={describeToggle(isOpen)}
          title={describeToggle(isOpen)}
          aria-expanded={isOpen}
          onClick={() => setIsOpen(!isOpen)}
          className="grid size-9 place-content-center rounded-md hover:bg-white/10"
        >
          <MapIcon className="size-5" aria-hidden />
        </button>
      </div>
      {isOpen && (
        <FloorMap
          propertyId={propertyId}
          map={map}
          pictures={pictures.data}
          currentRoom={room}
          currentFloor={floor}
          scene={scene}
          onEnterRoom={onEnterRoom}
        />
      )}
    </section>
  );
}

/** 地図を開いたままでも、家の表示が狭くならない広さがある。 */
function hasRoomForMap() {
  return window.matchMedia("(min-width: 64rem)").matches;
}

function describeToggle(isOpen: boolean) {
  if (isOpen) return "地図を閉じる";
  return "地図を開く";
}
