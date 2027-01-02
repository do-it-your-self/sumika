import type { EditedFloor } from "../api";
import { SLICE_STEP } from "./slice-house";

/** つまみの太さ（px）。つまみの真ん中は、この半分だけ端から離れた所までしか動かない */
const THUMB_SIZE = 16;

interface HeightSliderProps {
  lowest: number;
  highest: number;
  height: number;
  onChange: (height: number) => void;
  /** 低い順 */
  floors: EditedFloor[];
}

/** 断面の高さを選ぶ縦のスライダー。横に、階の床の高さを示す。 */
export function HeightSlider({
  lowest,
  highest,
  height,
  onChange,
  floors,
}: HeightSliderProps) {
  function bottomOf(at: number) {
    const share = (at - lowest) / (highest - lowest);
    return `calc(${THUMB_SIZE / 2}px + (100% - ${THUMB_SIZE}px) * ${share})`;
  }

  return (
    <div className="relative w-20">
      <input
        type="range"
        aria-label="断面の高さ"
        aria-valuetext={describeHeight(height, floors)}
        aria-orientation="vertical"
        min={lowest}
        max={highest}
        step={SLICE_STEP}
        value={height}
        onChange={({ target }) =>
          onChange(Math.round(target.valueAsNumber * 100) / 100)
        }
        className="absolute inset-y-0 left-0 h-full w-6 accent-accent [direction:rtl] [writing-mode:vertical-lr]"
      />
      {floors.map((floor, index) => (
        <button
          // 階は消したり足したりするが、どれも高さが違う
          key={floor.height_m}
          type="button"
          aria-label={`${index + 1} 階の床の高さへ動かす`}
          onClick={() => onChange(floor.height_m)}
          style={{ bottom: bottomOf(floor.height_m) }}
          className="absolute left-7 flex translate-y-1/2 items-center gap-1 whitespace-nowrap py-1 text-sm before:h-px before:w-3 before:bg-foreground"
        >
          {index + 1} 階
        </button>
      ))}
    </div>
  );
}

/** 一番近い下の階の床から、どれだけ上か。 */
function describeHeight(height: number, floors: EditedFloor[]) {
  const below = floors.findLastIndex((floor) => floor.height_m <= height);
  if (below === -1) return "一番下の階の床より下";
  const above = height - floors[below].height_m;
  return `${below + 1} 階の床から ${above.toFixed(2)} メートル上`;
}
