import type { RoomShape } from "../api";
import { Corners } from "../overhead-map/Corners";
import { roomiestPoint } from "../overhead-map/floor-outline";

/** 名前の文字の大きさ（メートル）。図と一緒に大きくなる */
const LETTER_SIZE = 0.35;

interface DrawnRoomsProps {
  rooms: RoomShape[];
  floorHeight: number;
  /** 選んでいる部屋の番号 */
  selected: number | null;
}

/** 図の上に、その階の部屋の形と名前を描く。 */
export function DrawnRooms({ rooms, floorHeight, selected }: DrawnRoomsProps) {
  return rooms.map(({ name, floor_height_m, outline }, index) => {
    if (floor_height_m !== floorHeight) return null;
    const isSelected = index === selected;
    const [x, z] = roomiestPoint(outline);
    return (
      // biome-ignore lint/suspicious/noArrayIndexKey: 部屋は、番号で見分ける
      <g key={index} className="text-accent">
        <polygon
          points={outline.join(" ")}
          fill="currentColor"
          fillOpacity={0.25}
          stroke="currentColor"
          strokeWidth={2}
          vectorEffect="non-scaling-stroke"
        />
        <Corners corners={outline} isLarge={isSelected} />
        <text
          x={x}
          y={z}
          fontSize={LETTER_SIZE}
          textAnchor="middle"
          dominantBaseline="central"
          strokeWidth={LETTER_SIZE / 4}
          paintOrder="stroke"
          className="pointer-events-none fill-foreground stroke-panel"
        >
          {name}
        </text>
      </g>
    );
  });
}
