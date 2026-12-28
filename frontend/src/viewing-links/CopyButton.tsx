import { useState } from "react";

interface CopyButtonProps {
  /** ボタンの名前 */
  name: string;
  text: string;
}

type Result = "copied" | "failed";

const LABELS: Record<Result, string> = {
  copied: "コピーしました",
  // http のアドレスで開いたときなど、ブラウザーがコピーさせないことがある
  failed: "コピーできません",
};

/** 押すと、クリップボードにコピーする。 */
export function CopyButton({ name, text }: CopyButtonProps) {
  const [result, setResult] = useState<Result>();

  async function copy() {
    try {
      await navigator.clipboard.writeText(text);
      setResult("copied");
    } catch {
      setResult("failed");
    }
  }

  let label = name;
  if (result) label = LABELS[result];
  return (
    <button
      type="button"
      aria-live="polite"
      onClick={copy}
      onBlur={() => setResult(undefined)}
      // 文が変わっても、幅を変えない
      className="w-44 shrink-0 rounded-lg border border-line text-sm leading-9"
    >
      {label}
    </button>
  );
}
