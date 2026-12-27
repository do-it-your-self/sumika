import { useEffect, useRef } from "react";
import { useBlocker } from "react-router";

/**
 * 保存していない入力があるうちは、ほかの画面へ移る前に止める。
 * リンク、メニュー、ブラウザーの戻るのどれでも止まる。返すものを、LeaveDialog に渡す。
 */
export function useLeaveCheck(hasInput: boolean) {
  const ref = useRef<HTMLDialogElement>(null);
  const blocker = useBlocker(
    ({ currentLocation, nextLocation }) =>
      hasInput && currentLocation.pathname !== nextLocation.pathname,
  );

  useEffect(() => {
    if (blocker.state === "blocked") ref.current?.showModal();
  }, [blocker.state]);

  // 画面を閉じるときと読み込み直すときは、ブラウザーが確かめる
  useEffect(() => {
    if (!hasInput) return;
    const warn = (event: BeforeUnloadEvent) => event.preventDefault();
    window.addEventListener("beforeunload", warn);
    return () => window.removeEventListener("beforeunload", warn);
  }, [hasInput]);

  return {
    ref,
    onLeave: () => blocker.proceed?.(),
    onClose: () => {
      if (blocker.state === "blocked") blocker.reset();
    },
  };
}
