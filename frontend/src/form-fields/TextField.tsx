import type { ComponentProps } from "react";

interface TextFieldProps extends ComponentProps<"input"> {
  label: string;
}

/** 見出しの付いた入力欄。空でよいときだけ、required に false を渡す。 */
export function TextField({
  label,
  required = true,
  ...input
}: TextFieldProps) {
  return (
    <label className="wrap-anywhere grid gap-2 break-keep text-sm text-foreground/70">
      {label}
      <input
        {...input}
        required={required}
        className="w-full min-w-0 rounded-lg bg-field px-4 py-3 text-base text-foreground"
      />
    </label>
  );
}
