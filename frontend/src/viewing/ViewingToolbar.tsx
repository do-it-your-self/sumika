import {
  type LucideIcon,
  PenLine,
  Rotate3d,
  ShieldCheck,
  Sofa,
} from "lucide-react";

interface ViewingToolbarProps {
  /** ペンを使っている間は true。歩いている間は false */
  isPenChosen: boolean;
  onPenChange: (isPenChosen: boolean) => void;
}

/** 内見で使う道具を切り替える。 */
export function ViewingToolbar({
  isPenChosen,
  onPenChange,
}: ViewingToolbarProps) {
  return (
    <div
      role="toolbar"
      aria-label="道具"
      className="absolute top-16 left-4 flex text-sm rounded-full bg-panel shadow-md p-1"
    >
      <ToolButton
        icon={Rotate3d}
        name="内見ビュー"
        isChosen={!isPenChosen}
        onClick={() => onPenChange(false)}
      />
      <ToolButton
        icon={PenLine}
        name="ペン質問・メモ"
        isChosen={isPenChosen}
        onClick={() => onPenChange(true)}
      />
      <ToolButton icon={Sofa} name="壁紙・家具・カメラ" />
      <ToolButton icon={ShieldCheck} name="防犯評価" />
    </div>
  );
}

interface ToolButtonProps {
  icon: LucideIcon;
  name: string;
  isChosen?: boolean;
  /** まだ使えない道具では渡さない */
  onClick?: () => void;
}

function ToolButton({ icon: Icon, name, isChosen, onClick }: ToolButtonProps) {
  let title: string | undefined;
  // 狭い画面では、まだ使えない道具はアイコンだけにする
  let nameStyle = "";
  if (!onClick) {
    title = `${name}（準備中）`;
    nameStyle = "max-lg:sr-only";
  }
  return (
    <button
      type="button"
      title={title}
      disabled={!onClick}
      aria-pressed={isChosen}
      onClick={onClick}
      className="flex items-center gap-1.5 rounded-full px-3 leading-8 max-sm:px-2 enabled:hover:bg-foreground/10 disabled:opacity-50 aria-pressed:bg-accent aria-pressed:text-background"
    >
      <Icon aria-hidden="true" className="size-4" />
      <span className={nameStyle}>{name}</span>
    </button>
  );
}
