import { Menu } from "lucide-react";
import { useState } from "react";
import { QUALITIES, type ViewingQuality } from "../viewing-quality/quality";

interface ViewingMenuProps {
  /** 床から目までの高さ（メートル） */
  eyeHeight: number;
  onEyeHeightChange: (eyeHeight: number) => void;
  quality: ViewingQuality;
  onQualityChange: (quality: ViewingQuality) => void;
  /** 選んだ品質の姿に替えている間 */
  isSwitching: boolean;
  /** 選んだ品質を、次の内見のために残せなかった */
  isSaveFailed: boolean;
}

/** 内見の見え方を変えるメニュー。 */
export function ViewingMenu({
  eyeHeight,
  onEyeHeightChange,
  quality,
  onQualityChange,
  isSwitching,
  isSaveFailed,
}: ViewingMenuProps) {
  const [isOpen, setIsOpen] = useState(false);
  let action = "メニューを開く";
  if (isOpen) action = "メニューを閉じる";

  return (
    // 狭い画面では、開くと、左の物件の名前と道具を覆う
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
        <div className="relative flex h-10 items-center gap-6 rounded-full bg-panel shadow-md pr-1 pl-4 max-sm:h-auto max-sm:w-[calc(100vw-5rem)] max-sm:flex-col max-sm:items-stretch max-sm:gap-3 max-sm:rounded-2xl max-sm:p-4">
          <label className="flex items-center gap-3">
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
              className="w-32 accent-accent max-sm:min-w-0 max-sm:flex-1"
            />
            <span className="tabular-nums">{eyeHeight.toFixed(1)} m</span>
          </label>
          {/* ラジオボタンにすると、続けて押した矢印キーで、歩かずに品質が変わる */}
          <fieldset className="flex items-center gap-3">
            <legend className="float-left">品質</legend>
            <div className="flex flex-1 rounded-full bg-field">
              {QUALITIES.map(({ value, label }) => (
                <button
                  key={value}
                  type="button"
                  aria-pressed={value === quality}
                  onClick={() => onQualityChange(value)}
                  className="flex-1 rounded-full px-4 leading-8 enabled:hover:bg-foreground/10 max-sm:leading-10 aria-pressed:bg-accent aria-pressed:text-background"
                >
                  {label}
                </button>
              ))}
            </div>
          </fieldset>
          <div className="absolute top-full right-0 mt-2 grid justify-items-end gap-2">
            {isSwitching && (
              <p
                role="status"
                className="rounded-lg bg-panel shadow-md px-4 py-2"
              >
                品質を切り替えています
              </p>
            )}
            {isSaveFailed && (
              <p
                role="alert"
                className="rounded-lg bg-panel shadow-md px-4 py-2 text-alert"
              >
                品質を保存できませんでした。次に開くと、元の品質に戻ります。
              </p>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
