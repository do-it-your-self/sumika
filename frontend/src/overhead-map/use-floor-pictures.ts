import { useEffect, useState } from "react";
import { drawFloors, type FloorPicture } from "./draw-floors";
import type { HouseSplatsState } from "./use-house-splats";

export type FloorPicturesState =
  | { status: "loading" }
  | { status: "ready"; pictures: FloorPicture[] }
  | { status: "failed" };

const LOADING: FloorPicturesState = { status: "loading" };

/** 読み込んだ家から、床の高さごとに、上から見た図を描く。floorHeights が別のものに替わると、描き直す。 */
export function useFloorPictures(
  house: HouseSplatsState,
  floorHeights: number[],
): FloorPicturesState {
  const [state, setState] = useState(LOADING);

  useEffect(() => {
    if (house.status !== "ready") {
      setState({ status: house.status });
      return;
    }
    let isLeaving = false;
    setState(LOADING);
    void drawFloors(house.splats, floorHeights).then((pictures) => {
      if (!isLeaving) setState({ status: "ready", pictures });
    });
    return () => {
      isLeaving = true;
    };
  }, [house, floorHeights]);

  return state;
}
