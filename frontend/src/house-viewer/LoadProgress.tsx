import { SumikaAnimation } from "../sumika-animation/SumikaAnimation";

interface LoadProgressProps {
  /** 届いた割合（%）。残りが分からない間は渡さない */
  percent?: number;
}

/** 家を読み込んでいる間の表示。枠いっぱいに出す。 */
export function LoadProgress({ percent }: LoadProgressProps) {
  return (
    <div className="absolute inset-0 grid place-content-center justify-items-center gap-4 bg-background text-foreground">
      <SumikaAnimation />
      <p id="load-progress">家を読み込んでいます</p>
      <div
        role="progressbar"
        aria-labelledby="load-progress"
        aria-valuenow={percent}
        className="h-1 w-60 overflow-hidden rounded-full bg-field"
      >
        <Bar percent={percent} />
      </div>
    </div>
  );
}

/** バーの中身。割合が分からない間は、帯を流して止まっていないことを示す。 */
function Bar({ percent }: LoadProgressProps) {
  if (percent === undefined) {
    return (
      <div className="h-full w-1/3 animate-sweep rounded-full bg-accent" />
    );
  }
  return (
    <div
      className="h-full rounded-full bg-accent"
      style={{ width: `${percent}%` }}
    />
  );
}
