/** まだ返信していない問い合わせの数。無ければ、何も出さない。 */
export function UnansweredCount({ count }: { count: number }) {
  if (count === 0) return null;
  return (
    <span className="shrink-0 rounded-full bg-alert px-2 font-bold text-white text-xs leading-5">
      <span className="sr-only">未返信 </span>
      {count}
    </span>
  );
}
