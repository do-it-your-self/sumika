import { ChevronsUpDown, type LucideIcon } from "lucide-react";

interface PanelTitleProps {
  icon: LucideIcon;
  name: string;
}

/** パネルの見出しに置く、アイコンだけのボタンの見た目。 */
export const HEADER_BUTTON =
  "grid size-11 place-content-center rounded-full not-aria-pressed:hover:bg-foreground/10 aria-pressed:bg-accent aria-pressed:text-background";

/** 右の列のパネルの名前。 */
export function PanelTitle({ icon: Icon, name }: PanelTitleProps) {
  return (
    <span className="flex items-center gap-2 px-2.5 font-bold">
      <Icon aria-hidden="true" className="size-5" />
      {name}
    </span>
  );
}

/** 見出しだけにしたパネル。行全体を押すと広がる。 */
export function CollapsedHeader({
  onExpand,
  ...title
}: PanelTitleProps & { onExpand: () => void }) {
  return (
    <button
      type="button"
      aria-label={`${title.name}を広げる`}
      aria-expanded="false"
      onClick={onExpand}
      className="flex w-full items-center justify-between rounded-2xl p-1.5 pr-4 leading-11 hover:bg-foreground/5"
    >
      <PanelTitle {...title} />
      <ChevronsUpDown aria-hidden="true" className="size-5" />
    </button>
  );
}
