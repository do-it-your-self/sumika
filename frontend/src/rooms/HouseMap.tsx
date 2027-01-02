import { useQuery } from "@tanstack/react-query";
import { Map as MapIcon, Minus } from "lucide-react";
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

/** 今いる部屋の名前と、部屋へ移れる地図。間取り図の無い階にいる間は、出さない。 */
export function HouseMap({ propertyId, scene, onEnterRoom }: HouseMapProps) {
  const map = useQuery(
    getHouseMapOptions({ path: { property_id: propertyId } }),
  );
  if (map.isLoadingError) {
    return (
      <p
        role="alert"
        className="pointer-events-auto rounded-lg bg-panel shadow-md px-4 py-2 text-sm"
      >
        地図を読み込めませんでした
      </p>
    );
  }
  if (!map.data) return null;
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
  // どの階にもいないとき（外など）は、間取り図のある階を見せる
  const hasPlan = floor_plans.some(
    (plan) => floor === undefined || plan.floor_height_m === floor,
  );
  // 閉じている間は、地図のアイコンのボタンを左に置く。開いている間は、チャットと同じく、右上でたたむ。
  // 押したボタンから選んだ状態が外れないように、同じボタンの並びとアイコンだけを替える
  let ToggleIcon = MapIcon;
  let toggleOrder = "";
  if (isOpen) {
    ToggleIcon = Minus;
    // 地図の枠の余白に食い込ませて、右上の角に寄せる
    toggleOrder = "order-last -mt-1.5 -mr-1.5 ml-auto";
  }
  const pictures = useQuery({
    queryKey: ["floor-pictures", propertyId, floor_heights_m],
    queryFn: () => drawFloors(scene.splats, floor_heights_m),
    // 部屋が無ければ、地図の範囲を決めるのに使う
    enabled: isOpen && hasPlan && rooms.length === 0,
    // 描くのに 1 秒ほどかかるので、地図を閉じても、内見の間は持っておく
    staleTime: Infinity,
    gcTime: 0,
    // 手元の粒から描くので、通信が切れていてもよい
    networkMode: "always",
  });
  if (!hasPlan) return null;

  return (
    <section
      aria-label="家の地図"
      className="pointer-events-auto grid max-h-full gap-2 overflow-y-auto overflow-x-hidden rounded-lg bg-panel shadow-md p-2 text-sm"
    >
      {/* 部屋の名前が無いときは、ボタンだけにして、アイコンを枠の中央に置く */}
      <div className="flex items-center">
        <button
          type="button"
          aria-label={describeToggle(isOpen)}
          title={describeToggle(isOpen)}
          aria-expanded={isOpen}
          onClick={() => setIsOpen(!isOpen)}
          className={`grid size-9 place-content-center rounded-md hover:bg-foreground/10 ${toggleOrder}`}
        >
          <ToggleIcon className="size-5" aria-hidden />
        </button>
        <p
          aria-live="polite"
          className="max-w-48 flex-1 truncate font-bold not-empty:px-2"
        >
          {room?.name}
        </p>
      </div>
      {isOpen && (
        <FloorMap
          propertyId={propertyId}
          map={map}
          houseArea={pictures.data?.[0]?.area}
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
