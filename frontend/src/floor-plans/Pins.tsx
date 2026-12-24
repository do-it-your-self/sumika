import type { MapArea } from "../overhead-map/draw-floors";
import type { FloorPoint } from "../overhead-map/floor-outline";

interface PinsProps {
  points: FloorPoint[];
  /** 図に出ている範囲 */
  area: MapArea;
}

/** 間取り図と家の図で、同じ所を指す印。どれとどれが組かを、番号で示す。 */
export function Pins({ points, area }: PinsProps) {
  const radius = Math.max(area.width, area.height) * 0.02;
  /** 番号を置く向き。図の端でも切れないように、真ん中の側に置く */
  function sideOf(at: number, middle: number) {
    if (at < middle) return 1;
    return -1;
  }

  return points.map(([x, y], index) => (
    // biome-ignore lint/suspicious/noArrayIndexKey: 印は、番号で見分ける
    <g key={index} className="pointer-events-none text-accent">
      {/* 押した所が隠れないように、輪と小さな点で示す */}
      <circle
        cx={x}
        cy={y}
        r={radius}
        fill="none"
        stroke="currentColor"
        strokeWidth={3}
        vectorEffect="non-scaling-stroke"
      />
      <circle cx={x} cy={y} r={radius / 5} fill="currentColor" />
      <text
        x={x + sideOf(x, area.left + area.width / 2) * radius * 2}
        y={y + sideOf(y, area.top + area.height / 2) * radius * 2}
        fontSize={radius * 2.4}
        strokeWidth={radius / 2}
        paintOrder="stroke"
        textAnchor="middle"
        dominantBaseline="central"
        className="fill-current stroke-panel font-bold"
      >
        {index + 1}
      </text>
    </g>
  ));
}
