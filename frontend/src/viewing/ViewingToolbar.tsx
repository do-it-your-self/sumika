import {
  type LucideIcon,
  PenLine,
  Rotate3d,
  ShieldCheck,
  Sofa,
} from "lucide-react";

/** ペンでできること */
export type PenTool = "circle" | "memo";

interface ViewingToolbarProps {
  /** 使っているペン。歩いている間は無い */
  pen?: PenTool;
  /** 無いときは、歩ける状態に戻す */
  onPenChange: (pen?: PenTool) => void;
}

/** 内見で使う道具を切り替える。ペンを選ぶと、下に、ペンでできることを出す。 */
export function ViewingToolbar({ pen, onPenChange }: ViewingToolbarProps) {
  return (
    <div className="absolute top-16 left-4 grid justify-items-start gap-2 text-sm">
      <div
        role="toolbar"
        aria-label="道具"
        className="flex rounded-full bg-panel shadow-md p-1"
      >
        <ToolButton
          icon={Rotate3d}
          name="内見ビュー"
          isChosen={!pen}
          onClick={() => onPenChange()}
        />
        <ToolButton
          icon={PenLine}
          name="ペン質問・メモ"
          isChosen={pen !== undefined}
          onClick={() => {
            if (!pen) onPenChange("circle");
          }}
        />
        <ToolButton icon={Sofa} name="壁紙・家具・カメラ" />
        <ToolButton icon={ShieldCheck} name="防犯評価" />
      </div>
      {pen && (
        <div className="flex rounded-full bg-panel shadow-md p-1">
          <PenButton
            name="囲んで聞く"
            isChosen={pen === "circle"}
            onClick={() => onPenChange("circle")}
          />
          <PenButton
            name="メモを書く"
            isChosen={pen === "memo"}
            onClick={() => onPenChange("memo")}
          />
        </div>
      )}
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

interface PenButtonProps {
  name: string;
  isChosen: boolean;
  onClick: () => void;
}

function PenButton({ name, isChosen, onClick }: PenButtonProps) {
  return (
    <button
      type="button"
      aria-pressed={isChosen}
      onClick={onClick}
      className="rounded-full px-3 leading-8 hover:bg-foreground/10 aria-pressed:bg-foreground/20"
    >
      {name}
    </button>
  );
}
