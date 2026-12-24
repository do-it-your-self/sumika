import { useQuery } from "@tanstack/react-query";
import { Map as MapIcon } from "lucide-react";
import { useState } from "react";
import type { RoomInHouse } from "../api";
import { listHouseRoomsOptions } from "../api/@tanstack/react-query.gen";
import type { SplatScene } from "../house-viewer/splat-scene";
import type { Viewpoint } from "../house-viewer/viewpoint";
import { FloorMap } from "./FloorMap";
import { useCurrentPlace } from "./use-current-place";

interface RoomMapProps {
  propertyId: number;
  scene: SplatScene;
  /** 地図で部屋を選んだとき */
  onEnterRoom: (viewpoint: Viewpoint) => void;
}

/** 家の表示に重ねる、今いる部屋の名前と、部屋へ移れる地図。会社が部屋を描いていなければ、出さない。 */
export function RoomMap({ propertyId, scene, onEnterRoom }: RoomMapProps) {
  const rooms = useQuery(
    listHouseRoomsOptions({ path: { property_id: propertyId } }),
  );
  if (rooms.isLoadingError) {
    return (
      <p
        role="alert"
        className="absolute top-28 right-4 rounded-lg bg-panel px-4 py-2 text-sm"
      >
        部屋の地図を読み込めませんでした
      </p>
    );
  }
  if (!rooms.data?.length) return null;
  return (
    <RoomPanel rooms={rooms.data} scene={scene} onEnterRoom={onEnterRoom} />
  );
}

interface RoomPanelProps extends Omit<RoomMapProps, "propertyId"> {
  rooms: RoomInHouse[];
}

function RoomPanel({ rooms, scene, onEnterRoom }: RoomPanelProps) {
  const [isOpen, setIsOpen] = useState(hasRoomForMap);
  const { floors, room, floor } = useCurrentPlace(scene, rooms);

  return (
    <section
      aria-label="部屋の地図"
      className="absolute top-28 right-4 grid max-h-[calc(100%-8rem)] gap-2 overflow-y-auto overflow-x-hidden rounded-lg bg-panel p-2 text-sm"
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
          rooms={rooms}
          floors={floors}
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
