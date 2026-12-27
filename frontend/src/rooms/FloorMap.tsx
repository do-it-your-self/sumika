import {
  type CSSProperties,
  useEffect,
  useMemo,
  useRef,
  useState,
} from "react";
import type { HouseMap, RoomInHouse } from "../api";
import type { SplatScene } from "../house-viewer/splat-scene";
import type { Viewpoint } from "../house-viewer/viewpoint";
import type { FloorPicture, MapArea } from "../overhead-map/draw-floors";
import {
  boundsOf,
  type FloorPoint,
  roomiestPoint,
} from "../overhead-map/floor-outline";
import { nameFloor } from "../overhead-map/name-floor";
import { OverheadMap } from "../overhead-map/OverheadMap";
import { PlanOnMap } from "./PlanOnMap";

/** 地図の大きさの上限（px） */
const MAX_WIDTH = 240;
const MAX_HEIGHT = 240;
/** 部屋のまわりに空ける長さ（メートル） */
const MARGIN = 1;
/** 名前の 1 文字の大きさ（px）。text-xs に合わせる */
const LETTER_SIZE = 12;

interface FloorMapProps {
  propertyId: number;
  map: HouseMap;
  /** 階ごとの、上から見た家の図。描き終わるまでは無い */
  pictures?: FloorPicture[];
  currentRoom?: RoomInHouse;
  currentFloor?: number;
  scene: SplatScene;
  onEnterRoom: (viewpoint: Viewpoint) => void;
}

/** 1 つの階を上から見た図。部屋を押すと、そこへ移る。 */
export function FloorMap({
  propertyId,
  map: { floor_heights_m: floors, floor_plans, rooms },
  pictures,
  currentRoom,
  currentFloor,
  scene,
  onEnterRoom,
}: FloorMapProps) {
  const [chosenFloor, setChosenFloor] = useState<number>();
  // 選んだ階を見せるのは、別の階へ移るまで
  const [lastFloor, setLastFloor] = useState(currentFloor);
  if (currentFloor !== lastFloor) {
    setLastFloor(currentFloor);
    setChosenFloor(undefined);
  }
  const shownFloor = chosenFloor ?? currentFloor ?? floors[0];

  const plan = floor_plans.find((row) => row.floor_height_m === shownFloor);
  const picture = pictures?.find((row) => row.floorHeight === shownFloor);
  const paper = useMemo(() => {
    const area = findRoomsArea(rooms) ?? picture?.area;
    if (area) return fitToMap(area);
  }, [rooms, picture]);
  if (!paper) return null;

  return (
    <>
      <div
        className="relative"
        style={{ width: paper.width, height: paper.height }}
      >
        {plan && (
          <PlanOnMap
            propertyId={propertyId}
            plan={plan}
            viewBox={paper.viewBox}
          />
        )}
        {picture && !plan && (
          <div className="absolute inset-0 overflow-hidden">
            <div className="absolute" style={paper.cover(picture.area)}>
              <OverheadMap picture={picture} aria-hidden />
            </div>
          </div>
        )}
        {rooms
          .filter((room) => room.floor_height_m === shownFloor)
          .map((room) => (
            <RoomArea
              key={room.id}
              room={room}
              paper={paper}
              isCurrent={room === currentRoom}
              onEnterRoom={onEnterRoom}
            />
          ))}
        {currentFloor === shownFloor && (
          <ViewerArrow scene={scene} paper={paper} />
        )}
      </div>
      {floors.length > 1 && (
        <div className="flex gap-1">
          {floors.map((floor) => (
            <button
              key={floor}
              type="button"
              aria-pressed={floor === shownFloor}
              onClick={() => setChosenFloor(floor)}
              className="flex-1 rounded-md leading-9 hover:bg-foreground/10 aria-pressed:bg-foreground/20"
            >
              {nameFloor(floors, floor)}
            </button>
          ))}
        </div>
      )}
    </>
  );
}

interface Paper {
  width: number;
  height: number;
  /** 地図に入る床の範囲。家の座標で描く SVG に渡す */
  viewBox: string;
  /** 床の上の点の、地図の左上からの位置（px） */
  place: (point: FloorPoint) => [x: number, y: number];
  /** 床の上の範囲に、ちょうど重なる位置と大きさ（px） */
  cover: (area: MapArea) => CSSProperties;
}

/** すべての階の部屋が入る範囲。階を切り替えても、同じ所を同じ大きさで出す。 */
function findRoomsArea(rooms: RoomInHouse[]): MapArea | undefined {
  if (rooms.length === 0) return;
  const { left, top, width, depth } = boundsOf(
    rooms.flatMap((room) => room.outline),
  );
  return {
    left: left - MARGIN,
    top: top - MARGIN,
    width: width + MARGIN * 2,
    height: depth + MARGIN * 2,
  };
}

function fitToMap({ left, top, width, height }: MapArea): Paper {
  const scale = Math.min(MAX_WIDTH / width, MAX_HEIGHT / height);
  return {
    width: width * scale,
    height: height * scale,
    viewBox: `${left} ${top} ${width} ${height}`,
    place: ([x, z]) => [(x - left) * scale, (z - top) * scale],
    cover: (area) => ({
      left: (area.left - left) * scale,
      top: (area.top - top) * scale,
      width: area.width * scale,
      height: area.height * scale,
    }),
  };
}

interface RoomAreaProps {
  room: RoomInHouse;
  paper: Paper;
  isCurrent: boolean;
  onEnterRoom: (viewpoint: Viewpoint) => void;
}

function RoomArea({ room, paper, isCurrent, onEnterRoom }: RoomAreaProps) {
  const { name, outline, viewpoint } = room;
  const corners = outline.map(paper.place);
  const { width, depth } = boundsOf(corners);
  const [labelX, labelY] = paper.place(
    useMemo(() => roomiestPoint(outline), [outline]),
  );
  const isNameShown =
    name.length * LETTER_SIZE <= width && depth >= LETTER_SIZE;

  return (
    <>
      {/* 部屋の形に切り抜いて、形の中だけを押せるようにする */}
      <button
        type="button"
        aria-label={`${name}へ移る`}
        title={name}
        aria-current={isCurrent && "location"}
        disabled={!viewpoint}
        onClick={() => viewpoint && onEnterRoom(viewpoint)}
        className="absolute inset-0 focus-visible:bg-accent/60 enabled:hover:bg-accent/25 aria-[current=location]:bg-accent/40"
        style={{
          clipPath: `polygon(${corners.map(([x, y]) => `${x}px ${y}px`).join()})`,
        }}
      />
      <svg
        aria-hidden="true"
        className="pointer-events-none absolute inset-0 size-full overflow-visible"
      >
        <polygon
          points={corners.join(" ")}
          className="fill-none stroke-foreground/60"
        />
      </svg>
      {isNameShown && (
        <span
          aria-hidden="true"
          className="-translate-1/2 pointer-events-none absolute whitespace-nowrap rounded-sm bg-panel/70 px-0.5 text-xs"
          style={{ left: labelX, top: labelY }}
        >
          {name}
        </span>
      )}
    </>
  );
}

interface ViewerArrowProps {
  scene: SplatScene;
  paper: Paper;
}

/** 今いる所と、向いている方。部屋の地図の外にいるときは、近い端に出す。 */
function ViewerArrow({ scene, paper }: ViewerArrowProps) {
  const arrowRef = useRef<SVGGElement>(null);

  // 歩くたびに動くので、React を通さずに、描き直しと同時に動かす
  useEffect(
    () =>
      scene.onDraw(() => {
        const { x, z, yaw } = scene.viewpoint;
        const [mapX, mapY] = paper.place([x, z]);
        const shownX = Math.min(paper.width, Math.max(0, mapX));
        const shownY = Math.min(paper.height, Math.max(0, mapY));
        const degrees = (-yaw * 180) / Math.PI;
        arrowRef.current?.setAttribute(
          "transform",
          `translate(${shownX} ${shownY}) rotate(${degrees})`,
        );
      }),
    [scene, paper],
  );

  return (
    <svg
      aria-hidden="true"
      className="pointer-events-none absolute inset-0 size-full overflow-visible"
    >
      <g ref={arrowRef}>
        <path
          d="M0 -9 L7 7 L0 3 L-7 7 Z"
          className="fill-accent stroke-2 stroke-panel"
          strokeLinejoin="round"
          paintOrder="stroke"
        />
      </g>
    </svg>
  );
}
