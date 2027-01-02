import { PackedSplats, SplatFileType } from "@sparkjsdev/spark";
import { useEffect, useState } from "react";
import { download, type FetchFile } from "../house-viewer/download";

export type HouseSplatsState =
  | { status: "loading" }
  | { status: "ready"; splats: PackedSplats }
  | { status: "failed" };

const LOADING: HouseSplatsState = { status: "loading" };

/** 家の Splat を読み込む。fetchSplat が別のものに替わると、読み直す。 */
export function useHouseSplats(fetchSplat: FetchFile): HouseSplatsState {
  const [state, setState] = useState(LOADING);

  useEffect(() => {
    const leaving = new AbortController();
    const { signal } = leaving;

    const load = async () => {
      try {
        const fileBytes = await download(fetchSplat, signal);
        const splats = new PackedSplats({
          fileBytes,
          fileType: SplatFileType.PCSOGSZIP,
        });
        await splats.initialized;
        if (!signal.aborted) setState({ status: "ready", splats });
      } catch (error) {
        if (signal.aborted) return;
        console.error(error);
        setState({ status: "failed" });
      }
    };
    setState(LOADING);
    void load();

    return () => leaving.abort();
  }, [fetchSplat]);

  return state;
}
