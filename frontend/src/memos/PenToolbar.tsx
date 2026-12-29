import { Redo2, Undo2 } from "lucide-react";
import type { ComponentProps } from "react";
import { PEN_COLORS, PEN_WIDTHS, type Pen } from "../handwriting/pen";

/** 太さのボタンに出す丸の大きさ */
const DOTS = { thin: "size-1", medium: "size-2", thick: "size-3.5" };

interface PenToolbarProps {
  pen: Pen;
  onPenChange: (pen: Pen) => void;
  canUndo: boolean;
  canRedo: boolean;
  onUndo: () => void;
  onRedo: () => void;
}

/** 手書きの間、紙の上に浮かせる道具。太さ、色、戻る、進む。 */
export function PenToolbar({
  pen,
  onPenChange,
  canUndo,
  canRedo,
  onUndo,
  onRedo,
}: PenToolbarProps) {
  return (
    <div
      role="toolbar"
      aria-label="ペンの道具"
      className="-translate-x-1/2 absolute top-2 left-1/2 z-10 flex gap-2 rounded-full bg-panel p-1 shadow-md"
    >
      <div className="flex">
        {PEN_WIDTHS.map(({ width, label }) => (
          <ToolButton
            key={width}
            label={label}
            aria-pressed={pen.width === width}
            onClick={() => onPenChange({ ...pen, width })}
          >
            <span className={`rounded-full bg-current ${DOTS[width]}`} />
          </ToolButton>
        ))}
      </div>
      <div className="flex">
        {PEN_COLORS.map(({ color, label, value }) => (
          <ToolButton
            key={color}
            label={label}
            aria-pressed={pen.color === color}
            onClick={() => onPenChange({ ...pen, color })}
          >
            {/* 黒の value は currentColor なので、色は外側の要素に付けて受け継がせる */}
            <span style={{ color: value }}>
              <span className="block size-4 rounded-full bg-current" />
            </span>
          </ToolButton>
        ))}
      </div>
      <div className="flex">
        <ToolButton label="戻る" disabled={!canUndo} onClick={onUndo}>
          <Undo2 aria-hidden="true" className="size-4" />
        </ToolButton>
        <ToolButton label="進む" disabled={!canRedo} onClick={onRedo}>
          <Redo2 aria-hidden="true" className="size-4" />
        </ToolButton>
      </div>
    </div>
  );
}

interface ToolButtonProps extends ComponentProps<"button"> {
  label: string;
}

function ToolButton({ label, ...props }: ToolButtonProps) {
  return (
    <button
      type="button"
      aria-label={label}
      title={label}
      className="grid size-8 place-content-center rounded-full enabled:hover:bg-foreground/10 disabled:opacity-40 aria-pressed:ring-2 aria-pressed:ring-accent aria-pressed:ring-inset"
      {...props}
    />
  );
}
