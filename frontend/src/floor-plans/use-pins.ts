import { type PointerEvent, useRef } from "react";
import {
  distanceBetween,
  type FloorPoint,
} from "../overhead-map/floor-outline";
import { cornerReach, locateOnMap } from "../overhead-map/OverheadMap";

export const PIN_COUNT = 2;

/** 図を押して 2 つの印を置き、置いた印を動かす。返すものを、図の SVG に渡す。 */
export function usePins(
  points: FloorPoint[],
  onChange: (points: FloorPoint[]) => void,
) {
  /** 押している間に動かしている印 */
  const movingRef = useRef<number | null>(null);

  function letGo() {
    movingRef.current = null;
  }

  return {
    onPointerDown(event: PointerEvent<SVGSVGElement>) {
      if (event.button !== 0) return;
      const point = locateOnMap(event);
      const reach = cornerReach(event);
      const pressed = points.findIndex(
        (pin) => distanceBetween(pin, point) <= reach,
      );
      if (pressed !== -1) movingRef.current = pressed;
      else if (points.length < PIN_COUNT) {
        movingRef.current = points.length;
        onChange([...points, point]);
      }
      event.currentTarget.setPointerCapture(event.pointerId);
    },
    onPointerMove(event: PointerEvent<SVGSVGElement>) {
      if (movingRef.current === null) return;
      onChange(points.with(movingRef.current, locateOnMap(event)));
    },
    onPointerUp: letGo,
    onPointerCancel: letGo,
  };
}
