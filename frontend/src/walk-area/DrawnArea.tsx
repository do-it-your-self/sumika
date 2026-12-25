import type { StandingPlace } from "../api";
import { Corners } from "../overhead-map/Corners";
import type { FloorPoint } from "../overhead-map/floor-outline";
import { cornersOf, type Drawing, type Shape, shapesOn } from "./drawing";

interface DrawnAreaProps {
  drawing: Drawing;
  floorHeight: number;
  selected: Shape | null;
}

/** 図の上に、その階の歩ける範囲と階段、最初に立つ位置を描く。 */
export function DrawnArea({ drawing, floorHeight, selected }: DrawnAreaProps) {
  const { start } = drawing;
  return (
    <>
      {shapesOn(drawing, floorHeight).map((shape) => {
        const { kind, index } = shape;
        const isSelected = selected?.kind === kind && selected.index === index;
        const corners = cornersOf(drawing, shape);
        return (
          <g
            key={`${kind}-${index}`}
            className="text-accent data-[kind=stairs]:text-sky-300"
            data-kind={kind}
          >
            {kind === "floors" && (
              <polygon
                points={corners.join(" ")}
                fill="currentColor"
                fillOpacity={0.25}
                stroke="currentColor"
                strokeWidth={2}
                vectorEffect="non-scaling-stroke"
              />
            )}
            {kind === "stairs" && (
              <StairsLine
                path={corners}
                width={drawing.stairs[index].width_m}
              />
            )}
            <Corners corners={corners} isLarge={isSelected} />
          </g>
        );
      })}
      {start?.floor_height_m === floorHeight && <StartMark start={start} />}
    </>
  );
}

function StairsLine({ path, width }: { path: FloorPoint[]; width: number }) {
  return (
    <>
      <polyline
        points={path.join(" ")}
        fill="none"
        stroke="currentColor"
        strokeOpacity={0.35}
        strokeWidth={width}
        strokeLinecap="round"
        strokeLinejoin="round"
      />
      <polyline
        points={path.join(" ")}
        fill="none"
        stroke="currentColor"
        strokeWidth={2}
        vectorEffect="non-scaling-stroke"
      />
    </>
  );
}

/** 最初に立つ位置。矢印の先が、見る向き。 */
function StartMark({ start: { x, z, yaw } }: { start: StandingPlace }) {
  return (
    <path
      d="M0 -0.45L0.27 0.27L0 0.12L-0.27 0.27Z"
      transform={`translate(${x} ${z}) rotate(${(-yaw * 180) / Math.PI})`}
      className="fill-foreground stroke-background"
      strokeWidth={2}
      vectorEffect="non-scaling-stroke"
    />
  );
}
