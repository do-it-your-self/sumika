import type { MapArea } from "../overhead-map/draw-floors";
import type { FloorPoint } from "../overhead-map/floor-outline";

interface PinsProps {
  points: FloorPoint[];
  /** 図に出ている範囲 */
  area: MapArea;
}

/** ドラッグしている間の、選んでいる範囲。 */
export function SelectionBox({
  box,
}: {
  box: [FloorPoint, FloorPoint] | null;
}) {
  if (!box) return null;
  const [[x1, y1], [x2, y2]] = box;
  return (
    <rect
      data-selection
      x={Math.min(x1, x2)}
      y={Math.min(y1, y2)}
      width={Math.abs(x2 - x1)}
      height={Math.abs(y2 - y1)}
      fill="currentColor"
      fillOpacity={0.15}
      stroke="currentColor"
      strokeWidth={2}
      strokeDasharray="6 4"
      vectorEffect="non-scaling-stroke"
      className="pointer-events-none text-accent"
    />
  );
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
