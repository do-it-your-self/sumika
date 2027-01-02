import { useEffect, useState } from "react";
import type { HouseSplatsState } from "../overhead-map/use-house-splats";
import { type HouseSlices, sliceHouse } from "./slice-house";

export type HouseSlicesState =
  | { status: "loading" }
  | { status: "ready"; slices: HouseSlices }
  | { status: "failed" };

/** 読み込んだ家を、どの高さでも切って見せられるようにする。 */
export function useHouseSlices(house: HouseSplatsState): HouseSlicesState {
  const [state, setState] = useState<HouseSlicesState>({ status: "loading" });

  useEffect(() => {
    if (house.status !== "ready") {
      setState({ status: house.status });
      return;
    }
    let isLeaving = false;
    setState({ status: "loading" });
    void sliceHouse(house.splats).then((slices) => {
      if (isLeaving) return;
      if (slices) setState({ status: "ready", slices });
      else setState({ status: "failed" });
    });
    return () => {
      isLeaving = true;
    };
  }, [house]);

  return state;
}
