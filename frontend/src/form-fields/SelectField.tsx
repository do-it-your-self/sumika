import type { ComponentProps } from "react";

interface SelectFieldProps extends ComponentProps<"select"> {
  label: string;
  /** 選べるもの。先頭に「未入力」が付く */
  choices: { value: string; label: string }[];
}

/** 見出しの付いた、どれか 1 つを選ぶ欄。選ばないままでもよい。 */
export function SelectField({ label, choices, ...select }: SelectFieldProps) {
  return (
    <label className="wrap-anywhere grid gap-2 break-keep text-sm text-foreground/70">
      {label}
      <select
        {...select}
        className="h-12 w-full min-w-0 rounded-lg bg-field px-4 text-base text-foreground"
      >
        <option value="">未入力</option>
        {choices.map((choice) => (
          <option key={choice.value} value={choice.value}>
            {choice.label}
          </option>
        ))}
      </select>
    </label>
  );
}
