interface SmallButtonProps {
  onClick: () => void;
  /** 同じ文字のボタンが並ぶときの、読み上げの名前 */
  label?: string;
  disabled?: boolean;
  children: string;
}

/** 図の上の行に並べる、小さいボタン。 */
export function SmallButton({
  onClick,
  label,
  disabled,
  children,
}: SmallButtonProps) {
  return (
    <button
      type="button"
      aria-label={label}
      disabled={disabled}
      onClick={onClick}
      className="rounded-lg bg-field px-4 py-2 text-sm disabled:opacity-50"
    >
      {children}
    </button>
  );
}
