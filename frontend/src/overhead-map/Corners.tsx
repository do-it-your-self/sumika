import type { FloorPoint } from "./floor-outline";

/** 描いた形の角。 */
export function Corners({
  corners,
  isLarge,
}: {
  corners: FloorPoint[];
  isLarge: boolean;
}) {
  let size = 9;
  if (isLarge) size = 15;
  // 長さ 0 の線の、丸い端だけを出す。図の大きさが変わっても、画面では同じ大きさに見える
  return (
    <path
      d={corners.map(([x, z]) => `M${x} ${z}h0`).join("")}
      stroke="currentColor"
      strokeWidth={size}
      strokeLinecap="round"
      vectorEffect="non-scaling-stroke"
    />
  );
}

/** 描いている途中の線。 */
export function DraftLine({ corners }: { corners: FloorPoint[] }) {
  return (
    <g className="text-foreground">
      <polyline
        points={corners.join(" ")}
        fill="none"
        stroke="currentColor"
        strokeWidth={2}
        vectorEffect="non-scaling-stroke"
      />
      <Corners corners={corners} isLarge={false} />
    </g>
  );
}
