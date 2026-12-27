import { type PointerEvent, useRef, useState } from "react";
import {
  distanceBetween,
  type FloorPoint,
} from "../overhead-map/floor-outline";
import { cornerReach, locateOnMap } from "../overhead-map/OverheadMap";

/**
 * 図の上を、角から反対の角へドラッグして、2 つの印を置く。置いた印は、ドラッグで動かす。
 * handlers は図の SVG に渡す。box は、ドラッグしている間の、範囲の 2 つの角。
 */
export function usePins(
  points: FloorPoint[],
  onChange: (points: FloorPoint[]) => void,
) {
  /** 押している間に動かしている印 */
  const movingRef = useRef<number | null>(null);
  /** 範囲を選び始めた所 */
  const startRef = useRef<FloorPoint | null>(null);
  const [box, setBox] = useState<[FloorPoint, FloorPoint] | null>(null);

  function letGo() {
    movingRef.current = null;
    startRef.current = null;
    setBox(null);
  }

  const handlers = {
    onPointerDown(event: PointerEvent<SVGSVGElement>) {
      if (event.button !== 0) return;
      const point = locateOnMap(event);
      const reach = cornerReach(event);
      const pressed = points.findIndex(
        (pin) => distanceBetween(pin, point) <= reach,
      );
      if (pressed === -1) startRef.current = point;
      else movingRef.current = pressed;
      event.currentTarget.setPointerCapture(event.pointerId);
    },
    onPointerMove(event: PointerEvent<SVGSVGElement>) {
      if (movingRef.current !== null) {
        onChange(points.with(movingRef.current, locateOnMap(event)));
      }
      if (startRef.current) setBox([startRef.current, locateOnMap(event)]);
    },
    onPointerUp(event: PointerEvent<SVGSVGElement>) {
      const start = startRef.current;
      if (start) {
        const end = locateOnMap(event);
        // 押しただけのときは、範囲を選んだことにしない
        if (distanceBetween(start, end) > cornerReach(event)) {
          onChange([start, end]);
        }
      }
      letGo();
    },
    onPointerCancel: letGo,
  };
  return { handlers, box };
}
