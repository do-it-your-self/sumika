/** 図の上の行に並べる、小さいボタン。 */
export function SmallButton({
  onClick,
  children,
}: {
  onClick: () => void;
  children: string;
}) {
  return (
    <button
      type="button"
      onClick={onClick}
      className="rounded-lg bg-field px-4 py-2 text-sm"
    >
      {children}
    </button>
  );
}
