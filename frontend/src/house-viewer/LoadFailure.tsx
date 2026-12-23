/** 家を読み込めなかったときの表示。枠いっぱいに出す。 */
export function LoadFailure() {
  return (
    <div
      role="alert"
      className="absolute inset-0 grid place-content-center justify-items-center gap-4 bg-background"
    >
      <p>家を読み込めませんでした</p>
      <button
        type="button"
        className="rounded-full bg-accent px-5 py-2.5 font-bold text-background"
        onClick={() => window.location.reload()}
      >
        もう一度読み込む
      </button>
    </div>
  );
}
