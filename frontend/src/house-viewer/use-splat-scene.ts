import { type RefObject, useEffect, useState } from "react";
import { download, type FetchFile } from "./download";
import { SplatScene } from "./splat-scene";
import type { Viewpoint } from "./viewpoint";

export type SplatSceneState =
  /** percent は届いた割合。残りが分からない間は無い */
  | { status: "loading"; percent?: number }
  /** isSwitching は、描く粒を選び直している間 */
  | { status: "ready"; scene: SplatScene; isSwitching: boolean }
  | { status: "failed" };

const LOADING: SplatSceneState = { status: "loading" };

/**
 * container の中に家を読み込み、多くても maxSplats 粒で描く。maxSplats が替わると、読み込んだ
 * 家から粒を選び直す。画面を離れると、ダウンロードを中断して片付ける。
 */
export function useSplatScene(
  containerRef: RefObject<HTMLElement | null>,
  fetchSplat: FetchFile,
  start: Viewpoint,
  maxSplats: number,
): SplatSceneState {
  const [state, setState] = useState(LOADING);
  const [firstMaxSplats] = useState(maxSplats);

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
        await scene.load(fileBytes, start, firstMaxSplats);
        show({ status: "ready", scene, isSwitching: false });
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
  }, [containerRef, fetchSplat, start, firstMaxSplats]);

  let scene: SplatScene | undefined;
  if (state.status === "ready") scene = state.scene;
  useEffect(() => {
    if (!scene || scene.maxSplats === maxSplats) return;
    const showSwitching = (isSwitching: boolean) =>
      setState((shown) => {
        if (shown.status !== "ready") return shown;
        return { ...shown, isSwitching };
      });
    let isLeft = false;
    showSwitching(true);
    const switchSplats = async () => {
      // 選ぶ間は画面が止まるので、待っていることを先に描く
      await untilPainted();
      if (isLeft) return;
      await scene.limitSplats(maxSplats);
      if (!isLeft) showSwitching(false);
    };
    void switchSplats();
    return () => {
      isLeft = true;
      showSwitching(false);
    };
  }, [scene, maxSplats]);

  return state;
}

/** 今の状態が画面に出るまで待つ。React が画面を変えるのが、次のフレームのあとになることがある。 */
async function untilPainted(): Promise<void> {
  await new Promise(requestAnimationFrame);
  await new Promise(requestAnimationFrame);
  await new Promise((resolve) => setTimeout(resolve));
}
