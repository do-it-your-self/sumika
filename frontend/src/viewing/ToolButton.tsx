import type { LucideIcon } from "lucide-react";
import type { ComponentProps } from "react";

interface ToolButtonProps extends ComponentProps<"button"> {
  icon: LucideIcon;
  /** 画面には出さない、道具の名前 */
  label: string;
}

/** ツールバーの、アイコンだけのボタン。onClick を渡さないと、準備中として押せない。 */
export function ToolButton({
  icon: Icon,
  label,
  onClick,
  ...props
}: ToolButtonProps) {
  let title = label;
  if (!onClick) title = `${label}（準備中）`;
  return (
    <button
      type="button"
      aria-label={label}
      title={title}
      disabled={!onClick}
      onClick={onClick}
      className="grid size-14 place-content-center rounded-full outline-accent enabled:not-aria-pressed:hover:bg-foreground/10 disabled:opacity-50 aria-pressed:bg-accent aria-pressed:text-background data-droppable:outline-3 data-droppable:outline-dashed data-over:outline-solid"
      {...props}
    >
      <Icon aria-hidden="true" className="size-7" />
    </button>
  );
}
