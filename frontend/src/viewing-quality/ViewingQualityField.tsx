import { useId } from "react";
import { MAX_SPLATS, type ViewingQuality } from "./quality";
import { useChooseQuality, useViewingQuality } from "./use-viewing-quality";

const CHOICES: { value: ViewingQuality; label: string }[] = [
  { value: "low", label: "低" },
  { value: "medium", label: "中" },
  { value: "high", label: "高" },
];

/** 内見の品質を選ぶ欄。選ぶと、すぐに保存する。 */
export function ViewingQualityField() {
  const saved = useViewingQuality();
  const choose = useChooseQuality();
  const hintId = useId();
  let shown = saved.data;
  if (choose.isPending) shown = choose.variables;

  return (
    <fieldset disabled={!saved.data} aria-describedby={hintId}>
      <legend className="font-bold">内見の品質</legend>
      <p id={hintId} className="mt-1 text-ink/70 text-sm">
        動きが重いときは、低くしてください。
      </p>
      <div className="mt-3 grid gap-2">
        {CHOICES.map(({ value, label }) => (
          <label
            key={value}
            className="flex cursor-pointer items-center gap-3 rounded-xl border border-line px-4 py-3 hover:bg-paper has-checked:border-wood has-checked:bg-paper has-disabled:cursor-default has-disabled:opacity-60 has-focus-visible:outline-2 has-focus-visible:outline-ink"
          >
            <input
              type="radio"
              name="viewing-quality"
              value={value}
              checked={value === shown}
              onChange={() => choose.mutate(value)}
              className="size-4 accent-wood outline-none"
            />
            <span className="font-bold">{label}</span>
            <span className="ml-auto text-ink/70 text-sm">
              {MAX_SPLATS[value] / 10_000} 万点
            </span>
          </label>
        ))}
      </div>
      {saved.isLoadingError && (
        <p role="alert" className="mt-3 text-red-700 text-sm">
          品質を読み込めませんでした。時間をおいて開き直してください。
        </p>
      )}
      {choose.isError && (
        <p role="alert" className="mt-3 text-red-700 text-sm">
          保存できませんでした。もう一度選んでください。
        </p>
      )}
    </fieldset>
  );
}
