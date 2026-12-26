/** 物件の詳細画面を読み込んでいる間の、中身の無い枠組み。 */
export function PropertyDetailFrame() {
  return (
    <div
      aria-hidden="true"
      className="grid gap-6 motion-safe:animate-pulse [&_div]:bg-line/40"
    >
      <div className="-mx-4 -mt-4 h-56 sm:-mx-6 sm:-mt-6 sm:h-80" />
      <div className="h-8 w-2/5 rounded-full" />
      <div className="h-5 w-3/5 rounded-full" />
      <div className="h-12 w-40 rounded-lg" />
    </div>
  );
}
