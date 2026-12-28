import { PenLine, ShieldCheck, Sofa } from "lucide-react";
import { ToolButton } from "./ToolButton";

interface ViewingToolbarProps {
  /** ペンを使っている間は true。歩いている間は false */
  isPenChosen: boolean;
  onPenChange: (isPenChosen: boolean) => void;
  /** チャットの開閉のボタンを置く所。ボタンは HouseChat が描く */
  chatPlaceRef: (element: HTMLDivElement | null) => void;
}

/**
 * 内見で使う道具を選ぶ。選べる道具は 1 つで、もう一度押すと、歩く状態に戻る。
 * チャットは、道具と一緒に開いておけるので、仕切りの右に分けて置く。
 */
export function ViewingToolbar({
  isPenChosen,
  onPenChange,
  chatPlaceRef,
}: ViewingToolbarProps) {
  return (
    <div
      role="toolbar"
      aria-label="道具"
      className="absolute inset-x-0 bottom-4 z-10 mx-auto flex w-fit items-center gap-1 rounded-full bg-panel p-1.5 shadow-md"
    >
      <ToolButton
        icon={PenLine}
        label="ペン質問・メモ"
        aria-pressed={isPenChosen}
        onClick={() => onPenChange(!isPenChosen)}
      />
      <ToolButton icon={Sofa} label="壁紙・家具・カメラ" />
      <ToolButton icon={ShieldCheck} label="防犯評価" />
      <hr
        aria-orientation="vertical"
        className="mx-1 h-8 w-px border-0 bg-foreground/20"
      />
      <div ref={chatPlaceRef} />
    </div>
  );
}
