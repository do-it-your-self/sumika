import { SumikaShapes } from "./SumikaShapes";

/** 読み込み中の動きが組み上がった所で止めた、sumika のロゴ。 */
export function SumikaLogo({ className }: { className: string }) {
  return (
    // 枠は、線の太さまで含めた絵の端
    <svg
      role="img"
      aria-label="sumika"
      className={className}
      viewBox="32.5 26.5 288 130"
    >
      <SumikaShapes />
    </svg>
  );
}
