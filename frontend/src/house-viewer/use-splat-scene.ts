import { type RefObject, useEffect, useState } from "react";
import { download, type FetchFile } from "./download";
import { SplatScene } from "./splat-scene";
import type { Viewpoint } from "./viewpoint";

export type SplatSceneState =
  /** percent は届いた割合。残りが分からない間は無い */
  | { status: "loading"; percent?: number }
  | { status: "ready"; scene: SplatScene }
  | { status: "failed" };

const LOADING: SplatSceneState = { status: "loading" };

/** container の中に家を読み込み、多くても maxSplats 粒で描く。画面を離れると、ダウンロードを中断して片付ける。 */
export function useSplatScene(
  containerRef: RefObject<HTMLElement | null>,
  fetchSplat: FetchFile,
  start: Viewpoint,
  maxSplats: number,
): SplatSceneState {
  const [state, setState] = useState(LOADING);

  useEffect(() => {
    const container = containerRef.current;
    if (!container) return;

    const leaving = new AbortController();
    const { signal } = leaving;
    let scene: SplatScene | undefined;

    function show(next: SplatSceneState) {
      if (!signal.aborted) setState(next);
    }

    const load = async () => {
      try {
        scene = new SplatScene(container);
        const fileBytes = await download(fetchSplat, signal, (progress) =>
          show({ status: "loading", percent: Math.round(progress * 100) }),
        );
        // 展開と並べ替えにかかる時間は分からない
        show(LOADING);
        await scene.load(fileBytes, start, maxSplats);
        show({ status: "ready", scene });
      } catch (error) {
        if (signal.aborted) return;
        console.error(error);
        show({ status: "failed" });
      }
    };
    show(LOADING);
    void load();

    return () => {
      leaving.abort();
      scene?.dispose();
    };
  }, [containerRef, fetchSplat, start, maxSplats]);

  return state;
}
