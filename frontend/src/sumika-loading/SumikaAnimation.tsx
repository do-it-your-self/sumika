import { useLayoutEffect, useRef } from "react";
import { SumikaShapes } from "../sumika-logo/SumikaShapes";
import "./sumika-animation.css";

/**
 * SUMIKA の文字と屋根が組み上がる動きを繰り返す。地は塗らず、線は置いた所の文字の色になる。
 * 飾りなので読み上げない。何を待っているかは、呼ぶ側が文で伝える。
 */
export function SumikaAnimation() {
  const svgRef = useRef<SVGSVGElement>(null);

  // 読み込みの表示は、段階が進むと作り直される。ページを開いた時を始まりにして、続きから流す
  useLayoutEffect(() => {
    // テストの環境（jsdom）には、getAnimations が無い
    const animations = svgRef.current?.getAnimations?.({ subtree: true }) ?? [];
    for (const animation of animations) animation.startTime = 0;
  }, []);

  return (
    // 枠の左右の端は、下の線の両端。動き始めの文字は枠の外に出るので、切り取らない
    <svg
      ref={svgRef}
      className="sumika-animation w-60 overflow-visible"
      viewBox="32.5 8 285 152"
      aria-hidden="true"
    >
      <SumikaShapes />
    </svg>
  );
}
