import { Menu } from "lucide-react";
import { useState } from "react";
import {
  MAX_SENSITIVITY,
  MIN_SENSITIVITY,
} from "../look-sensitivity/sensitivity";
import { QUALITIES, type ViewingQuality } from "../viewing-quality/quality";

const NAME_STYLE = "max-lg:w-20 max-lg:shrink-0";
const SLIDER_STYLE =
  "w-32 accent-accent max-lg:h-8 max-lg:min-w-0 max-lg:flex-1";

interface ViewingMenuProps {
  /** 床から目までの高さ（メートル） */
  eyeHeight: number;
  onEyeHeightChange: (eyeHeight: number) => void;
  lookSensitivity: number;
  onLookSensitivityChange: (sensitivity: number) => void;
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
  lookSensitivity,
  onLookSensitivityChange,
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
        <div className="relative flex h-10 items-center gap-6 rounded-full bg-panel shadow-md pr-1 pl-4 max-lg:h-auto max-lg:w-[min(22rem,calc(100vw-5rem))] max-lg:flex-col max-lg:items-stretch max-lg:gap-3 max-lg:rounded-2xl max-lg:p-4">
          <label className="flex items-center gap-3">
            <span className={NAME_STYLE}>目の高さ</span>
            <input
              type="range"
              min={0.5}
              max={1.8}
              step={0.1}
              value={eyeHeight}
              onChange={({ target }) => onEyeHeightChange(target.valueAsNumber)}
              // 選ばれたままだと、続けて押した矢印キーで、歩かずに高さが変わる
              onPointerUp={({ currentTarget }) => currentTarget.blur()}
              className={SLIDER_STYLE}
            />
            <span className="tabular-nums">{eyeHeight.toFixed(1)} m</span>
          </label>
          <label className="flex items-center gap-3">
            <span className={NAME_STYLE}>視点の感度</span>
            <input
              type="range"
              min={MIN_SENSITIVITY}
              max={MAX_SENSITIVITY}
              step={0.1}
              value={lookSensitivity}
              onChange={({ target }) =>
                onLookSensitivityChange(target.valueAsNumber)
              }
              onPointerUp={({ currentTarget }) => currentTarget.blur()}
              className={SLIDER_STYLE}
            />
            <span className="tabular-nums">
              {lookSensitivity.toFixed(1)} 倍
            </span>
          </label>
          {/* ラジオボタンにすると、続けて押した矢印キーで、歩かずに品質が変わる */}
          <fieldset className="flex items-center gap-3">
            <legend className={`float-left ${NAME_STYLE}`}>品質</legend>
            <div className="flex flex-1 rounded-full bg-field">
              {QUALITIES.map(({ value, label }) => (
                <button
                  key={value}
                  type="button"
                  aria-pressed={value === quality}
                  onClick={() => onQualityChange(value)}
                  className="flex-1 rounded-full px-4 leading-8 enabled:hover:bg-foreground/10 max-lg:leading-10 aria-pressed:bg-accent aria-pressed:text-background"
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
