import type { ComponentProps } from "react";

interface TextFieldProps extends ComponentProps<"input"> {
  label: string;
}

/** 見出しの付いた、必須の入力欄。 */
export function TextField({ label, ...input }: TextFieldProps) {
  return (
    <label className="wrap-anywhere grid gap-2 break-keep text-sm text-white/70">
      {label}
      <input
        {...input}
        required
        className="rounded-lg bg-field px-4 py-3 text-base text-white"
      />
    </label>
  );
}
