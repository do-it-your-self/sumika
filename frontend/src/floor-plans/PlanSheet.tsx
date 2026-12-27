import type { FloorPoint } from "../overhead-map/floor-outline";
import { Pins, SelectionBox } from "./Pins";
import { usePins } from "./use-pins";
import type { PlanImage } from "./use-plan-image";

interface PlanSheetProps {
  image: PlanImage;
  /** 画像の幅を 1 としたときの位置 */
  points: FloorPoint[];
  onChange: (points: FloorPoint[]) => void;
}

/** 間取り図の画像。ドラッグした範囲の角に印を置く。 */
export function PlanSheet({ image, points, onChange }: PlanSheetProps) {
  const { handlers, box } = usePins(points, onChange);
  return (
    <svg
      role="img"
      aria-label="間取り図"
      viewBox={`0 0 1 ${image.height}`}
      className="absolute size-full cursor-crosshair touch-none"
      {...handlers}
    >
      <image href={image.url} width={1} height={image.height} />
      <Pins
        points={points}
        area={{ left: 0, top: 0, width: 1, height: image.height }}
      />
      <SelectionBox box={box} />
    </svg>
  );
}
