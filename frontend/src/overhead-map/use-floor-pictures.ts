import { PackedSplats, SplatFileType } from "@sparkjsdev/spark";
import { useEffect, useState } from "react";
import { download, type FetchFile } from "../house-viewer/download";
import { drawFloors, type FloorPicture } from "./draw-floors";

export type FloorPicturesState =
  /** percent は届いた割合。残りが分からない間は無い */
  | { status: "loading"; percent?: number }
  | { status: "ready"; pictures: FloorPicture[] }
  | { status: "failed" };

const LOADING: FloorPicturesState = { status: "loading" };

/**
 * 家の Splat を読み込み、床の高さごとに、上から見た図を描く。
 * fetchSplat か floorHeights が別のものに替わると、読み直す。
 */
export function useFloorPictures(
  fetchSplat: FetchFile,
  floorHeights: number[],
): FloorPicturesState {
  const [state, setState] = useState(LOADING);

  useEffect(() => {
    const leaving = new AbortController();
    const { signal } = leaving;

    function show(next: FloorPicturesState) {
      if (!signal.aborted) setState(next);
    }

    const load = async () => {
      try {
        const fileBytes = await download(fetchSplat, signal, (progress) =>
          show({ status: "loading", percent: Math.round(progress * 100) }),
        );
        show(LOADING);
        const splats = new PackedSplats({
          fileBytes,
          fileType: SplatFileType.PCSOGSZIP,
        });
        await splats.initialized;
        if (signal.aborted) return;
        const pictures = await drawFloors(splats, floorHeights);
        show({ status: "ready", pictures });
      } catch (error) {
        if (signal.aborted) return;
        console.error(error);
        show({ status: "failed" });
      }
    };
    show(LOADING);
    void load();

    return () => leaving.abort();
  }, [fetchSplat, floorHeights]);

  return state;
}
