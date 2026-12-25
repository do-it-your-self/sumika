import { Menu } from "lucide-react";
import { useState } from "react";

interface ViewingMenuProps {
  /** 床から目までの高さ（メートル） */
  eyeHeight: number;
  onEyeHeightChange: (eyeHeight: number) => void;
}

/** 内見の見え方を変えるメニュー。 */
export function ViewingMenu({
  eyeHeight,
  onEyeHeightChange,
}: ViewingMenuProps) {
  const [isOpen, setIsOpen] = useState(false);
  let action = "メニューを開く";
  if (isOpen) action = "メニューを閉じる";

  return (
    // 狭い画面では、開くと、左の物件の名前を覆う
    <div className="absolute top-4 right-4 z-20 flex flex-row-reverse gap-2 text-sm">
      <button
        type="button"
        aria-label={action}
        title={action}
        aria-expanded={isOpen}
        onClick={() => setIsOpen(!isOpen)}
        className="grid size-10 place-content-center rounded-full bg-panel shadow-md"
      >
        <Menu className="size-5" aria-hidden />
      </button>
      {isOpen && (
        <label className="flex items-center gap-3 rounded-full bg-panel shadow-md px-4 max-sm:w-[calc(100vw-5rem)]">
          目の高さ
          <input
            type="range"
            min={0.5}
            max={1.8}
            step={0.1}
            value={eyeHeight}
            onChange={({ target }) => onEyeHeightChange(target.valueAsNumber)}
            // 選ばれたままだと、続けて押した矢印キーで、歩かずに高さが変わる
            onPointerUp={({ currentTarget }) => currentTarget.blur()}
            className="w-32 accent-accent max-sm:flex-1"
          />
          <span className="tabular-nums">{eyeHeight.toFixed(1)} m</span>
        </label>
      )}
    </div>
  );
}
