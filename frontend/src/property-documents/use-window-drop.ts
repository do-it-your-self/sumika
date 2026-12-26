import { useEffect, useEffectEvent } from "react";

/**
 * 画面のどこにファイルやフォルダを落としても、受け取る。
 * 受け取らないと、ブラウザーがそのファイルを開いて、画面から離れてしまう。
 */
export function useWindowDrop(onDrop: (dropped: DataTransfer) => void) {
  const receive = useEffectEvent((event: DragEvent) => {
    if (!event.dataTransfer?.types.includes("Files")) return;
    event.preventDefault();
    if (event.type === "drop") onDrop(event.dataTransfer);
  });

  useEffect(() => {
    const listener = (event: DragEvent) => receive(event);
    window.addEventListener("dragover", listener);
    window.addEventListener("drop", listener);
    return () => {
      window.removeEventListener("dragover", listener);
      window.removeEventListener("drop", listener);
    };
  }, []);
}
