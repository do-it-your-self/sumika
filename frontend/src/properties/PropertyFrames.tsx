interface PropertyFramesProps {
  /** 読み込んでいる間は、ゆっくり点滅させる。物件が無いだけなら、動かさない */
  isLoading?: boolean;
}

/** ホームに並べる物件のカードの、中身の無い枠組み。読み込んでいる間と、物件が無いときに出す。 */
export function PropertyCardFrames({ isLoading }: PropertyFramesProps) {
  return (
    <ul
      aria-hidden="true"
      data-loading={isLoading}
      className="grid gap-6 data-loading:motion-safe:animate-pulse sm:grid-cols-2"
    >
      {["1", "2", "3", "4"].map((key) => (
        <li
          key={key}
          className="overflow-hidden rounded-3xl border border-line bg-white"
        >
          <div className="h-44 bg-line/40" />
          <div className="grid gap-3 p-4">
            <div className="flex justify-between gap-4">
              <Bar className="h-5 w-2/5" />
              <Bar className="h-5 w-1/4" />
            </div>
            <Bar className="h-4 w-3/5" />
            <Bar className="h-4 w-1/3" />
          </div>
        </li>
      ))}
    </ul>
  );
}

/** 物件の管理に並べる行の、中身の無い枠組み。 */
export function PropertyRowFrames({ isLoading }: PropertyFramesProps) {
  return (
    <ul
      aria-hidden="true"
      data-loading={isLoading}
      className="grid gap-4 data-loading:motion-safe:animate-pulse"
    >
      {["1", "2", "3"].map((key) => (
        <li
          key={key}
          className="grid grid-cols-[minmax(0,1fr)_7rem] overflow-hidden rounded-3xl border border-line bg-panel sm:grid-cols-[minmax(0,1fr)_11rem]"
        >
          <div className="grid gap-3 px-5 py-4">
            <div className="flex justify-between gap-4">
              <Bar className="h-5 w-1/3" />
              <Bar className="h-5 w-1/5" />
            </div>
            <Bar className="h-4 w-2/5" />
            <Bar className="h-4 w-1/4" />
          </div>
          <div className="bg-line/40 sm:row-span-2" />
          <div className="flex flex-wrap gap-2 px-5 pt-1 pb-4 max-sm:col-span-2">
            <Bar className="h-9 w-24" />
            <Bar className="h-9 w-16" />
            <Bar className="h-9 w-20" />
          </div>
        </li>
      ))}
    </ul>
  );
}

/** 文字やボタンの代わりに置く、灰色の棒。 */
function Bar({ className }: { className: string }) {
  return <div className={`rounded-full bg-line/50 ${className}`} />;
}
