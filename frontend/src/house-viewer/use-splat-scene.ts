import { type RefObject, useEffect, useState } from "react";
import { SplatScene } from "./splat-scene";
import type { Viewpoint } from "./viewpoint";

export type SplatSceneState =
  | { status: "loading"; progress: number }
  | { status: "ready"; scene: SplatScene }
  | { status: "failed" };

const LOADING: SplatSceneState = { status: "loading", progress: 0 };

/** container の中に家を読み込む。画面を離れるときに片付ける。 */
export function useSplatScene(
  containerRef: RefObject<HTMLElement | null>,
  splatUrl: string,
  start: Viewpoint,
): SplatSceneState {
  const [state, setState] = useState(LOADING);

  useEffect(() => {
    const container = containerRef.current;
    if (!container) return;

    setState(LOADING);
    const scene = new SplatScene(container);
    let disposed = false;

    async function load() {
      try {
        await scene.load(splatUrl, start, (progress) => {
          if (!disposed) setState({ status: "loading", progress });
        });
        if (!disposed) setState({ status: "ready", scene });
      } catch (error) {
        if (disposed) return;
        console.error(error);
        setState({ status: "failed" });
      }
    }
    void load();

    return () => {
      disposed = true;
      scene.dispose();
    };
  }, [containerRef, splatUrl, start]);

  return state;
}
