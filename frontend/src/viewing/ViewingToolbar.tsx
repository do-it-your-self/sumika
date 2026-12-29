import { PenLine, ShieldCheck, Sofa, StickyNote } from "lucide-react";
import { ToolButton } from "./ToolButton";

/** 家の画面を止めて使う道具。pen は「ペンメモ」、image は「壁紙・家具・カメラ」 */
export type ViewingTool = "pen" | "image";

interface ViewingToolbarProps {
  /** 使っている道具。歩いている間は無い */
  chosen?: ViewingTool;
  onChoose: (tool?: ViewingTool) => void;
  /** 残したメモの一覧を開く。道具ではないので、選んだ状態にはならない */
  onOpenMemos: () => void;
  /** チャットの開閉のボタンを置く所。ボタンは HouseChat が描く */
  chatPlaceRef: (element: HTMLDivElement | null) => void;
}

/**
 * 内見で使う道具を選ぶ。選べる道具は 1 つで、もう一度押すと、歩く状態に戻る。
 * チャットは、道具と一緒に開いておけるので、仕切りの右に分けて置く。
 */
export function ViewingToolbar({
  chosen,
  onChoose,
  onOpenMemos,
  chatPlaceRef,
}: ViewingToolbarProps) {
  function toggle(tool: ViewingTool) {
    if (tool === chosen) onChoose();
    else onChoose(tool);
  }

  return (
    <div
      role="toolbar"
      aria-label="道具"
      className="absolute inset-x-0 bottom-4 z-10 mx-auto flex w-fit items-center gap-1 rounded-full bg-panel p-1.5 shadow-md"
    >
      <ToolButton
        icon={PenLine}
        label="ペンメモ"
        aria-pressed={chosen === "pen"}
        onClick={() => toggle("pen")}
      />
      <ToolButton
        icon={StickyNote}
        label="メモの一覧"
        aria-haspopup="dialog"
        onClick={onOpenMemos}
      />
      <ToolButton
        icon={Sofa}
        label="壁紙・家具・カメラ"
        aria-pressed={chosen === "image"}
        onClick={() => toggle("image")}
      />
      <ToolButton icon={ShieldCheck} label="防犯評価" />
      <hr
        aria-orientation="vertical"
        className="mx-1 h-8 w-px border-0 bg-foreground/20"
      />
      <div ref={chatPlaceRef} />
    </div>
  );
}
