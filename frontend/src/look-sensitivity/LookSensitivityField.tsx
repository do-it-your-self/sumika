import { MAX_SENSITIVITY, MIN_SENSITIVITY } from "./sensitivity";
import { useLookSensitivity } from "./use-look-sensitivity";

/** 視点の感度を選ぶ欄。動かすと、すぐに保存する。 */
export function LookSensitivityField() {
  const [sensitivity, choose] = useLookSensitivity();

  return (
    <label className="grid grid-cols-[1fr_auto] gap-y-3">
      <span className="font-bold">視点の感度</span>
      <span className="tabular-nums">{sensitivity.toFixed(1)} 倍</span>
      <input
        type="range"
        min={MIN_SENSITIVITY}
        max={MAX_SENSITIVITY}
        step={0.1}
        value={sensitivity}
        onChange={({ target }) => choose(target.valueAsNumber)}
        className="col-span-2 h-6 w-full accent-wood"
      />
    </label>
  );
}
