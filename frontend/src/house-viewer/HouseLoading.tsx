import { LoadingText } from "../sumika-loading/LoadingText";
import { SumikaAnimation } from "../sumika-loading/SumikaAnimation";

/** 家を読み込んでいる間の表示。枠いっぱいに出す。 */
export function HouseLoading() {
  return (
    <div className="absolute inset-0 grid place-content-center justify-items-center gap-4 bg-background text-foreground">
      <SumikaAnimation />
      <LoadingText />
    </div>
  );
}
