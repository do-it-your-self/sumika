import type { ComponentProps } from "react";

interface TextAreaFieldProps extends ComponentProps<"textarea"> {
  label: string;
}

/** 見出しの付いた、何行も書ける入力欄。 */
export function TextAreaField({ label, ...textarea }: TextAreaFieldProps) {
  return (
    <label className="wrap-anywhere grid gap-2 break-keep text-sm text-foreground/70">
      {label}
      <textarea
        {...textarea}
        className="w-full min-w-0 resize-y rounded-lg bg-field px-4 py-3 text-base text-foreground"
      />
    </label>
  );
}
