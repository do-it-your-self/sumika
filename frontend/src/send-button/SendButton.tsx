import { SendHorizontal } from "lucide-react";

interface SendButtonProps {
  /** 押すと起きること。読み上げと、重ねたときの説明に使う */
  label: string;
  disabled: boolean;
}

/** 打った文を送る、丸いアイコンのボタン。フォームの中に置く。 */
export function SendButton({ label, disabled }: SendButtonProps) {
  return (
    <button
      type="submit"
      aria-label={label}
      title={label}
      disabled={disabled}
      className="grid size-11 shrink-0 place-items-center rounded-full bg-accent text-background disabled:opacity-60"
    >
      <SendHorizontal aria-hidden="true" className="size-5" />
    </button>
  );
}
